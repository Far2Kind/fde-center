# Architect (CCAR-P) question bank

`build.py` writes `../architect.json` from `content.py` (study content) and `q_d*.py` (questions).

- The bank is append-only. Questions already in architect.json are kept exactly (same qid, same option order), so saved answers and attempt history stay valid.
- To add a mock: add questions with a new mock letter (D, E, ...) to the q_d*.py files, weighted 13/9/15/12/11/5/5, then run `python3 build.py`.
- Never edit or delete an existing question in place. Fix it by adding a corrected version.
