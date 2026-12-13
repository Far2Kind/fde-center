"""M4.1 Call an LLM and estimate cost per request (openai>=1 SDK)."""
import os
import tiktoken
from openai import OpenAI

client = OpenAI()  # reads OPENAI_API_KEY
MODEL = os.getenv("LLM_MODEL", "gpt-6-luna")  # any current chat model your account has; check the deprecations page
# Practice prices in USD per 1M tokens. Replace with the real numbers from your provider's pricing page.
PRICE_IN_PER_M = float(os.getenv("PRICE_IN_PER_M", "0.10"))
PRICE_OUT_PER_M = float(os.getenv("PRICE_OUT_PER_M", "0.50"))

system_msg = "You help mobile carrier retail staff. Answer in 3 short bullets."
passages = [
    "Check-out procedure: verify ID, scan barcode, confirm plan.",
    "Return policy: within 14 days with receipt, no damage.",
    "SIM activation: insert SIM, reboot phone, confirm signal.",
]
question = "How do I activate a new SIM for a customer?"
messages = [
    {"role": "system", "content": system_msg},
    {"role": "user", "content": "Context:\n" + "\n".join(passages) + "\n\nQuestion: " + question},
]

# Local estimate before the call (o200k_base is the tokenizer of recent OpenAI models; other providers differ)
enc = tiktoken.get_encoding("o200k_base")
print("Estimated prompt tokens:", sum(len(enc.encode(m["content"])) for m in messages))

kwargs = {"model": MODEL, "messages": messages, "max_completion_tokens": int(os.getenv("MAX_OUT", "800"))}
if os.getenv("TEMPERATURE"):  # some reasoning models only accept the default temperature; check the model page
    kwargs["temperature"] = float(os.environ["TEMPERATURE"])
resp = client.chat.completions.create(**kwargs)

u = resp.usage  # the provider's exact count, use this for billing math
cost = u.prompt_tokens / 1e6 * PRICE_IN_PER_M + u.completion_tokens / 1e6 * PRICE_OUT_PER_M
print(f"Prompt tokens: {u.prompt_tokens}  Completion tokens: {u.completion_tokens}")
print(f"Cost per request: ${cost:.6f}  |  150 requests/day for 30 days: ${cost * 150 * 30:.2f}")
print("\n--- answer ---\n" + (resp.choices[0].message.content or ""))
