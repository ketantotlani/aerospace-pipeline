import re
import json
from parse.doc_model import DocObject, DrawingNote
from ingest.router import classify_doc_type, get_extractor

def parse_doc(pdf_path: str, filename: str) -> DocObject:
    extractor = get_extractor(filename)

    if extractor == "vision":
        from ingest.ocr_vision import extract_with_vision
        doc_type   = classify_doc_type(filename, "")
        data       = extract_with_vision(pdf_path, doc_type)
        raw_text   = _flatten_to_text(data)
        ocr_method = "gpt4o_vision"
    else:
        from ingest.ocr_docai import extract_with_docai
        raw_text   = extract_with_docai(pdf_path)
        data       = {}
        doc_type   = classify_doc_type(filename, raw_text)
        ocr_method = "docai"

    # Re-classify with content if unknown
    if doc_type == "unknown":
        doc_type = classify_doc_type(filename, raw_text)

    doc = DocObject(
        filename=filename,
        doc_type=doc_type,
        doc_id=data.get("doc_id") or _extract_doc_id(filename, raw_text),
        revision=data.get("revision") or _extract_revision(raw_text),
        raw_text=raw_text,
        ocr_method=ocr_method,
    )

    # Drawing notes — from vision JSON if available, else parse from text
    if data.get("drawing_notes"):
        for n in data["drawing_notes"]:
            try:
                note_num = int(n.get("note_num", 0))
            except (ValueError, TypeError):
                note_num = 0
            note = DrawingNote(
                note_num=note_num,
                text=n.get("text", "").strip(),
                referenced_docs=_extract_refs_from_text(n.get("text", ""))
            )
            doc.drawing_notes.append(note)
    elif doc_type == "drawing":
        doc.drawing_notes = _parse_notes_from_text(raw_text)

    # Referenced docs — merge from all sources
    all_refs = set(data.get("referenced_docs", []))
    for note in doc.drawing_notes:
        all_refs.update(note.referenced_docs)
    all_refs.update(_extract_refs_from_text(raw_text))
    doc.referenced_docs       = list(all_refs)
    doc.parameters            = data.get("parameters", {})
    doc.hole_callouts         = data.get("hole_callouts", [])
    doc.fasteners             = data.get("fasteners", [])
    doc.cross_reference_flags = data.get("cross_reference_flags", [])

    return doc


def _flatten_to_text(data: dict) -> str:
    if "raw_text" in data and len(data) == 1:
        return data["raw_text"]

    parts = []
    for k, v in data.items():
        if k == "raw_text":
            parts.append(str(v))
        elif isinstance(v, list):
            parts.append(f"{k}:")
            for item in v:
                if isinstance(item, dict):
                    parts.append(f"  - {json.dumps(item)}")
                else:
                    parts.append(f"  - {item}")
        elif isinstance(v, dict):
            parts.append(f"{k}:")
            for sk, sv in v.items():
                parts.append(f"  {sk}: {sv}")
        else:
            parts.append(f"{k}: {v}")
    return "\n".join(parts)


def _extract_doc_id(filename: str, text: str) -> str:
    dwg_patterns = [
        r'(DWG[-][A-Z0-9\-]+)',
        r'Drawing\s+[Nn]umber:?\s*([A-Z0-9\-]+)',
        r'DRAWING\s+NO\.?:?\s*([A-Z0-9\-]+)',
    ]
    for pat in dwg_patterns:
        m = re.search(pat, filename.upper())
        if m:
            return m.group(1)
    for pat in dwg_patterns:
        m = re.search(pat, text[:1000].upper())
        if m:
            return m.group(1)

    other_patterns = [
        r'(PCD[-]?\d+)',
        r'(SR[-]?\d+)',
        r'(BTC[-]?\d+)',
        r'Document\s+No\.?:?\s*([A-Z0-9\-]+)',
    ]
    for pat in other_patterns:
        m = re.search(pat, filename.upper() + " " + text[:500])
        if m:
            return m.group(1)

    return filename.replace(".pdf", "")


def _extract_revision(text: str) -> str:
    m = re.search(r'[Rr]ev(?:ision)?[:\s]+([A-Z0-9]+)', text[:300])
    return m.group(1) if m else None


def _extract_refs_from_text(text: str) -> list:
    patterns = [
        r'\bPCD[-]?\d+\b',
        r'\bSR[-]?\d+\b',
        r'\bBTC[-]?\d+\b',
        r'\bCS[-]?\d+\b',
        r'\bIS[-]?\d+\b',
        r'\bPPC[-]?\d+\b',
        r'\bAMS\s+\d+\b',
        r'\bAS9100\b',
        r'\bNADCAP\b',
        r'\bASME\s+[A-Z0-9.]+\b',
        r'\bISO\s+\d+\b',
    ]
    refs = set()
    for pat in patterns:
        refs.update(re.findall(pat, text.upper()))
    return list(refs)


def _parse_notes_from_text(text: str) -> list:
    notes = []
    found = set()

    p1 = re.compile(
        r'(?:^|\n)\s*(\d+)[.)]\s+(.+?)(?=\n\s*\d+[.)]|\Z)',
        re.DOTALL
    )
    for m in p1.finditer(text):
        num = int(m.group(1))
        if num not in found and 1 <= num <= 50:
            note_text = m.group(2).strip().replace("\n", " ")
            if len(note_text) > 10:
                notes.append(DrawingNote(
                    note_num=num,
                    text=note_text,
                    referenced_docs=_extract_refs_from_text(note_text)
                ))
                found.add(num)

    if not notes:
        p2 = re.compile(
            r'[Nn][Oo][Tt][Ee]\s+(\d+)[:\s]+(.+?)'
            r'(?=[Nn][Oo][Tt][Ee]\s+\d+|\Z)',
            re.DOTALL
        )
        for m in p2.finditer(text):
            num = int(m.group(1))
            if num not in found:
                note_text = m.group(2).strip().replace("\n", " ")
                if len(note_text) > 10:
                    notes.append(DrawingNote(
                        note_num=num,
                        text=note_text,
                        referenced_docs=_extract_refs_from_text(note_text)
                    ))
                    found.add(num)

    if not notes:
        p3 = re.compile(
            r'(?:^|\n)(\d+)\s{2,}(.+?)(?=\n\d+\s{2,}|\Z)',
            re.DOTALL
        )
        for m in p3.finditer(text):
            num = int(m.group(1))
            if num not in found and 1 <= num <= 50:
                note_text = m.group(2).strip().replace("\n", " ")
                if len(note_text) > 10:
                    notes.append(DrawingNote(
                        note_num=num,
                        text=note_text,
                        referenced_docs=_extract_refs_from_text(note_text)
                    ))
                    found.add(num)

    return sorted(notes, key=lambda n: n.note_num)