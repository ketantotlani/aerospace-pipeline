import json
from datetime import datetime

def format_report(consolidated: str, individual: list, doc_list: str, provider: str = "unknown") -> dict:
    return {
        "run_id":                datetime.now().strftime("%Y%m%d_%H%M%S"),
        "pipeline":              f"DocAI + {provider.upper()}",
        "documents_analyzed":    doc_list,
        "consolidated_register": consolidated,
        "individual_findings":   {str(r["prompt"]): r["raw"] for r in individual},
        "generated_at":          datetime.now().isoformat()
    }

def save_markdown(report: dict, output_path: str):
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("# Manufacturing Document Audit Report\n\n")
        f.write(f"**Generated:** {report['generated_at']}\n")
        f.write(f"**Pipeline:** {report['pipeline']}\n")
        f.write(f"**Run ID:** {report['run_id']}\n\n")
        f.write(f"## Documents Analyzed\n\n{report['documents_analyzed']}\n\n")
        f.write("## Master Conflict & Risk Register\n\n")
        f.write(report["consolidated_register"])
        f.write("\n\n---\n\n## Individual Agent Findings\n\n")
        for agent_num, findings in report["individual_findings"].items():
            f.write(f"### Agent {agent_num}\n\n{findings}\n\n")

def save_json(report: dict, output_path: str):
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)