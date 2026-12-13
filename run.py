"""Start a local demonstration. Python 3.11+ and no pip packages required."""
import argparse
import logging
import os
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server

from app.database import initialize, seed_demo, seed_demo_average_ratings
from app.server import Application
from app.demo_sla import seed_exam_sla
from app.demo_exam import seed_exam_data
from app.scheduler import run_sla_reminders
from app.config import load_env
from app.llm import build_classifier
from app.ml import Classifier


class ThreadedServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--database", default=str(Path(__file__).parent / "instance" / "routing.sqlite3"))
    parser.add_argument("--sprint", type=int, choices=[1, 2], default=2, help="Demo mode: 1 for the core baseline; 2 for the complete 16-story release.")
    parser.add_argument("--demo", action="store_true", help="Create demo accounts and seed synthetic rating examples.")
    parser.add_argument("--secure-cookies", action="store_true", help="Enable only behind HTTPS.")
    parser.add_argument("--no-scheduler", action="store_true", help="Disable background retraining, alert escalation, SLA reminders, and retention anonymization.")
    parser.add_argument("--ai", choices=["auto", "local", "gemini"], help="Override AI_ROUTER from .env.")
    args = parser.parse_args()
    load_env(Path(__file__).resolve().parent)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    if args.demo:
        # Classroom alarms must never send real emails.
        os.environ["CAMPUS_ROUTE_DEMO_NO_EMAIL"] = "1"
    initialize(args.database)
    try:
        classifier = build_classifier(Path(__file__).resolve().parent, args.ai)
    except ValueError as error:
        parser.error(str(error))
    app = Application(args.database, sprint=args.sprint, secure_cookies=args.secure_cookies, classifier=classifier)
    app.show_demo_accounts = args.demo and os.environ.get("CAMPUS_ROUTE_SHOW_DEMO_ACCOUNTS", "1") == "1"
    app.show_exam_accounts = args.demo and os.environ.get("CAMPUS_ROUTE_EXAM_DATA", "1") == "1"
    if args.demo:
        seed_demo(args.database)
        demo_classifier = Classifier(Path(__file__).resolve().parent / "data" / "training.json")
        seed_demo_average_ratings(args.database, demo_classifier)
        if os.environ.get("CAMPUS_ROUTE_EXAM_SLA", "1") == "1":
            seed_exam_sla(args.database, demo_classifier)
            print("Synthetic exam SLA fixtures ready (Overdue / On Time).")
        if app.show_exam_accounts:
            seed_exam_data(args.database, demo_classifier)
            print("Synthetic exam data ready (feedback, review, attachments, privacy and analytics).")
        if not args.no_scheduler and os.environ.get("CAMPUS_ROUTE_EXAM_SLA", "1") == "1":
            run_sla_reminders(args.database)
        print("Demo data ready. Classroom email delivery is disabled.")
    if not args.no_scheduler:
        app.start_scheduler()
    status = classifier.status()
    print(f"AI mode: {status['provider']} | Model: {status['model']}")
    if status['provider'] == 'gemini' and not status['configured']:
        print("Gemini key missing: requests will be saved for staff review. Run setup_gemini_windows.bat or python scripts/configure_gemini.py.")
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print("Development server exposed beyond localhost. Use synthetic data only.")
    try:
        with make_server(args.host, args.port, app, server_class=ThreadedServer) as server:
            release_label = "Sprint 1 demo" if args.sprint == 1 else "Complete 16-story release"
            print(f"\nAI Student Routing - {release_label}\nOpen http://{args.host}:{args.port}\nPress Ctrl+C to stop.\n", flush=True)
            server.serve_forever()
    except OSError as error:
        print(f"Could not start the server: {error}\nTry another port: python run.py --demo --port 8001")
        raise SystemExit(1) from error
    except KeyboardInterrupt:
        print("\nServer stopped.")


if __name__ == "__main__":
    main()
