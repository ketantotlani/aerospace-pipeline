# All 8 audit prompt templates.
# Each takes {context} and {doc_list} as format args.

OUTPUT_FORMAT = """
Output results strictly as a list. Each finding must have:
- Source: [Document name, section or note number]
- Explanation: [Clear explanation of the issue]
- Severity: [Critical | High | Medium | Low]
- Category: [Contract | Product Definition | Specification | Planning | Processing | Sub-tier | Inspection | Delivery]
- Recommendation: [Clear recommended action]

If no issues found, output exactly: "No issues identified."
No extra commentary. No inference beyond what is explicitly stated. If uncertain, say so explicitly.
"""

CONSTRAINTS = """
Constraints:
- Only use information explicitly provided in the documents above.
- No inference. No assumptions. No outside knowledge.
- If uncertain, state uncertainty explicitly.
- Deterministic, structured output only.
"""

PROMPTS = {

1: """
{context}

---
#Role
You are a Senior Manufacturing Engineer performing a rigorous Document Integration & Conflict Analysis.

#Task: CHECK DOCUMENT COMPLETENESS
A full contract package includes purchase orders, engineering drawings, process specifications, and production planning documents.

#Step 1 — Start with drawing documents. Extract all drawing notes. Process notes sequentially.
#Step 2 — From each note, extract referenced document names and revisions.
#Step 3 — Identify MISSING documents: referenced doc does not match any provided document name.
#Step 4 — Identify CONFLICTING documents: referenced doc has different revision than provided doc.
#Step 5 — Repeat for all other provided documents.

Provided documents: {doc_list}

{output_format}
{constraints}
""",

2: """
{context}

---
#Role
You are a Senior Manufacturing Engineer performing a rigorous Document Integration & Conflict Analysis.

#Task: CHECK MISSING REQUIREMENTS
A missing requirement is when a requirement specified in one document is not included or referenced in another document that should contain it.

#Step 1 — Start with drawing documents. For each drawing note, check if its requirement is missing from other documents (e.g. a mandatory process in a drawing note that is absent from the work order).
#Step 2 — Repeat for all other documents.

Examples of missing requirements:
- A process step in a drawing note not incorporated in the work order
- An inspection spec referenced in drawing but not referenced in inspection plan
- A cleaning requirement in drawing not present in work order operations

Provided documents: {doc_list}

{output_format}
{constraints}
""",

3: """
{context}

---
#Role
You are a Senior Manufacturing Engineer performing a rigorous Document Integration & Conflict Analysis.

#Task: CHECK CONFLICTS
There are two types: internal conflicts (within a single document) and external conflicts (across documents).

#Step 1 — Internal conflicts: examine each document for self-contradictions.
- Conflicting requirements within same document
- Inconsistent units for same parameter type
- If drawing: check all sheets present, all sheets have consistent header info (material, revision, part number)

#Step 2 — External conflicts: for each drawing note, identify conflicts with other documents.
- Same requirement defined differently across documents
- Conflicting revisions (drawing calls Rev A, provided doc is Rev B)
- Conflicting parameters (different surface finish values)
- Missing steps that should be incorporated

Provided documents: {doc_list}

{output_format}
{constraints}
""",

4: """
{context}

---
#Role
You are a Senior Manufacturing Engineer performing a rigorous Document Integration & Conflict Analysis.

#Task: CHECK PARAMETERS
A parameter is NOT defined when:
- The specific value is not mentioned
- Only a range is given with no guidance on selecting a specific value
- Multiple conflicting settings exist
- Units are wrong or inconsistent

#Step 1 — For each drawing note, check if required process parameters are defined. If doc references another for parameters, check that referenced doc.
#Step 2 — Repeat for all other documents.

Provided documents: {doc_list}

{output_format}
{constraints}
""",

5: """
{context}

---
#Role
You are a Senior Manufacturing Engineer performing a rigorous Document Integration & Conflict Analysis.

#Task: CHECK MISINTERPRETATION RISKS
For each drawing note and document section, assess:
- Is it ambiguous or unclear?
- Are there multiple valid interpretations?
- Is the reason for the content unclear?
- Is it illogical given the other documents?
- Is it technically unnecessary or potentially cost-prohibitive?

#Step 1 — Start with drawing header then all notes sequentially.
#Step 2 — Repeat for all other documents.

Provided documents: {doc_list}

{output_format}
{constraints}
""",

6: """
{context}

---
#Role
You are a Senior Manufacturing Quality Engineer specializing in aerospace and defense compliance (AS9100/NADCAP).

#Task: CHECK MANUFACTURING QUALITY COMPLIANCE
Compare customer documents (drawings, specs, standards) against supplier documents (process specs, work orders, work instructions).

Determine:
1. Compliance gaps: customer requirement absent from supplier controls
2. Conflicts: contradictory instructions between customer and supplier docs
3. Risks: customer requirements not demonstrably met

Only flag issues involving BOTH a customer document AND a supplier document. If supplier meets or exceeds customer requirement, output null for that item.

Provided documents: {doc_list}

Output format:
- Source: [Customer doc/section vs Supplier doc/section]
- Explanation: [Technical explanation with specific values]
- Severity: [Critical (safety/flight risk) | High (rejection risk) | Medium (process risk) | Low (admin)]
- Category: [Contract | Product Definition | Specification | Planning | Processing | Sub-tier | Inspection | Delivery]
- Recommendation: [Specific corrective action or RFI]

{constraints}
""",

7: """
{context}

---
#Role
You are a Senior Manufacturing Engineer performing a rigorous Document Integration & Conflict Analysis.

#Task: CHECK NON-EXECUTABLES
A requirement is NOT executable when:
- It exceeds process capability defined in a process control doc
- It lacks clear instructions or acceptance criteria
- It violates logical order of operations
- It is missing critical parameters, boundary conditions, or references
- It conflicts with other requirements making execution impossible

#Step 1 — For each drawing note, assess executability.
#Step 2 — Repeat for all other documents, including work order operations.

Provided documents: {doc_list}

{output_format}
{constraints}
""",

8: """
The following are audit findings from 7 independent analyses of the same document package.
Your task is to deduplicate and consolidate into a single master register.

{findings_text}

---
#Role
You are a Senior Manufacturing Systems Engineer.

#Task: DEDUPLICATE AND CONSOLIDATE
Two findings are duplicates if they:
1. Reference the same source document AND same section/note
2. Identify the same root cause

Rules:
- Merge duplicates: combine explanations and recommendations
- Keep highest severity if duplicates differ
- Keep ALL categories (union, not intersection)
- Keep unique findings as-is even if similar
- Different root causes on same document = separate entries

Output as a markdown table with columns:
| Source | Explanation | Severity | Category | Recommendation |

{constraints}
"""
}

def build_prompt(prompt_num: int, context: str, doc_list: str, findings_text: str = "") -> str:
    template = PROMPTS[prompt_num]
    return template.format(
        context=context,
        doc_list=doc_list,
        output_format=OUTPUT_FORMAT,
        constraints=CONSTRAINTS,
        findings_text=findings_text
    )