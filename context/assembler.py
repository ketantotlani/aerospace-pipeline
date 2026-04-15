from parse.doc_model import DocObject

def assemble_context(docs: list) -> str:
    lines = []

    # --- Document index ---
    lines.append("=== DOCUMENT PACKAGE INDEX ===")
    for doc in docs:
        rev = f"Rev {doc.revision}" if doc.revision else "Rev unknown"
        lines.append(
            f"  - [{doc.doc_type.upper()}] "
            f"{doc.doc_id or doc.filename} | {rev} | {doc.filename}"
        )
    lines.append("")

    # Sort: drawings first (source of truth)
    ordered = sorted(docs, key=lambda d: (
        0 if d.doc_type == "drawing" else
        1 if d.doc_type == "work_order" else
        2
    ))

    for doc in ordered:
        lines.append("=" * 60)
        lines.append(f"DOCUMENT: {doc.filename}")
        lines.append(
            f"Type: {doc.doc_type} | "
            f"ID: {doc.doc_id} | "
            f"Revision: {doc.revision}"
        )
        lines.append(f"OCR method: {doc.ocr_method}")
        lines.append("")

        # Drawing notes — parsed or warn if missing
        if doc.drawing_notes:
            lines.append("DRAWING NOTES:")
            for note in sorted(doc.drawing_notes, key=lambda n: n.note_num):
                lines.append(f"  Note {note.note_num}: {note.text}")
            lines.append("")
            print(f"[Assembler] {doc.filename} — {len(doc.drawing_notes)} drawing notes included")
        elif doc.doc_type == "drawing":
            print(f"[Assembler] WARNING — {doc.filename} is a drawing but has 0 parsed notes")
            lines.append("DRAWING NOTES: (could not be auto-parsed — see FULL TEXT below)")
            lines.append("")

        # Hole callouts
        if hasattr(doc, 'hole_callouts') and doc.hole_callouts:
            lines.append("HOLE CALLOUTS FROM DRAWING FIELD:")
            for h in doc.hole_callouts:
                lines.append(
                    f"  - {h.get('qty')}x "
                    f"{h.get('size')} "
                    f"{h.get('tolerance')} "
                    f"({h.get('row', '')})"
                )
            lines.append("")

        # Cross reference flags
        if hasattr(doc, 'cross_reference_flags') and doc.cross_reference_flags:
            lines.append("VISUAL CROSS-REFERENCE FLAGS:")
            for flag in doc.cross_reference_flags:
                lines.append(f"  - {flag}")
            lines.append("")

        # Referenced docs
        if doc.referenced_docs:
            lines.append(
                f"REFERENCED DOCUMENTS: {', '.join(doc.referenced_docs)}"
            )
            lines.append("")

        # Key parameters
        if doc.parameters:
            lines.append("KEY PARAMETERS:")
            for k, v in doc.parameters.items():
                lines.append(f"  {k}: {v}")
            lines.append("")

        # Full text — increased cap for drawings to ensure notes are present
        lines.append("FULL TEXT:")
        cap = 8000 if doc.doc_type == "drawing" else 6000
        lines.append(doc.raw_text[:cap])
        lines.append("")

    return "\n".join(lines)