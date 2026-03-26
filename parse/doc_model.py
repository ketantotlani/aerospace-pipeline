from dataclasses import dataclass, field
from typing import Optional

@dataclass
class DrawingNote:
    note_num: int
    text: str
    referenced_docs: list[str] = field(default_factory=list)

@dataclass
class DocObject:
    filename: str
    doc_type: str
    doc_id: Optional[str]
    revision: Optional[str]
    drawing_notes: list[DrawingNote]     = field(default_factory=list)
    referenced_docs: list[str]           = field(default_factory=list)
    parameters: dict                     = field(default_factory=dict)
    hole_callouts: list[dict]            = field(default_factory=list)
    fasteners: list[dict]                = field(default_factory=list)
    cross_reference_flags: list[str]     = field(default_factory=list)
    raw_text: str                        = ""
    ocr_method: str                      = ""
    confidence: str                      = "high"