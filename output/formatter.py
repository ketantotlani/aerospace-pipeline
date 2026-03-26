import json
from datetime import datetime

def format_report(consolidated: str, individual: list[dict], doc_list: str) -> dict:
    """Package all results into a report dict."""
    return {
        "run_id": datetime.now().strftime("%Y%m%d_%H%M%S"),
        "documents_analyzed": doc_list,
        "consolidated_register": consolidated,
        "individual_findings": {r["prompt"]: r["raw"] for r in individual},
        "generated_at": datetime.now().isoformat()
    }
def save_markdown(report: dict, output_path: str):
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(f"# Doc Audit Report\n")
        f.write(f"Generated: {report['generated_at']}\n\n")
        f.write(f"## Documents Analyzed\n{report['documents_analyzed']}\n\n")
        f.write(f"## Master Conflict & Risk Register\n\n")
        f.write(report["consolidated_register"])
        f.write("\n\n---\n\n## Individual Audit Findings\n\n")
        for pnum, findings in report["individual_findings"].items():
            f.write(f"### Prompt {pnum}\n{findings}\n\n")

def save_json(report: dict, output_path: str):
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)