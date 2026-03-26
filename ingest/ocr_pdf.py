import pdfplumber

def extract_with_pdfplumber(pdf_path: str) -> str:
    """Extract raw text from text-based PDFs. Fast, no API cost."""
    text_parts = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)
            # Also extract tables
            tables = page.extract_tables()
            for table in tables:
                for row in table:
                    if row:
                        text_parts.append(" | ".join(str(c) for c in row if c))
    return "\n".join(text_parts)