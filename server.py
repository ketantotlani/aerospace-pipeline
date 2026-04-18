import os
import uuid
import json
import shutil
from pathlib import Path
from fastapi import FastAPI, File, UploadFile, BackgroundTasks, HTTPException, Query, Depends
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Doc Audit API")

from auth_routes import router as auth_router, verify_token
app.include_router(auth_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

RESULTS_DIR = Path("/tmp/results")
RESULTS_DIR.mkdir(exist_ok=True)

# =============================================================
# MARKDOWN TABLE PARSER
# =============================================================

def parse_markdown_table(md: str) -> list:
    if not md or md.strip().lower() == "null":
        return []

    # Strip markdown code fences if present
    if "```" in md:
        md = md.split("```")[1]
        if md.startswith("markdown"):
            md = md[8:]

    lines = [l.strip() for l in md.strip().splitlines()]
    lines = [l for l in lines if l and not all(c in '|-: ' for c in l)]

    if len(lines) < 2:
        return []

    headers = [h.strip() for h in lines[0].strip('|').split('|')]
    headers = [h.lower().replace(' ', '_') for h in headers if h.strip()]

    rows = []
    for line in lines[1:]:
        if not line.startswith('|'):
            continue
        cells = [c.strip() for c in line.strip('|').split('|')]
        if len(cells) < len(headers):
            cells += [''] * (len(headers) - len(cells))
        rows.append(dict(zip(headers, cells[:len(headers)])))

    return rows


def is_valid_table_response(text: str) -> bool:
    """Check if response is a markdown table, not a conversational reply."""
    if not text or text.strip().lower() == "null":
        return False
    stripped = text.strip()
    return stripped.startswith("|") or "| Source Documents |" in stripped


# =============================================================
# HEALTH CHECK
# =============================================================

@app.get("/")
def health():
    return {"status": "ok", "service": "doc-audit"}


# =============================================================
# SUBMIT AUDIT
# =============================================================

@app.post("/audit")
async def submit_audit(
    background_tasks: BackgroundTasks,
    provider: str = Query(default="vertex", enum=["openai", "vertex", "claude"]),
    prompts:  str = Query(default="all"),
    files:    list[UploadFile] = File(...),
    user:     dict = Depends(verify_token),
):
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    for f in files:
        if not f.filename.lower().endswith(".pdf"):
            raise HTTPException(
                status_code=400,
                detail=f"{f.filename} is not a PDF"
            )

    run_id  = str(uuid.uuid4())
    tmp_dir = Path(f"/tmp/audit_{run_id}")
    tmp_dir.mkdir(parents=True)

    for f in files:
        dest = tmp_dir / f.filename
        with open(dest, "wb") as out:
            shutil.copyfileobj(f.file, out)

    _write_status(run_id, {
        "run_id":   run_id,
        "status":   "running",
        "provider": provider,
        "prompts":  prompts,
        "files":    [f.filename for f in files],
    })

    background_tasks.add_task(
        _run_audit_task, run_id, str(tmp_dir), provider, prompts
    )

    return JSONResponse({
        "run_id":   run_id,
        "status":   "started",
        "poll_url": f"/audit/{run_id}"
    })


# =============================================================
# POLL RESULT
# =============================================================

@app.get("/audit/{run_id}")
def get_result(run_id: str, user: dict = Depends(verify_token)):
    result_path = RESULTS_DIR / f"{run_id}.json"
    if not result_path.exists():
        raise HTTPException(status_code=404, detail="Run not found")
    return JSONResponse(json.loads(result_path.read_text(encoding="utf-8")))


# =============================================================
# LIST RECENT RUNS
# =============================================================

@app.get("/audits")
def list_audits(user: dict = Depends(verify_token)):
    runs = []
    for f in sorted(
        RESULTS_DIR.glob("*.json"),
        key=lambda x: x.stat().st_mtime,
        reverse=True
    )[:20]:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            runs.append({
                "run_id":      data.get("run_id"),
                "status":      data.get("status"),
                "provider":    data.get("provider"),
                "prompts":     data.get("prompts"),
                "files":       data.get("files", []),
                "issue_count": len(data.get("issues", [])),
                "created_at":  data.get("generated_at", ""),
            })
        except Exception:
            pass
    return JSONResponse(runs)


# =============================================================
# BACKGROUND TASK
# =============================================================

def _run_audit_task(
    run_id: str, folder: str, provider: str, prompts: str
):
    try:
        os.environ["AUDIT_PROVIDER"] = provider

        import config as cfg
        import importlib
        importlib.reload(cfg)

        from parse.parser      import parse_doc
        from context.assembler import assemble_context
        from audit.engine      import run_audit_sync
        from audit.prompts     import PRESET_GROUPS
        from output.formatter  import format_report

        pdf_files = list(Path(folder).glob("*.pdf")) + \
                    list(Path(folder).glob("*.PDF"))

        # Deduplicate
        seen, unique = set(), []
        for f in pdf_files:
            if f.name.lower() not in seen:
                seen.add(f.name.lower())
                unique.append(f)
        pdf_files = unique

        if not pdf_files:
            _write_status(run_id, {
                "run_id":   run_id,
                "status":   "error",
                "error":    "No PDF files found",
                "provider": provider,
            })
            return

        # Parse docs
        docs = []
        for pdf_path in pdf_files:
            try:
                doc = parse_doc(str(pdf_path), pdf_path.name)
                docs.append(doc)
            except Exception as e:
                print(f"[Parse error] {pdf_path.name}: {e}")

        if not docs:
            _write_status(run_id, {
                "run_id":   run_id,
                "status":   "error",
                "error":    "Failed to parse any documents",
                "provider": provider,
            })
            return

        context  = assemble_context(docs)
        doc_list = "\n".join([
            f"- {d.filename} ({d.doc_type}, {d.doc_id}, Rev {d.revision})"
            for d in docs
        ])

        # Resolve prompts preset
        selected = PRESET_GROUPS.get(prompts)
        if not selected:
            try:
                selected = [
                    int(x.strip()) for x in prompts.split(",")
                    if x.strip()
                ]
                selected = [n for n in selected if 1 <= n <= 9]
            except Exception:
                selected = PRESET_GROUPS["all"]
        if not selected:
            selected = PRESET_GROUPS["all"]

        # Run audit
        results = run_audit_sync(context, doc_list, selected)
        report  = format_report(
            results["consolidated"],
            results["individual"],
            doc_list,
            provider=provider
        )

        # Parse consolidated table
        issues = parse_markdown_table(results["consolidated"])

        # Fallback — if consolidation was empty or conversational,
        # merge individual agent findings (deduplicated)
        if not issues:
            print(f"[Server] Consolidation empty for {run_id} — merging individual findings")
            seen_explanations = set()
            for r in results["individual"]:
                for issue in parse_markdown_table(r["raw"]):
                    exp = issue.get("explanation", "")[:100]
                    if exp not in seen_explanations:
                        seen_explanations.add(exp)
                        issues.append(issue)

        # Severity counts
        severity_counts = {
            "critical": 0, "high": 0, "medium": 0, "low": 0
        }
        for issue in issues:
            sev = issue.get("severity", "").lower()
            if "critical" in sev:
                severity_counts["critical"] += 1
            elif "high" in sev:
                severity_counts["high"] += 1
            elif "medium" in sev:
                severity_counts["medium"] += 1
            elif "low" in sev:
                severity_counts["low"] += 1

        # Build final report
        report["status"]            = "complete"
        report["provider"]          = provider
        report["prompts"]           = prompts
        report["files"]             = [f.name for f in pdf_files]
        report["issues"]            = issues
        report["issue_count"]       = len(issues)
        report["severity_counts"]   = severity_counts
        report["individual_parsed"] = {
            str(r["prompt"]): parse_markdown_table(r["raw"])
            for r in results["individual"]
        }

        _write_status(run_id, report)

    except Exception as e:
        import traceback
        print(f"[Error] {run_id}: {traceback.format_exc()}")
        _write_status(run_id, {
            "run_id":   run_id,
            "status":   "error",
            "error":    str(e),
            "provider": provider,
        })
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _write_status(run_id: str, data: dict):
    path = RESULTS_DIR / f"{run_id}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")