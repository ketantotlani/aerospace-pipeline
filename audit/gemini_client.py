import os
import google.generativeai as genai
from config import GCP_CREDENTIALS, GEMINI_MODEL

def get_client():
    """
    Authenticate Gemini using the same GCP service account credentials.
    The service account needs 'Vertex AI User' role added in IAM.
    """
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = os.path.abspath(GCP_CREDENTIALS)

    # Option A — use API key (simpler, get from aistudio.google.com)
    api_key = os.getenv("GEMINI_API_KEY", "")
    if api_key:
        genai.configure(api_key=api_key)
    else:
        # Option B — use service account via Vertex AI
        import vertexai
        from vertexai.generative_models import GenerativeModel
        vertexai.init(project=os.getenv("GCP_PROJECT"), location="us-central1")

    return genai.GenerativeModel(GEMINI_MODEL)

def call_gemini(prompt: str) -> str:
    """Single call to Gemini, returns text response."""
    model = get_client()
    response = model.generate_content(
        prompt,
        generation_config={
            "temperature": 0,
            "max_output_tokens": 4000,
        }
    )
    return response.text.strip()