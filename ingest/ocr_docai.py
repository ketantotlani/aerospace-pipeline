def extract_with_docai(pdf_path: str) -> str:
    from config import DOCAI_PROCESSOR, GCP_PROJECT, GCP_LOCATION, GCP_CREDENTIALS

    if not DOCAI_PROCESSOR or not GCP_PROJECT:
        print(f"[DocAI] Not configured, falling back to pdfplumber")
        from ingest.ocr_pdf import extract_with_pdfplumber
        return extract_with_pdfplumber(pdf_path)

    try:
        import os
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = os.path.abspath(GCP_CREDENTIALS)

        from google.cloud import documentai

        client = documentai.DocumentProcessorServiceClient()
        name = client.processor_path(GCP_PROJECT, GCP_LOCATION, DOCAI_PROCESSOR)

        with open(pdf_path, "rb") as f:
            content = f.read()

        raw_doc = documentai.RawDocument(
            content=content,
            mime_type="application/pdf"
        )

        request = documentai.ProcessRequest(
            name=name,
            raw_document=raw_doc
        )

        print(f"[DocAI] Processing {pdf_path}...")
        result = client.process_document(request=request)
        doc = result.document

        # Extract text with layout structure preserved
        text = doc.text

        # Also extract tables if present
        tables_text = ""
        for page in doc.pages:
            for table in page.tables:
                rows = []
                for row in table.body_rows:
                    cells = []
                    for cell in row.cells:
                        cell_text = ""
                        for segment in cell.layout.text_anchor.text_segments:
                            start = int(segment.start_index) if segment.start_index else 0
                            end = int(segment.end_index)
                            cell_text += doc.text[start:end]
                        cells.append(cell_text.strip())
                    rows.append(" | ".join(cells))
                tables_text += "\n".join(rows) + "\n\n"

        return text + "\n\n=== TABLES ===\n" + tables_text if tables_text else text

    except Exception as e:
        print(f"[DocAI] Error: {e}, falling back to pdfplumber")
        from ingest.ocr_pdf import extract_with_pdfplumber
        return extract_with_pdfplumber(pdf_path)