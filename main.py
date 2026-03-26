import os
import sys
import argparse
from pathlib import Path
from parse.parser import parse_doc
from context.assembler import assemble_context
from audit.engine import run_audit_sync
from output.formatter import format_report, save_markdown, save_json
from output.store import save_run

def main():
    parser = argparse.ArgumentParser(description="Manufacturing document audit pipeline")
    parser.add_argument("--folder", required=True, help="Folder containing manufacturing docs")
    parser.add_argument("--out",    default="./output_runs", help="Output directory")
    args = parser.parse_args()

    folder = Path(args.folder)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Find all PDFs
    pdf_files = list(folder.glob("*.pdf")) + list(folder.glob("*.PDF"))
    if not pdf_files:
        print(f"No PDFs found in {folder}")
        sys.exit(1)

    print(f"\n[Ingest] Found {len(pdf_files)} files:")
    for f in pdf_files:
        print(f"  - {f.name}")

    # 2. Parse all docs
    print("\n[Parse] Extracting and parsing documents...")
    docs = []
    for pdf_path in pdf_files:
        print(f"  Processing: {pdf_path.name}")
        try:
            doc = parse_doc(str(pdf_path), pdf_path.name)
            docs.append(doc)
            print(f"    → type={doc.doc_type}, id={doc.doc_id}, rev={doc.revision}, "
                  f"notes={len(doc.drawing_notes)}, refs={len(doc.referenced_docs)}")
        except Exception as e:
            print(f"    ERROR: {e}")

    # 3. Assemble context
    print("\n[Context] Assembling package context...")
    context = assemble_context(docs)
    doc_list = "\n".join([f"- {d.filename} ({d.doc_type}, {d.doc_id}, Rev {d.revision})" for d in docs])

    # 4. Run audit
    print("\n[Audit] Starting 8-prompt audit...")
    results = run_audit_sync(context, doc_list)

    # 5. Format + save
    report = format_report(results["consolidated"], results["individual"], doc_list)
    run_id = report["run_id"]

    md_path = out_dir / f"audit_{run_id}.md"
    json_path = out_dir / f"audit_{run_id}.json"

    save_markdown(report, str(md_path))
    save_json(report, str(json_path))
    save_run(report)

    print(f"\n[Done] Run ID: {run_id}")
    print(f"  Markdown: {md_path}")
    print(f"  JSON:     {json_path}")
    print(f"\n--- CONSOLIDATED REGISTER PREVIEW ---\n")
    print(results["consolidated"][:2000])

if __name__ == "__main__":
    main()
