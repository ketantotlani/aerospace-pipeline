import os
import sys
import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Manufacturing document audit pipeline")
    parser.add_argument("--folder",   required=True)
    parser.add_argument("--out",      default="./output_runs")
    parser.add_argument("--prompts",  default="all", help=(
        "all | core | risk | params | quick | compliance | am | full_am | "
        "custom e.g. 1,3,5,9"
    ))
    parser.add_argument("--provider", default=None,
        choices=["openai", "vertex", "claude"],
        help="Override audit provider: openai, vertex, or claude"
    )
    args = parser.parse_args()

    # Set env BEFORE importing config so config picks it up
    if args.provider:
        os.environ["AUDIT_PROVIDER"] = args.provider

    # Import config AFTER env override
    import config as cfg
    from parse.parser import parse_doc
    from context.assembler import assemble_context
    from audit.engine import run_audit_sync
    from output.formatter import format_report, save_markdown, save_json
    from output.store import save_run

    selected = resolve_prompts(args.prompts)
    print(f"\n[Config] Agents selected:  {selected}")
    print(f"[Config] Audit provider:   {cfg.AUDIT_PROVIDER.upper()}")
    print(f"[Config] Audit model:      {cfg.AUDIT_MODEL}")

    folder  = Path(args.folder)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Find PDFs — deduplicated
    pdf_files = list(folder.glob("*.pdf")) + list(folder.glob("*.PDF"))
    seen      = set()
    unique    = []
    for f in pdf_files:
        if f.name.lower() not in seen:
            seen.add(f.name.lower())
            unique.append(f)
    pdf_files = unique

    if not pdf_files:
        print(f"No PDFs found in {folder}")
        sys.exit(1)

    print(f"\n[Ingest] Found {len(pdf_files)} files:")
    for f in pdf_files:
        print(f"  - {f.name}")

    print("\n[Parse] Extracting and parsing documents...")
    docs = []
    for pdf_path in pdf_files:
        print(f"  Processing: {pdf_path.name}")
        try:
            doc = parse_doc(str(pdf_path), pdf_path.name)
            docs.append(doc)
            print(
                f"    type={doc.doc_type} | "
                f"id={doc.doc_id} | "
                f"rev={doc.revision} | "
                f"notes={len(doc.drawing_notes)} | "
                f"refs={len(doc.referenced_docs)}"
            )
        except Exception as e:
            print(f"    ERROR: {e}")

    print("\n[Context] Assembling package context...")
    context  = assemble_context(docs)
    doc_list = "\n".join([
        f"- {d.filename} ({d.doc_type}, {d.doc_id}, Rev {d.revision})"
        for d in docs
    ])

    print(f"\n[Audit] Starting audit — agents {selected}...")
    results = run_audit_sync(context, doc_list, selected)

    report    = format_report(
        results["consolidated"],
        results["individual"],
        doc_list,
        provider=cfg.AUDIT_PROVIDER
    )
    run_id    = report["run_id"]
    md_path   = out_dir / f"audit_{run_id}_{cfg.AUDIT_PROVIDER}.md"
    json_path = out_dir / f"audit_{run_id}_{cfg.AUDIT_PROVIDER}.json"

    save_markdown(report, str(md_path))
    save_json(report, str(json_path))
    save_run(report)

    print(f"\n[Done] Run ID: {run_id}")
    print(f"  Markdown : {md_path}")
    print(f"  JSON     : {json_path}")
    print(f"\n--- CONSOLIDATED REGISTER PREVIEW ---\n")
    print(results["consolidated"][:2000])


def resolve_prompts(arg: str) -> list:
    PRESETS = {
        "all":        [1,2,3,4,5,6,7,8],      # standard full audit
        "core":       [1,2,3],                 # completeness + missing + conflicts
        "risk":       [5,6,7],                 # misinterpretation + export + non-executables
        "params":     [4],                     # parameters only
        "quick":      [1,3],                   # fastest useful scan
        "compliance": [7,8],                   # export control + quality compliance
        "am":         [9],                     # additive manufacturing only
        "full_am":    [1,2,3,4,5,6,7,8,9],    # everything including AM
    }
    arg = arg.strip().lower()
    if arg in PRESETS:
        return PRESETS[arg]
    try:
        nums  = [int(x.strip()) for x in arg.split(",")]
        valid = [n for n in nums if 1 <= n <= 9]
        if not valid:
            raise ValueError
        return valid
    except ValueError:
        print(f"[Warning] Invalid --prompts '{arg}', defaulting to all")
        return PRESETS["all"]


if __name__ == "__main__":
    main()