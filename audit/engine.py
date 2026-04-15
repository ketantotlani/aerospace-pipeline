import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from audit.prompts import build_prompt

executor  = ThreadPoolExecutor(max_workers=2)
semaphore = None

def _get_semaphore():
    global semaphore
    if semaphore is None:
        from config import AUDIT_PROVIDER
        # Claude on Vertex has strict rate limits — max 2 concurrent
        limit = 2 if AUDIT_PROVIDER == "claude" else 4
        semaphore = asyncio.Semaphore(limit)
    return semaphore

def _call_openai(prompt: str) -> str:
    from openai import OpenAI
    from config import OPENAI_API_KEY, AUDIT_MODEL
    client   = OpenAI(api_key=OPENAI_API_KEY)
    response = client.chat.completions.create(
        model=AUDIT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=16384,
    )
    return response.choices[0].message.content.strip()

def _call_vertex(prompt: str) -> str:
    import vertexai
    from vertexai.generative_models import GenerativeModel
    from config import GCP_PROJECT, GCP_LOCATION, GCP_CREDENTIALS, AUDIT_MODEL

    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = os.path.abspath(GCP_CREDENTIALS)
    vertexai.init(project=GCP_PROJECT, location=GCP_LOCATION)
    model = GenerativeModel(AUDIT_MODEL)

    generation_config = {
        "temperature": 0,
        "max_output_tokens": 16384,
        "thinking_config": {"thinking_budget": 0},
    }

    try:
        response = model.generate_content(
            prompt,
            generation_config=generation_config
        )
        return response.text.strip()
    except Exception as e:
        if "no parts" in str(e).lower() or "MAX_TOKENS" in str(e) or "finish_reason" in str(e):
            print(f"  [Vertex] Empty response — returning null")
            return "null"
        raise

def _call_claude(prompt: str) -> str:
    import anthropic
    from config import GCP_PROJECT, GCP_LOCATION, CLAUDE_LOCATION, GCP_CREDENTIALS, AUDIT_MODEL

    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = os.path.abspath(GCP_CREDENTIALS)

    client = anthropic.AnthropicVertex(
        project_id=GCP_PROJECT,
        region=CLAUDE_LOCATION,
    )

    message = client.messages.create(
        model=AUDIT_MODEL,
        max_tokens=16384,
        temperature=0,
        messages=[
            {"role": "user", "content": prompt}
        ]
    )
    return message.content[0].text.strip()

def _call_provider(prompt: str) -> str:
    from config import AUDIT_PROVIDER
    if AUDIT_PROVIDER == "vertex":
        return _call_vertex(prompt)
    elif AUDIT_PROVIDER == "claude":
        return _call_claude(prompt)
    return _call_openai(prompt)

def _get_retry_wait(provider: str, attempt: int) -> int:
    """Return wait time in seconds based on provider and attempt number."""
    if provider == "claude":
        # Claude on Vertex needs longer waits
        return 60 * (attempt + 1)
    return 15 * (attempt + 1)

def _get_max_attempts(provider: str) -> int:
    if provider == "claude":
        return 8
    return 5

async def _run_agent(agent_num, prompt_text: str) -> dict:
    async with _get_semaphore():
        from config import AUDIT_PROVIDER
        print(f"  [Agent {agent_num}] running...")
        loop        = asyncio.get_event_loop()
        max_attempts = _get_max_attempts(AUDIT_PROVIDER)

        for attempt in range(max_attempts):
            try:
                text = await loop.run_in_executor(
                    executor, _call_provider, prompt_text
                )
                print(f"  [Agent {agent_num}] done")
                return {"prompt": agent_num, "raw": text}
            except Exception as e:
                if "429" in str(e) or "quota" in str(e).lower() or "rate" in str(e).lower():
                    wait = _get_retry_wait(AUDIT_PROVIDER, attempt)
                    print(f"  [Agent {agent_num}] rate limited, waiting {wait}s...")
                    await asyncio.sleep(wait)
                else:
                    raise

        raise Exception(f"Agent {agent_num} failed after {max_attempts} attempts")

async def run_audit(context: str, doc_list: str, selected: list) -> dict:
    from config import AUDIT_PROVIDER
    print(f"[Audit] Provider: {AUDIT_PROVIDER.upper()}")
    print(f"[Audit] Running agents {selected}...")

    # For Claude — run sequentially to avoid rate limits
    # For others — run in parallel
    if AUDIT_PROVIDER == "claude":
        print("[Audit] Claude detected — running agents sequentially to avoid rate limits...")
        results = []
        for n in selected:
            result = await _run_agent(n, build_prompt(n, context, doc_list))
            results.append(result)
            if n != selected[-1]:
                print(f"[Audit] Waiting 30s before next agent...")
                await asyncio.sleep(30)
    else:
        tasks   = [
            _run_agent(n, build_prompt(n, context, doc_list))
            for n in selected
        ]
        results = await asyncio.gather(*tasks)

    non_null = [r for r in results if r["raw"].strip().lower() != "null"]

    if len(non_null) > 1:
        findings_text = ""
        for r in results:
            findings_text += f"\n\n=== FINDINGS FROM AGENT {r['prompt']} ===\n{r['raw']}"

        print("[Audit] Waiting 30s before consolidation...")
        await asyncio.sleep(30)

        print("[Audit] Running consolidation agent...")
        consolidation = await _run_agent(
            "C",
            build_prompt("C", context, doc_list, findings_text)
        )
        consolidated = consolidation["raw"]
    elif len(non_null) == 1:
        consolidated = non_null[0]["raw"]
    else:
        consolidated = "null"

    return {
        "individual":   results,
        "consolidated": consolidated
    }

def run_audit_sync(context: str, doc_list: str, selected: list) -> dict:
    return asyncio.run(run_audit(context, doc_list, selected))