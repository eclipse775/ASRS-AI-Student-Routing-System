# Campus Route — AI Student Request Routing and Support System

Project 1.11 | Practice group 10P

Campus Route is a classroom prototype for student requests, AI-assisted department routing, staff review, messaging, notifications, emergency alerts, analytics and privacy workflows.

## Live Demo

Campus Route is deployed on Railway.

[Open Campus Route](https://asrs-ai-student-routing-system-production.up.railway.app)

This deployment is intended for classroom demonstration and uses synthetic data.

## Run locally (macOS, Windows or Linux)

Python 3.11 or newer is required. The runtime uses the Python standard library.

```sh
python3 run.py --demo --ai local
```

Open http://localhost:8000. Use only synthetic demo data; do not enter real student information or reuse real passwords. The local database is created automatically and is excluded from Git.

Smart AI 2.2 uses lightweight multilingual classification and conservative manual review. Gemini is optional; see [API configuration](API_START_RU.md) and `.env.example`. Never commit `.env` or an API key.

## Tests

```sh
python3 -m unittest discover -s tests -v
node --test tests/test_us10.cjs
python3 scripts/evaluate_intent_ai.py
```

Node.js is needed for the JavaScript tests and optional browser checks, not the application runtime. See [testing](docs/testing.md) and [AI upgrade](docs/smart_ai_upgrade.md) for details and benchmark limitations.

## Project structure

- `app/` — backend and AI
- `static/` — frontend
- `data/` — training and evaluation datasets
- `tests/`, `scripts/` — automated tests and tools
- `docs/` — project documents, evidence and [UI mockups](docs/documentation/ui)

[Documentation build instructions](docs/documentation/README.md) · [Demo guide](docs/demo_guide.md) · [Hosted demo](https://asrs-ai-student-routing-system-production.up.railway.app)

### Classroom demo login

The sign-in page shows three demo account cards when started with `--demo`. Choose **Use account**, then **Sign in**. Set `CAMPUS_ROUTE_SHOW_DEMO_ACCOUNTS=0` to hide the cards. Ordinary runs without `--demo` never expose them. Use only synthetic data in the publicly accessible demo. Hiding the cards does not disable existing demo accounts; remove or restrict those accounts before real deployment.

On macOS, double-click `Start_Campus_Route.command` (Python 3.11+ must already be installed). It opens the local demo in your browser; leave its window running. If macOS blocks the file, open your usual project launcher instead.


## Final exam demo fixtures

Start with `--demo` and a dedicated synthetic database. Exam data is created automatically with `CAMPUS_ROUTE_EXAM_DATA=1` and `CAMPUS_ROUTE_EXAM_SLA=1` (defaults). Demo mode disables SMTP delivery, including simulated emergency emails; in-app alerts and reminders still work. Never use a production database or real personal information.

The main student, support and administrator credentials are unchanged. The fourth login card is a disposable student for the privacy task only: `250103031@sdu.edu.kz` / `Student123!`. After its deletion, restarting the demo recreates a new disposable identity and request; the previous identity stays anonymized.

The fixtures cover all five departments, two manual review cases, open and resolved requests, feedback, an active conversation, a downloadable attachment, overdue/on-time SLA cases, a missed-emergency scenario and a disposable privacy request. The fresh database has 21 synthetic requests including the original five rated examples. Synthetic ratings, response times and routing agreement are not empirical performance metrics.

The supplied sample PNG is available at `/exam_wifi_example.png` on the deployed website after updating. Download and use it in the attachment task; no real information is in the file. Create the task-specific titles `Exam Tuition 01`, `Exam Review 02`, `Exam Emergency 04`, `Exam RU 06`, `Exam KZ 06`, and `Exam Attachment 11` during the tasks, not at startup, to avoid ambiguity. For repeat evaluations use a fresh demo database or unique titles, and use backup fixtures `Exam Demo Finance Backup`, `Exam Demo Manual Review A/B`, and `Exam Demo Feedback A/B/C` as appropriate. Existing completed exam tasks are not reset automatically. SLA seed refreshes the prepared on-time deadline on startup when needed.

Run the exam-specific checks with `python -m unittest tests.test_exam_demo -v`.

## Latest Testing Results — December 13, 2026

- Python tests: 253/253 passed.
- JavaScript tests: 13/13 passed.
- Total: 266/266 automated tests passed locally.
- Local AI evaluation: 40 synthetic cases with no incorrect automatic routing decisions.
- Previous testing on December 7: 329 automated checks passed, including browser tests.
- Railway deployment: public homepage accessible.

Full browser regression testing on Railway and live Gemini API verification are still pending.
