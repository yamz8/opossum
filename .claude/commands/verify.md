---
description: Run the full opossum verification gate and report exactly what passed or failed
---

Verify opossum. Arguments (if any): $ARGUMENTS

1. Run `python3 tools/check.py` — unit tests, corpus invariants, a fuzz sweep
   and an end-to-end CLI run. If the user named a scope in the arguments
   (`network`, a seed count, a file path), pass it through as `--network`,
   `--fuzz N` or `--file PATH`.
2. If anything fails, do not just report the stage name. For a fuzz failure,
   reproduce the input first:

   ```sh
   python3 -c "from tests.generator import document; print(document(SEED))"
   ```

   then narrow it to the smallest document that still violates the invariant
   and fix the cause, not the symptom.
3. When the change touched `parser.py`, `model.py` or `edit.py`, also run
   `python3 tools/check.py --fuzz 20000 --network` before declaring it good.
4. Report the actual numbers: tests run, fixtures checked, seeds swept, and
   whether the real lists were included. If a stage was skipped, say so.

Do not weaken an invariant to make it pass. If an invariant is genuinely wrong,
say why and propose the change explicitly rather than editing it quietly.
