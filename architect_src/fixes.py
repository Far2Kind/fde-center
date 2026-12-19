# Corrections to frozen questions after fact-checking against docs (2026-12-19).
# (qid, old text, new text). Applied to question, options and why. Option order never changes.
FIX = [
 ("A10", "It also wants Anthropic-hosted session management.", "It would also like Anthropic to host session management if possible."),
 ("A10", "ZDR controls retention, not where data is processed, and the runtime is outside the GCP org.", "ZDR controls retention, not where data is processed, and Managed Agents stores sessions server-side, outside the GCP org."),
 ("A10", "Managed Agents runs on Anthropic's infrastructure, which breaks the binding residency constraint.", "Managed Agents keeps session history and transcripts in Anthropic's service, outside the GCP org, even with a self-hosted sandbox."),
 ("A11", "Anthropic hosts the loop, session state and sandbox, which matches no-ops and no residency constraint.", "Anthropic runs the loop and stores sessions, and the sandbox can be Anthropic-managed, so there is nothing to operate."),
 ("B11", "Anthropic-hosted, so a new vendor path.", "Runs on Anthropic's own service, a new vendor relationship for this company."),
 ("B17", "Most prefix input is billed at cache-read rates, about a tenth", "Most prefix input is billed at the cache-read rate, a small fraction of base"),
 ("A69", "Read-only analysis and planning.", "Plan mode explores the code and proposes a plan without editing files."),
 ("A69", "Not meant for read-only planning.", "dontAsk auto-denies anything that would prompt; it suits unattended runs, not planning."),
]
