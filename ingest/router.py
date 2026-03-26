import os
from config import DOC_TYPE_KEYWORDS

def classify_doc_type(filename: str, raw_text: str) -> str:
    """Classify document type from filename + first 500 chars of content."""
    combined = (filename + " " + raw_text[:500]).lower()
    scores = {dtype: 0 for dtype in DOC_TYPE_KEYWORDS}
    for dtype, keywords in DOC_TYPE_KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in combined:
                scores[dtype] += 1
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "unknown"

def get_extractor(filename: str) -> str:
    name = filename.lower()
    # Drawings → vision (GPT-4o) for spatial reasoning
    if any(k in name for k in ["drawing", "dwg", "stringer ass"]):
        return "vision"
    # Everything else → DocAI for better OCR than pdfplumber
    return "docai"