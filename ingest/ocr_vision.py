import base64
import json
from pathlib import Path
from openai import OpenAI
from config import OPENAI_API_KEY, VISION_MODEL

client = OpenAI(api_key=OPENAI_API_KEY)

DRAWING_EXTRACTION_PROMPT = """You are analyzing a manufacturing engineering drawing.
Extract ALL of the following with exact fidelity.

1. TITLE BLOCK
   - doc_id, title, revision, material, date, sheet (e.g. "1 of 4"), status, part number

2. DRAWING NOTES (verbatim, every single one)
   - note_num, full text exactly as written

3. REFERENCED DOCUMENTS
   - Every document name/number mentioned anywhere (notes, title block, field)
   - Include revision if specified (e.g. "SR2611 REV A", not just "SR2611")

4. HOLE / FEATURE CALLOUTS (from the drawing field, not notes)
   - Every dimension callout: quantity, type, size, tolerance
   - Format: {"qty": 10, "type": "hole", "size": "∅20", "tolerance": "±0.05", "location": "bottom row"}
   - Include ALL hole rows/groups separately

5. FASTENER CALLOUTS
   - Every fastener shown: size, quantity, location (top row / bottom row / specific position)

6. MATERIAL / PART INFO
   - Material spec, part number, any sub-assembly info

7. CROSS-REFERENCE FLAGS
   - Any mismatch you can directly observe between what's shown visually
     and what's written in the notes
   - e.g. "Note 9 says M20 fasteners at bottom row — drawing shows 10×∅20 holes at bottom row: consistent"
   - e.g. "Work order lists M20×7 sets — drawing shows 10×∅20 holes: quantity mismatch"

Return as JSON:
{
  "doc_id": "",
  "title": "",
  "revision": "",
  "material": "",
  "sheet": "",
  "status": "",
  "drawing_notes": [{"note_num": 1, "text": "..."}],
  "referenced_docs": ["PCD2607", "SR2611 REV A"],
  "hole_callouts": [
    {"qty": 10, "type": "hole", "size": "∅20", "tolerance": "±0.05", "row": "bottom"},
    {"qty": 6,  "type": "hole", "size": "∅30", "tolerance": "±0.08", "row": "top"}
  ],
  "fasteners": [
    {"size": "M20", "qty": "unspecified in drawing field", "note_ref": "Note 9"},
    {"size": "M30", "qty": "unspecified in drawing field", "note_ref": "Note 10"}
  ],
  "cross_reference_flags": [
    "Note 9 specifies M20 at bottom row, drawing shows 10×∅20 holes at bottom row",
    "Note 10 specifies M30 at top row, drawing shows 6×∅30 holes at top row"
  ]
}"""

def pdf_to_base64_images(pdf_path: str) -> list[str]:
    import fitz  # pymupdf
    import io
    doc = fitz.open(pdf_path)
    encoded = []
    for page in doc:
        pix = page.get_pixmap(dpi=200)
        img_bytes = pix.tobytes("png")
        encoded.append(base64.b64encode(img_bytes).decode("utf-8"))
    return encoded

def extract_with_vision(pdf_path: str, doc_type: str) -> dict:
    """Send each page to GPT-4o vision and return merged extraction."""
    images = pdf_to_base64_images(pdf_path)
    prompt = DRAWING_EXTRACTION_PROMPT if doc_type == "drawing" else SPEC_EXTRACTION_PROMPT

    all_notes = []
    all_refs = []
    merged = {}

    for i, img_b64 in enumerate(images):
        response = client.chat.completions.create(
            model=VISION_MODEL,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": f"{prompt}\n\nThis is page {i+1} of {len(images)}."},
                    {"type": "image_url", "image_url": {
                        "url": f"data:image/png;base64,{img_b64}",
                        "detail": "high"
                    }}
                ]
            }],
            max_tokens=2000,
            response_format={"type": "json_object"}
        )
        try:
            page_data = json.loads(response.choices[0].message.content)
        except Exception:
            page_data = {"raw_text": response.choices[0].message.content}

        # Merge across pages
        if i == 0:
            merged = page_data
        else:
            # Append notes and refs from subsequent pages
            if "drawing_notes" in page_data:
                all_notes.extend(page_data.get("drawing_notes", []))
            if "referenced_docs" in page_data:
                all_refs.extend(page_data.get("referenced_docs", []))

    if all_notes:
        merged.setdefault("drawing_notes", [])
        merged["drawing_notes"].extend(all_notes)
    if all_refs:
        merged.setdefault("referenced_docs", [])
        existing = set(merged["referenced_docs"])
        merged["referenced_docs"].extend([r for r in all_refs if r not in existing])

    return merged