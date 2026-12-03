# Live API smoke checks

These scripts make live provider calls using locally configured credentials. They are separate from the offline tests in tests/.

Run an explicitly selected script as a module from the repository root when a live check is needed, for example `.venv/bin/python -B -m scripts.smoke.test_gemini`. Review its requested model and request count first.

The normal research demonstration starts at results/final_v2 and docs/final_v2. Offline reproduction uses `.venv/bin/python -B docs/final_v2/reproduce.py`.
