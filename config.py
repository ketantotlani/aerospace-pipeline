import os
import json
from pathlib import Path

# =============================================================
# LOCAL CONFIG LOADING
# =============================================================

BASE_DIR = Path(__file__).resolve().parent
LOCAL_CONFIG_PATH = BASE_DIR / "config.local.json"

if not LOCAL_CONFIG_PATH.exists():
    raise FileNotFoundError(
        f"Missing local config file: {LOCAL_CONFIG_PATH}\n"
        "Create config.local.json from config.example.json."
    )

with open(LOCAL_CONFIG_PATH, "r", encoding="utf-8") as f:
    _cfg = json.load(f)

# =============================================================
# AI MODELS
# =============================================================

VISION_MODEL = "gpt-4o"
AUDIT_MODEL  = "gpt-4o"

# =============================================================
# API KEYS
# =============================================================

OPENAI_API_KEY = _cfg.get("OPENAI_API_KEY", "")
if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY is missing in config.local.json")

# =============================================================
# GOOGLE DOCUMENT AI
# =============================================================

DOCAI_PROCESSOR = _cfg.get("DOCAI_PROCESSOR", "")
GCP_PROJECT     = _cfg.get("GCP_PROJECT", "")
GCP_LOCATION    = _cfg.get("GCP_LOCATION", "us")
GCP_CREDENTIALS = _cfg.get("GCP_CREDENTIALS", "./gcp_credentials.json")

if not DOCAI_PROCESSOR:
    raise ValueError("DOCAI_PROCESSOR is missing in config.local.json")
if not GCP_PROJECT:
    raise ValueError("GCP_PROJECT is missing in config.local.json")

os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = os.path.abspath(GCP_CREDENTIALS)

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

# =============================================================
# OUTPUT
# =============================================================

OUTPUT_DIR = "./output_runs"
DB_PATH    = "./doc_audit.db"