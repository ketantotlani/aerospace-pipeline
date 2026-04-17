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
# AUDIT PROVIDER — env var takes priority over config.local.json
# =============================================================

AUDIT_PROVIDER = os.environ.get(
    "AUDIT_PROVIDER",
    _cfg.get("AUDIT_PROVIDER", "vertex")
)

# =============================================================
# AI MODELS
# =============================================================

VISION_MODEL = "gpt-4o"    # always GPT-4o for drawing vision extraction

if AUDIT_PROVIDER == "vertex":
    AUDIT_MODEL = "gemini-2.5-flash"
elif AUDIT_PROVIDER == "claude":
    AUDIT_MODEL = "claude-sonnet-4-6"   # Claude on Vertex AI
else:
    AUDIT_MODEL = "gpt-4o"              # openai

# =============================================================
# API KEYS
# =============================================================

OPENAI_API_KEY = _cfg.get("OPENAI_API_KEY", "")

# OpenAI always needed for vision — regardless of audit provider
if not OPENAI_API_KEY:
    raise ValueError(
        "OPENAI_API_KEY is missing in config.local.json — "
        "needed for drawing vision extraction"
    )

# =============================================================
# GOOGLE VERTEX AI + DOCUMENT AI
# =============================================================

GCP_PROJECT     = _cfg.get("GCP_PROJECT", "")
GCP_LOCATION    = _cfg.get("GCP_LOCATION", "us-central1")
CLAUDE_LOCATION = _cfg.get("CLAUDE_LOCATION", "us-east5")  # Claude on Vertex needs us-east5
DOCAI_LOCATION  = _cfg.get("DOCAI_LOCATION", "us")
GCP_CREDENTIALS      = _cfg.get("GCP_CREDENTIALS", "./gcp_credentials.json")
FIREBASE_CREDENTIALS = _cfg.get("FIREBASE_CREDENTIALS", "./centumake-firebase.json")
DOCAI_PROCESSOR = _cfg.get("DOCAI_PROCESSOR", "")

if not GCP_PROJECT:
    raise ValueError("GCP_PROJECT is missing in config.local.json")
if not DOCAI_PROCESSOR:
    raise ValueError("DOCAI_PROCESSOR is missing in config.local.json")
if not GCP_CREDENTIALS:
    raise ValueError("GCP_CREDENTIALS is missing in config.local.json")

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