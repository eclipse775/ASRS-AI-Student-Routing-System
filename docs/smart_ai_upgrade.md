# Campus Route Smart AI 2.2 — cumulative local classifier update

## Installation

This patch includes all previous local AI upgrades (multilingual vocabulary, 2.0, 2.1 and 2.2). It can be installed directly on the original uploaded Campus Route project; earlier updates are not required. Back up the working project and stop the server. Extract the ZIP and merge files into their corresponding project folders; do not replace entire folders or reset the database. Only `app/language.py` and `app/ml.py` replace original runtime files; `app/smart_intake.py`, `app/context_intake.py` and `app/intent_intake.py` are new runtime modules relative to the original. The frontend, service API, database schema, emergency rules, Gemini provider, original training data and runtime dependencies are unchanged. The separate intake revision is `smart-intake-2.2`; model version still identifies the training data hash.

## How the model works

The model remains a supervised multinomial Naive Bayes classifier trained on 96 labeled examples, with a deterministic preprocessing and safety layer. Previous additions include multilingual topic normalization, common Latin-script Russian/Kazakh aliases, conservative one-edit typo recovery, and cross-department conflict review. Version 2.2 adds bounded same-clause cue pairs for selected academic, finance, IT and health intents; protection of common words from false spelling recovery; explicit English resolved-topic recognition; and contrast-clause conflict detection. Complementary cues must occur nearby; rules do not provide general language understanding, translation or embeddings. Original request text is preserved. The existing default routing threshold (0.65) and emergency bypass are unchanged. Uncertain requests may still require staff review. Scores are not calibrated real-world probabilities.

## Verify on your Mac before deployment

Open Terminal in your project root, using your usual Python interpreter or environment:

```sh
python3 -m unittest tests.test_local_multilingual tests.test_smart_intake tests.test_context_intake tests.test_intent_intake -v
python3 scripts/evaluate_intent_ai.py
python3 scripts/evaluate_model.py
python3 scripts/evaluate_local_multilingual.py
python3 scripts/evaluate_smart_ai.py
python3 scripts/evaluate_context_ai.py
ulimit -n 4096
python3 -m unittest discover -s tests
```

Start the website using your normal local-AI startup command. Check examples from the evaluation files via the student portal, then verify support and administrator workflows. Use synthetic requests. Run your existing browser and US10 JavaScript tests separately; this patch does not overwrite those scripts. Commit and deploy only after local verification. To roll back, revert the patch commit or restore the backed-up runtime files. GitHub and Render have not been changed by this package.

## Development evidence

All benchmark cases are authored synthetic examples. These challenges informed the rules and are not independent real-world validation. At threshold 0.65:

| Benchmark | Correct routing or review decisions | Incorrect automatic routes |
|---|---:|---:|
| Original English holdout | 40/40 | 0 |
| Multilingual development challenge | 44/48 (32 correct auto, 12 correct review) | 0 |
| Smart AI development challenge | 48/53 (35 correct auto, 13 correct review) | 0 |
| Latin-script/context development challenge | 21/24 (13 correct auto, 8 correct review) | 0 |
| New intent/current-topic challenge | 36/40 (24 correct auto, 12 correct review) | 0 |

On the new 40-case challenge, 2.1 made 19 correct decisions with two inappropriate automatic routes; 2.2 made 36 correct decisions with zero inappropriate automatic routes. Four clear requests still go to staff review. The benchmark is intentionally targeted to known limitations and used in development. It cannot establish general accuracy. It evaluates routing, not emergency detection or medical advice. The 35 focused AI unit tests passed. See `docs/evidence/smart_ai_2_2/` for benchmark logs, before/after results and test logs. Previous version evidence is historical.

Full Python regression on the patched uploaded project: **260 tests passed in 144.674 seconds** (exit status 0; original 225 tests plus 35 AI-focused tests). Python 3.13.5 in a Linux environment, not the user's Mac. The run emitted SQLite resource warnings about unclosed connections, which were not addressed by this AI patch. Browser checks were not rerun. See `docs/evidence/smart_ai_2_2/full_python_regression.txt`. Do not combine these tests with older browser results as if they were one new run.
