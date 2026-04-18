import os
import json
from pathlib import Path

# =============================================================
# PATH HELPERS
# =============================================================

BASE_DIR = Path(__file__).resolve().parent

def first_existing(paths: list[Path]) -> Path | None:
    for p in paths:
        if p.exists():
            return p
    return None

# =============================================================
# LOCAL CONFIG LOADING
# =============================================================

CONFIG_CANDIDATES = [
    Path("/secrets/config.local.json"),   # Cloud Run secret mount
    BASE_DIR / "config.local.json",       # local dev
]

LOCAL_CONFIG_PATH = first_existing(CONFIG_CANDIDATES)

if LOCAL_CONFIG_PATH is None:
    raise FileNotFoundError(
        "Missing local config file. Checked: "
        + ", ".join(str(p) for p in CONFIG_CANDIDATES)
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

VISION_MODEL = "gpt-4o"

if AUDIT_PROVIDER == "vertex":
    AUDIT_MODEL = "gemini-2.5-flash"
elif AUDIT_PROVIDER == "claude":
    AUDIT_MODEL = "claude-sonnet-4-6"
else:
    AUDIT_MODEL = "gpt-4o"

# =============================================================
# API KEYS
# =============================================================

OPENAI_API_KEY = _cfg.get("OPENAI_API_KEY", "")

if not OPENAI_API_KEY:
    raise ValueError(
        "OPENAI_API_KEY is missing in config.local.json — "
        "needed for drawing vision extraction"
    )

# =============================================================
# GOOGLE VERTEX AI + DOCUMENT AI
# =============================================================

GCP_PROJECT = _cfg.get("GCP_PROJECT", "")
GCP_LOCATION = _cfg.get("GCP_LOCATION", "us-central1")
CLAUDE_LOCATION = _cfg.get("CLAUDE_LOCATION", "us-east5")
DOCAI_LOCATION = _cfg.get("DOCAI_LOCATION", "us")
DOCAI_PROCESSOR = _cfg.get("DOCAI_PROCESSOR", "")

# credentials path from config, but allow Cloud Run secret mount override
GCP_CREDENTIALS = _cfg.get("GCP_CREDENTIALS", "/gcp/gcp_credentials.json")
FIREBASE_CREDENTIALS  = _cfg.get("FIREBASE_CREDENTIALS", "./centumake-firebase.json")
FIREBASE_WEB_API_KEY  = _cfg.get("FIREBASE_WEB_API_KEY", "")

GCP_CREDENTIAL_CANDIDATES = [
    Path("/gcp/gcp_credentials.json"),     # Cloud Run secret mount
    BASE_DIR / "gcp_credentials.json",     # local fallback
    Path(GCP_CREDENTIALS),                 # config value / local path
]

GCP_CREDENTIALS_PATH = first_existing(GCP_CREDENTIAL_CANDIDATES)

if not GCP_PROJECT:
    raise ValueError("GCP_PROJECT is missing in config.local.json")
if not DOCAI_PROCESSOR:
    raise ValueError("DOCAI_PROCESSOR is missing in config.local.json")
if GCP_CREDENTIALS_PATH is None:
    raise FileNotFoundError(
        "Missing GCP credentials file. Checked: "
        + ", ".join(str(p) for p in GCP_CREDENTIAL_CANDIDATES)
    )

os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(GCP_CREDENTIALS_PATH.resolve())
GCP_CREDENTIALS = str(GCP_CREDENTIALS_PATH.resolve())

# =============================================================
# FILE ROUTING
# =============================================================

DOC_TYPE_KEYWORDS = {
    "drawing": ["drawing", "drawings", "dwg", "stringer ass", "assembly drawing"],
    "work_order": ["work order", "work item", "router"],
    "process_spec": ["process control", "pcd", "machining", "drilling", "specification"],
    "torque_chart": ["torque", "btc", "bolt chart", "fastener chart"],
    "stress_spec": ["stress relief", "heat treatment", "sr2"],
    "inspection": ["inspection spec", "is2"],
    "cleaning_spec": ["cleaning", "cs1"],
}

# =============================================================
# OUTPUT
# =============================================================

OUTPUT_DIR = "./output_runs"
DB_PATH = "./doc_audit.db"