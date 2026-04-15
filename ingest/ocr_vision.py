import base64
import json
import io
import os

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
   - Format: {"qty": 10, "type": "hole", "size": "20", "tolerance": "0.05", "location": "bottom row"}
   - Include ALL hole rows/groups separately

5. FASTENER CALLOUTS
   - Every fastener shown: size, quantity, location (top row / bottom row / specific position)

6. MATERIAL / PART INFO
   - Material spec, part number, any sub-assembly info from ALL sheets

7. CROSS-REFERENCE FLAGS
   - Any mismatch you can directly observe between what is shown visually and what is written in the notes
   - e.g. hole count in drawing field vs fastener count in notes
   - e.g. material on one sheet vs another sheet

Return ONLY valid JSON with no markdown fences:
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
    {"qty": 10, "type": "hole", "size": "20", "tolerance": "0.05", "row": "bottom"},
    {"qty": 6,  "type": "hole", "size": "30", "tolerance": "0.08", "row": "top"}
  ],
  "fasteners": [
    {"size": "M20", "qty": "unspecified", "note_ref": "Note 9"},
    {"size": "M30", "qty": "unspecified", "note_ref": "Note 10"}
  ],
  "cross_reference_flags": []
}"""

def pdf_to_base64_images(pdf_path: str) -> list:
    import fitz
    doc    = fitz.open(pdf_path)
    encoded = []
    for page in doc:
        pix       = page.get_pixmap(dpi=200)
        img_bytes = pix.tobytes("png")
        encoded.append(base64.b64encode(img_bytes).decode("utf-8"))
    return encoded

def extract_with_vision(pdf_path: str, doc_type: str) -> dict:
    from openai import OpenAI
    from config import OPENAI_API_KEY, VISION_MODEL

    client = OpenAI(api_key=OPENAI_API_KEY)
    images = pdf_to_base64_images(pdf_path)

    all_notes  = []
    all_refs   = []
    all_holes  = []
    all_flags  = []
    merged     = {}

    for i, img_b64 in enumerate(images):
        prompt = (
            f"{DRAWING_EXTRACTION_PROMPT}\n\n"
            f"This is page {i+1} of {len(images)}."
        )
        try:
            response = client.chat.completions.create(
                model=VISION_MODEL,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {
                            "url": f"data:image/png;base64,{img_b64}",
                            "detail": "high"
                        }}
                    ]
                }],
                max_tokens=4096,
                response_format={"type": "json_object"}
            )
            page_data = json.loads(response.choices[0].message.content)
        except json.JSONDecodeError:
            page_data = {"raw_text": response.choices[0].message.content}
        except Exception as e:
            print(f"[Vision] Page {i+1} error: {e}")
            page_data = {}

        if i == 0:
            merged = page_data
        else:
            all_notes.extend(page_data.get("drawing_notes", []))
            all_refs.extend(page_data.get("referenced_docs", []))
            all_holes.extend(page_data.get("hole_callouts", []))
            all_flags.extend(page_data.get("cross_reference_flags", []))

    if all_notes:
        merged.setdefault("drawing_notes", [])
        merged["drawing_notes"].extend(all_notes)
    if all_refs:
        merged.setdefault("referenced_docs", [])
        existing = set(merged["referenced_docs"])
        merged["referenced_docs"].extend(
            [r for r in all_refs if r not in existing]
        )
    if all_holes:
        merged.setdefault("hole_callouts", [])
        merged["hole_callouts"].extend(all_holes)
    if all_flags:
        merged.setdefault("cross_reference_flags", [])
        merged["cross_reference_flags"].extend(all_flags)

    return merged