from parse.doc_model import DocObject

def assemble_context(docs: list[DocObject]) -> str:
    """
    Build a single structured context string from all DocObjects.
    This is passed wholesale to every audit prompt.
    Structure: index → drawings first → specs → work orders → other
    """
    lines = []

    # --- Document index ---
    lines.append("=== DOCUMENT PACKAGE INDEX ===")
    for doc in docs:
        rev = f"Rev {doc.revision}" if doc.revision else "Rev unknown"
        lines.append(f"  - [{doc.doc_type.upper()}] {doc.doc_id or doc.filename} | {rev} | {doc.filename}")
    lines.append("")

    # Sort: drawings first (they're the source of truth)
    ordered = sorted(docs, key=lambda d: (
        0 if d.doc_type == "drawing" else
        1 if d.doc_type == "work_order" else
        2
    ))

    for doc in ordered:
        lines.append(f"{'='*60}")
        lines.append(f"DOCUMENT: {doc.filename}")
        lines.append(f"Type: {doc.doc_type} | ID: {doc.doc_id} | Revision: {doc.revision}")
        lines.append(f"OCR method: {doc.ocr_method}")
        lines.append("")

        if doc.drawing_notes:
            lines.append("DRAWING NOTES:")
            for note in sorted(doc.drawing_notes, key=lambda n: n.note_num):
                lines.append(f"  Note {note.note_num}: {note.text}")
            lines.append("")

        if doc.referenced_docs:
            lines.append(f"REFERENCED DOCUMENTS: {', '.join(doc.referenced_docs)}")
            lines.append("")

        if doc.parameters:
            lines.append("KEY PARAMETERS:")
            for k, v in doc.parameters.items():
                lines.append(f"  {k}: {v}")
            lines.append("")

        lines.append("FULL TEXT:")
        lines.append(doc.raw_text[:6000])  # cap per doc to stay in context window
        lines.append("")
        
        if hasattr(doc, 'hole_callouts') and doc.hole_callouts:
            lines.append("HOLE CALLOUTS FROM DRAWING FIELD:")
            for h in doc.hole_callouts:
                lines.append(f"  - {h.get('qty')}x {h.get('size')} {h.get('tolerance')} ({h.get('row','')})")
            lines.append("")

        if hasattr(doc, 'cross_reference_flags') and doc.cross_reference_flags:
            lines.append("VISUAL CROSS-REFERENCE FLAGS:")
            for flag in doc.cross_reference_flags:
                lines.append(f"  - {flag}")
            lines.append("")

    return "\n".join(lines)