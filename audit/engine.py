import asyncio
from openai import AsyncOpenAI
from config import OPENAI_API_KEY, AUDIT_MODEL
from audit.prompts import build_prompt

aclient = AsyncOpenAI(api_key=OPENAI_API_KEY)

async def _run_prompt(prompt_num: int, prompt_text: str) -> dict:
    import time
    print(f"  [P{prompt_num}] running...")
    for attempt in range(5):
        try:
            response = await aclient.chat.completions.create(
                model=AUDIT_MODEL,
                messages=[{"role": "user", "content": prompt_text}],
                temperature=0,
                max_tokens=3000,
            )
            text = response.choices[0].message.content.strip()
            print(f"  [P{prompt_num}] done")
            return {"prompt": prompt_num, "raw": text}
        except Exception as e:
            if "rate_limit" in str(e).lower() or "429" in str(e):
                wait = 15 * (attempt + 1)
                print(f"  [P{prompt_num}] rate limited, waiting {wait}s...")
                await asyncio.sleep(wait)
            else:
                raise
    raise Exception(f"P{prompt_num} failed after 5 attempts")

async def run_audit(context: str, doc_list: str) -> list[dict]:
    """
    Run P1-P7 in parallel, then P8 with all results.
    Returns list of findings dicts.
    """
    print("[Audit] Running P1-P7 in parallel...")
    tasks = [
        _run_prompt(n, build_prompt(n, context, doc_list))
        for n in [1, 2, 3, 4, 5, 6, 7]
    ]
    results = await asyncio.gather(*tasks)

    # Build findings text for P8
    findings_text = ""
    for r in results:
        findings_text += f"\n\n=== FINDINGS FROM PROMPT {r['prompt']} ===\n{r['raw']}"

    print("[Audit] Running P8 deduplication...")
    p8_result = await _run_prompt(8, build_prompt(8, context, doc_list, findings_text))

    return {
        "individual": results,
        "consolidated": p8_result["raw"]
    }

def run_audit_sync(context: str, doc_list: str) -> dict:
    """Sync wrapper for CLI usage."""
    return asyncio.run(run_audit(context, doc_list))