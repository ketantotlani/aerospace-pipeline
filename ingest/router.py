from config import DOC_TYPE_KEYWORDS

def classify_doc_type(filename: str, raw_text: str) -> str:
    name_lower = filename.lower()
    text_lower = raw_text[:500].lower()
    scores = {dtype: 0 for dtype in DOC_TYPE_KEYWORDS}
    for dtype, keywords in DOC_TYPE_KEYWORDS.items():
        for kw in keywords:
            kw_lower = kw.lower()
            if kw_lower in name_lower:
                scores[dtype] += 3
            if kw_lower in text_lower:
                scores[dtype] += 1
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "unknown"

def get_extractor(filename: str) -> str:
    name = filename.lower()
    # Drawings → GPT-4o Vision for spatial reasoning
    if any(k in name for k in ["drawing", "drawings", "dwg", "stringer ass"]):
        return "vision"
    # Everything else → Document AI for best text OCR
    return "docai"