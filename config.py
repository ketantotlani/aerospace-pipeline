import os

# =============================================================
# AI MODELS
# =============================================================

VISION_MODEL = "gpt-4o"
AUDIT_MODEL  = "gpt-4o"

# =============================================================
# API KEYS
# =============================================================

OPENAI_API_KEY = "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"       # platform.openai.com

# =============================================================
# GOOGLE DOCUMENT AI
# =============================================================

DOCAI_PROCESSOR = "5223cf070da7558a"
GCP_PROJECT     = "hip-arcadia-491300-j3"
GCP_LOCATION    = "us"
GCP_CREDENTIALS = "./gcp_credentials.json"

# =============================================================
# FILE ROUTING
# =============================================================

DOC_TYPE_KEYWORDS = {
    "drawing":       ["drawing", "drawings", "dwg", "stringer ass", "assembly drawing"],
    "work_order":    ["work order", "work item", "router"],
    "process_spec":  ["process control", "pcd", "machining", "drilling", "specification"],
    "torque_chart":  ["torque", "btc", "bolt chart", "fastener chart"],
    "stress_spec":   ["stress relief", "heat treatment", "sr2"],
    "inspection":    ["inspection spec", "is2"],
    "cleaning_spec": ["cleaning", "cs1"],
}

OUTPUT_DIR = "./output_runs"
DB_PATH    = "./doc_audit.db"