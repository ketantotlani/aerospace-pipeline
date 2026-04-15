def extract_with_docai(pdf_path: str) -> str:
    from config import DOCAI_PROCESSOR, GCP_PROJECT, DOCAI_LOCATION, GCP_CREDENTIALS
    import os

    if not DOCAI_PROCESSOR or not GCP_PROJECT:
        print(f"[DocAI] Not configured, falling back to pdfplumber")
        from ingest.ocr_pdf import extract_with_pdfplumber
        return extract_with_pdfplumber(pdf_path)

    try:
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = os.path.abspath(GCP_CREDENTIALS)
        from google.cloud import documentai

        client = documentai.DocumentProcessorServiceClient()
        name   = client.processor_path(GCP_PROJECT, DOCAI_LOCATION, DOCAI_PROCESSOR)

        with open(pdf_path, "rb") as f:
            content = f.read()

        request = documentai.ProcessRequest(
            name=name,
            raw_document=documentai.RawDocument(
                content=content,
                mime_type="application/pdf"
            )
        )

        print(f"[DocAI] Processing {pdf_path}...")
        result = client.process_document(request=request)
        doc    = result.document
        text   = doc.text

        tables_text = ""
        for page in doc.pages:
            for table in page.tables:
                rows = []
                for row in list(table.header_rows) + list(table.body_rows):
                    cells = []
                    for cell in row.cells:
                        cell_text = ""
                        for seg in cell.layout.text_anchor.text_segments:
                            start = int(seg.start_index) if seg.start_index else 0
                            end   = int(seg.end_index)
                            cell_text += doc.text[start:end]
                        cells.append(cell_text.strip())
                    rows.append(" | ".join(cells))
                tables_text += "\n".join(rows) + "\n\n"

        return text + ("\n\n=== TABLES ===\n" + tables_text if tables_text else "")

    except Exception as e:
        print(f"[DocAI] Error: {e}, falling back to pdfplumber")
        from ingest.ocr_pdf import extract_with_pdfplumber
        return extract_with_pdfplumber(pdf_path)