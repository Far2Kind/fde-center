# Architect (CCAR-P) question bank

`build.py` writes `../architect.json` from `content.py` (study content) and `q_d*.py` (questions).

- The bank is append-only. Questions already in architect.json are kept exactly (same qid, same option order), so saved answers and attempt history stay valid.
- To add a mock: add questions with a new mock letter (D, E, ...) to the q_d*.py files, weighted 13/9/15/12/11/5/5, then run `python3 build.py`.
- Never edit or delete an existing question in place. Fix it by adding a corrected version.

## Status (2026-12-19)
- Mocks A to C: warm-up level. Mocks D to F: exam level (long scenarios with numbers, all options plausible, 5-option "choose two").
- `dupcheck.py` flags any new question that overlaps 70% or more with an existing one. Run it before every build.
- `fixes.py` holds text corrections to frozen questions after fact-checking (option order never changes).
- Next: Mocks G to J (280 questions) to reach 700, same mix 13/9/15/12/11/5/5 per mock.
