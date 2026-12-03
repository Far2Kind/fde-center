"""M4.2 Structured JSON output with schema validation and repair retries (openai>=1 SDK)."""
import csv, json, os, time
from jsonschema import ValidationError, validate
from openai import OpenAI

client = OpenAI()
MODEL = os.getenv("LLM_MODEL", "gpt-5-mini")
SCHEMA = json.load(open("restock_schema.json"))
SYSTEM_PROMPT = open("prompt_restock.txt").read()


def call_model(messages):
    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        max_completion_tokens=1500,
        response_format={"type": "json_object"},  # forces syntactically valid JSON; the schema check below still matters
    )
    return resp.choices[0].message.content or "", resp.usage


def check(text):
    try:
        obj = json.loads(text)
        validate(instance=obj, schema=SCHEMA)
        return True, "", obj
    except json.JSONDecodeError as e:
        return False, f"not JSON: {e}", None
    except ValidationError as e:
        return False, e.message, None


tests = [
    "How should we restock prepaid SIM cards in store B3? Cite manual pages.",
    "List steps to restock data-only SIMs and assign roles.",
    "What are the safety checks for moving SIM inventory from backroom to floor?",
    "Provide a checklist for SIM restock after a weekend delivery.",
    "Which manual pages cover SIM activation and shelf placement?",
]
with open("validation_log.csv", "a", newline="") as f:
    log = csv.writer(f)
    for q in tests:
        start = time.time()
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": q}]
        text, usage = call_model(messages)
        ok, err, obj = check(text)
        attempts = 1
        while not ok and attempts < 3:  # up to 2 repair retries
            messages += [{"role": "assistant", "content": text},
                         {"role": "user", "content": f"That JSON failed validation: {err}. Return only the corrected JSON object."}]
            text, usage = call_model(messages)
            ok, err, obj = check(text)
            attempts += 1
        log.writerow([time.strftime("%Y-%m-%dT%H:%M:%S"), q, ok, attempts, usage.total_tokens, round(time.time() - start, 2), err])
        print(f"{q[:45]:45}  valid={ok}  attempts={attempts}")
