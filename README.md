# Campus Route — AI Student Request Routing and Support System

Project 1.11 | Practice group 10P

Campus Route is a classroom prototype for student requests, AI-assisted department routing, staff review, messaging, notifications, emergency alerts, analytics and privacy workflows.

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

[Documentation build instructions](docs/documentation/README.md) · [Demo guide](docs/demo_guide.md) · [Hosted demo](https://campus-route-asrs.onrender.com)
