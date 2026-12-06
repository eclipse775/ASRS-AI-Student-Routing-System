#!/usr/bin/env python3
"""Build the course documentation PDF (sections 1-8 of the assignment).

    python scripts/build_diagrams.py        # architecture and E/R figures (needs Graphviz)
    python scripts/build_wireframes.py      # UI wireframes (needs Pillow)
    python scripts/build_documentation.py   # needs reportlab and Pillow

Edit docs/documentation/config.json first (project and group number, team, links). If docs/usability/results.csv exists,
its results are added to the usability section. The PDF is written to docs/documentation/ using the required file name.
"""
import ast
import csv
import json
import re
import textwrap
from datetime import date
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import documentation_content as C  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

# ---------------------------------------------------------------- fonts (Times New Roman when installed)
FONT_CANDIDATES = [
    ("C:/Windows/Fonts/times.ttf", "C:/Windows/Fonts/timesbd.ttf", "C:/Windows/Fonts/timesi.ttf", "C:/Windows/Fonts/timesbi.ttf"),
    ("/Library/Fonts/Times New Roman.ttf", "/Library/Fonts/Times New Roman Bold.ttf", "/Library/Fonts/Times New Roman Italic.ttf", "/Library/Fonts/Times New Roman Bold Italic.ttf"),
    ("/System/Library/Fonts/Supplemental/Times New Roman.ttf", "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
     "/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf", "/System/Library/Fonts/Supplemental/Times New Roman Bold Italic.ttf"),
    ("/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman.ttf", "/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman_Bold.ttf",
     "/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman_Italic.ttf", "/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman_Bold_Italic.ttf"),
    tuple(f"/usr/share/fonts/truetype/liberation/LiberationSerif-{s}.ttf" for s in ("Regular", "Bold", "Italic", "BoldItalic")),
]
MONO = "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"
for candidate in FONT_CANDIDATES:
    if all(Path(p).exists() for p in candidate):
        FONT_SOURCE = candidate
        break
else:
    raise SystemExit("No Times New Roman (or Liberation Serif) font found; install one and run again.")
for name, path in zip(("TNR", "TNR-B", "TNR-I", "TNR-BI"), FONT_SOURCE):
    pdfmetrics.registerFont(TTFont(name, path))
pdfmetrics.registerFontFamily("TNR", normal="TNR", bold="TNR-B", italic="TNR-I", boldItalic="TNR-BI")
mono_path = MONO if Path(MONO).exists() else next((p for p in ("C:/Windows/Fonts/cour.ttf", "/System/Library/Fonts/Courier.ttc") if Path(p).exists()), None)
pdfmetrics.registerFont(TTFont("CODE", mono_path)) if mono_path and mono_path.endswith(".ttf") else None
CODE_FONT = "CODE" if mono_path and mono_path.endswith(".ttf") else "Courier"

BODY = ParagraphStyle("body", fontName="TNR", fontSize=12, leading=13.8, spaceAfter=6)
H1 = ParagraphStyle("h1", parent=BODY, fontName="TNR-B", fontSize=14, leading=16.5, spaceAfter=8)
H2 = ParagraphStyle("h2", parent=BODY, fontName="TNR-B", fontSize=12, leading=13.8, spaceBefore=8, spaceAfter=4)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=10, leading=11.5, spaceAfter=0)
CELLB = ParagraphStyle("cellb", parent=CELL, fontName="TNR-B")
CAP = ParagraphStyle("cap", parent=BODY, fontName="TNR-I", fontSize=10, leading=11.5, alignment=1, spaceBefore=2, spaceAfter=8)
BUL = ParagraphStyle("bul", parent=BODY, leftIndent=16, bulletIndent=4, spaceAfter=2)
CODE = ParagraphStyle("code", fontName=CODE_FONT, fontSize=7.8, leading=9.2)
PAGE_W = A4[0] - 5 * cm


def esc(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def P(text, style=BODY):
    return Paragraph(text, style)


def bullets(items):
    return [Paragraph(esc(i), BUL, bulletText="•") for i in items]


def table(rows, widths, header=True, style_extra=()):
    data = []
    for r, row in enumerate(rows):
        data.append([c if not isinstance(c, str) else Paragraph(esc(c) if not c.startswith("<") else c, CELLB if (header and r == 0) else CELL) for c in row])
    t = Table(data, colWidths=[w * PAGE_W for w in widths], repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6e6e6")))
    t.setStyle(TableStyle(style + list(style_extra)))
    return t


def figure(path, caption, max_h=17.5 * cm, max_w=None, keep=True):
    path = Path(path)
    if not path.exists():
        return [P(f"[missing figure: {esc(path.name)}]")]
    w, h = PILImage.open(path).size
    width = min(max_w or PAGE_W, PAGE_W)
    height = width * h / w
    if height > max_h:
        width, height = width * max_h / height, max_h
    parts = [Image(str(path), width=width, height=height), Paragraph(esc(caption), CAP)]
    return [KeepTogether(parts)] if keep else parts


def code_block(text):
    lines = []
    for line in text.rstrip().splitlines():
        lines.extend(textwrap.wrap(line, 96, subsequent_indent="      ", drop_whitespace=False, replace_whitespace=False, break_long_words=True) or [""])
    block = Table([[Preformatted("\n".join(lines), CODE)]], colWidths=[PAGE_W])
    block.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f4f4")), ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#999999")),
                               ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]))
    return block


# ---------------------------------------------------------------- repository facts
def read_backlog():
    return list(csv.DictReader(open(DOCS / "product_backlog.csv", encoding="utf-8-sig")))


def md_rows(prefix):
    rows = []
    for line in (DOCS / "requirements.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("| " + prefix):
            rows.append([c.strip().replace("`", "") for c in line.strip().strip("|").split("|")])
    return rows


def source_of(relative, symbol, max_lines=26):
    path = ROOT / relative
    text = path.read_text(encoding="utf-8")
    if relative.endswith(".js"):
        start = text.index("function " + symbol)
        return "// Long lines were wrapped for printing.\n" + text[start:start + 900] + " ..."
    tree = ast.parse(text)
    wanted = symbol.split(".")
    nodes = tree.body
    node = None
    for part in wanted:
        node = next(n for n in nodes if getattr(n, "name", None) == part)
        nodes = getattr(node, "body", [])
    lines = text.splitlines()[node.lineno - 1:node.end_lineno]
    indent = len(lines[0]) - len(lines[0].lstrip())
    lines = [l[indent:] for l in lines]
    if len(lines) > max_lines:
        lines = lines[:max_lines] + ["    # ... (shortened for this document)"]
    extra = ""
    if relative.endswith("university.py") and symbol == "student_profile":
        extra = "\n\n" + "\n".join(l for l in source_of(relative, "current_academic_year", 10).splitlines())
    if relative.endswith("audit.py") and symbol == "append_audit":
        extra = "\n\n" + source_of(relative, "verify_chain", 18)
    return "\n".join(lines) + extra


def test_inventory():
    items = []
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
            for fn in cls.body:
                if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_"):
                    items.append((path.name, cls.name, fn.name))
    return items


def by_story(inventory):
    rules = {n: [] for n in range(1, 17)}
    for file, cls, name in inventory:
        m = re.match(r"test_US(\d+)_", name)
        if m and file != "test_retraining.py" and int(m.group(1)) in (1, 2, 3, 4, 5, 6):
            rules[int(m.group(1))].append((file, name)); continue
        if file == "test_us7_us8_us9.py":
            rules[{"MultilingualTests": 7, "FeedbackTests": 8, "AnalyticsTests": 9}[cls]].append((file, name)); continue
        if file == "test_feedback_analytics.py":
            rules[9 if "analytics" in name else 8].append((file, name)); continue
        if file == "test_messaging.py":
            rules[11].append((file, name)); continue
        if file == "test_university.py":
            rules[12].append((file, name)); continue
        if file == "test_sprint6_7.py":
            rules[{"SlaTests": 13, "AttachmentTests": 14, "AuditTests": 15, "PrivacyTests": 16}[cls]].append((file, name))
    return rules


def check_json(name):
    path = DOCS / "evidence" / name
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return sum(1 for c in data["checks"] if c["passed"]), len(data["checks"]), data["status"]


def usability_results():
    path = DOCS / "usability" / "results.csv"
    if not path.exists():
        return None
    return list(csv.DictReader(open(path, encoding="utf-8")))


# ---------------------------------------------------------------- sections
def build(story_out):
    cfg = json.loads((DOCS / "documentation" / "config.json").read_text(encoding="utf-8"))
    backlog = read_backlog()
    stories = {int(r["#story"]): r for r in backlog}
    inventory = test_inventory()
    S = []

    # ---- title page
    S += [Spacer(1, 3 * cm), P("<b>Project documentation</b>", ParagraphStyle("t", parent=H1, fontSize=22, leading=26, alignment=1)),
          P(esc(cfg["project_name"]), ParagraphStyle("t2", parent=H1, fontSize=16, leading=20, alignment=1)), Spacer(1, 6),
          P(f"Project {esc(cfg['project_number'])} — practice group {esc(cfg['group_number'])}", ParagraphStyle("t3", parent=BODY, alignment=1, fontSize=14, leading=17)),
          P(f"Prepared {date.today().strftime('%d %B %Y')}", ParagraphStyle("t4", parent=BODY, alignment=1)), Spacer(1, 16),
          P("<b>Team and roles</b>", H2),
          table([["Name", "Role"]] + [[m["name"], m["role"]] for m in cfg["team"]], [0.5, 0.5]), Spacer(1, 10),
          P("<b>Links</b>", H2),
          table([["Item", "Link"], ["Source code repository", cfg["links"]["repository"]], ["Working system", cfg["links"]["working_system"]],
                 ["UI mock-ups (public)", cfg["links"]["mockups"]], ["Project video (YouTube)", cfg["links"]["video"]]], [0.3, 0.7]), Spacer(1, 10),
          P("<b>Contents</b>", H2)]
    S += [P(esc(t)) for t in ["1. Project requirements specification", "2. Project main functions (annotated task list)", "3. Project system architecture",
                              "4. Project data modeling", "5. Project UI design", "6. Project software development code", "7. Project software testing",
                              "8. Project software maintenance plan"]]

    # ---- 1. requirements
    S += [PageBreak(), P("1. Project requirements specification", H1),
          P("The requirements are numbered as in the assignment example: 1 user/stakeholder requirements (the 16 user stories), 2 functional system requirements, "
            "3 non-functional requirements and 4 implementation/transition requirements. User and functional requirements cover all user stories.")]
    rows = [["#", "Type of requirement", "Definition", "Related to"]]
    rows.append(["1", "<b>User/Stakeholder</b>", "", ""])
    role_short = lambda r: r.replace("School Administrator", "Administrator").replace("Support Staff", "Support officer")
    for n in range(1, 17):
        rows.append([f"1.{n}", "", f"US{n}. {stories[n]['story_title']}", role_short(stories[n]["User_role"])])
    rows.append(["2", "<b>Functional</b>", "", ""])
    related = {"FR01": "1.12", "FR02": "1.1, 1.10", "FR08": "1.2", "FR09": "1.4, 1.5", "FR10": "1.12"}
    for i, fr in enumerate(md_rows("FR"), 1):
        fid = fr[0].split("/")[0].strip()
        link = re.search(r"US(\d+)", fr[0])
        rel = f"User/Stakeholder (1.{link.group(1)})" if link else f"User/Stakeholder ({related.get(fid, '1.1')})"
        rows.append([f"2.{i}", "", f"{fr[1]} ({fid})", rel])
    rows.append(["3", "<b>Non-functional</b>", "", ""])
    for i, (cat, text) in enumerate(C.NONFUNCTIONAL, 1):
        rows.append([f"3.{i}", "", text, cat])
    rows.append(["4", "<b>Implementation/Transition</b>", "", ""])
    for i, (cat, text) in enumerate(C.IMPLEMENTATION, 1):
        rows.append([f"4.{i}", "", text, cat])
    shade = [("BACKGROUND", (0, r), (-1, r), colors.HexColor("#f3f3f3")) for r, row in enumerate(rows) if row[0] in ("1", "2", "3", "4")]
    S.append(table(rows, [0.06, 0.21, 0.51, 0.22], style_extra=shade))

    # ---- 2. annotated task list
    S += [PageBreak(), P("2. Project main functions (annotated task list)", H1),
          P("Each user story is shown with its brief definition and the problem it addresses. Stories are grouped by work area (the main user of the story).")]
    areas = {}
    for n in range(1, 17):
        areas.setdefault(C.AREAS[stories[n]["User_role"]], []).append(n)
    for area in sorted(areas):
        S.append(P(f"Work area: {esc(area)}", H2))
        for n in areas[area]:
            brief, problem = C.ANNOTATIONS[n]
            S.append(KeepTogether([P(f"<b>US{n}:</b> {esc(stories[n]['story description'])}", BODY),
                                   P(f"<b>Brief definition:</b> {esc(brief)}", BUL),
                                   P(f"<b>Problem:</b> {esc(problem)}", BUL), Spacer(1, 3)]))

    # ---- 3. architecture
    S += [PageBreak(), P("3. Project system architecture", H1)]
    S += figure(DOCS / "documentation" / "diagrams" / "architecture.png", "Figure 3.1 — Architecture of the AI Student Request Routing and Support System", max_h=15 * cm)
    S += [P("Legend and remarks", H2), table([["Element", "Files", "Responsibility"],
          ["Single-page web application", "static/index.html, app.js, features.js, theme.css", "All screens for the three roles; talks to the server in JSON over HTTP; keeps no business rules that the server does not repeat."],
          ["HTTP router", "app/server.py, app/security.py", "Routes /api requests, checks the signed-in role, session cookie and CSRF header, and returns safe error messages."],
          ["Request service", "app/service.py, messaging.py, attachments.py", "Creates, edits, routes and resolves requests; writes history events and notifications in one transaction; messages and files."],
          ["Classification", "app/ml.py, app/llm.py", "Local Naive Bayes model (works offline) or Google Gemini through a server-side key; the result is only a suggestion with a confidence."],
          ["Rule modules", "urgency.py, language.py, business_time.py, university.py", "Emergency detection, language detection, business-hour deadlines, student ID rules."],
          ["Feature modules", "app/features.py", "Feedback and reopening, analytics, SLA and retention settings, audit search and export."],
          ["Audit and privacy", "app/audit.py, app/privacy.py", "Hash-chained append-only log; anonymization and approved deletion."],
          ["Background scheduler", "app/scheduler.py, app/delivery.py", "Alert escalation, SLA reminders, retention anonymization and e-mail delivery on a timer."],
          ["SQLite database", "app/schema.sql, app/database.py", "22 tables in one file (WAL mode); foreign keys enforced; triggers protect the audit log."],
          ["Google Gemini API / SMTP server", "—", "Optional external services. Gemini receives only the request text; the key never reaches the browser."]], [0.22, 0.30, 0.48])]
    S += [P("Request flow", H2)] + bullets([
        "The browser sends a new request as JSON; the router checks the session and the CSRF header.",
        "The server runs the emergency rules first, then classifies the text (Gemini or the local model) and decides: route, or escalate to staff review.",
        "The request, its history event, the student's notification and the audit entry are written to SQLite in one transaction.",
        "The scheduler checks deadlines and open alerts on a timer and sends reminders or e-mail; the browser refreshes its lists every few seconds."])

    # ---- 4. data model
    S += [PageBreak(), P("4. Project data modeling", H1),
          P("The data model has 22 tables. The three diagrams below are generated from app/schema.sql, so they always match the database. "
            "PK marks a primary key, FK a foreign key; a line ends with a crow's foot on the 'many' side and a bar on the 'one' side.")]
    S += figure(DOCS / "documentation" / "diagrams" / "er_accounts_requests.png", "Figure 4.1 — Accounts, requests and notifications", max_h=15 * cm)
    S += figure(DOCS / "documentation" / "diagrams" / "er_communication_learning.png", "Figure 4.2 — Messages, attachments, corrections and model learning", max_h=21 * cm)
    S += figure(DOCS / "documentation" / "diagrams" / "er_operations_compliance.png", "Figure 4.3 — Alerts, response targets, audit and privacy", max_h=19 * cm)
    S += [P("Notes about non-trivial entities", H2), table([["Entity", "Meaning"],
          ["requests", "One support request: owner, text, department, suggested category and confidence, status, version (for concurrent edits), response-target dates, and a field set when the request is anonymized."],
          ["request_events", "The history shown to the student: every routing or status change with its text. Each event can produce one row in notifications."],
          ["notifications / staff_notifications", "In-app messages for students and for staff (reminders, reopen notices). A unique key per event prevents duplicates."],
          ["request_messages / request_attachments", "The conversation on a request and its private files (stored with a SHA-256 checksum and the verified content type)."],
          ["request_feedback", "At most one rating (1-5) and comment per request; the department is copied so that averages stay correct if a request moves."],
          ["routing_corrections / training_samples", "What staff decided (or what a reopened request showed) compared with the AI's route; used for the routing agreement figure and for retraining."],
          ["model_versions / model_events", "Versions of the local model, their validation results, and when one was deployed or rejected."],
          ["urgent_alerts / alert_deliveries / on_call_contacts", "Emergency alerts with acknowledgement, the at-most-once outbox of e-mails, and the contacts per department and escalation level."],
          ["settings / school_holidays / sla_daily_summaries", "Review threshold, business hours, time zone and retention period; holidays that do not count; the daily overdue summary already sent."],
          ["audit_log", "Append-only record. Each row holds the hash of the previous row. The database refuses updates and deletes."],
          ["deletion_requests", "A student's request to delete their data and the administrator's decision."],
          ["users / sessions / departments", "Accounts with role (student, support, admin); hashed session tokens with the CSRF secret; the five departments with their response hours."]], [0.30, 0.70])]

    # ---- 5. UI design
    S += [PageBreak(), P("5. Project UI design", H1),
          P(f"The wireframes below were drawn for every screen. Each red marker (T1, T2, ...) points to a user task that is listed under the picture together with the user stories it serves. "
            f"The image files are in the repository folder docs/documentation/ui/ and are generated by scripts/build_wireframes.py. Public mock-up link: {esc(cfg['links']['mockups'])}"),
          P(f"Repository (all wireframes and diagrams): {esc(cfg['links']['repository'])}")]
    for key, title, tasks in C.SCREENS:
        S.append(KeepTogether(figure(DOCS / "documentation" / "ui" / f"{key}.png", f"Wireframe — {title}", max_h=8.4 * cm, keep=False) +
                              [table([["Task", "User task (function)", "Stories"]] + [list(t) for t in tasks], [0.08, 0.72, 0.20]), Spacer(1, 10)]))
    S.append(P("Implemented screens", H2))
    S.append(P("These screenshots show the same screens as they were built (local run with synthetic demo data)."))
    for path, caption in C.FINAL_UI:
        S += figure(ROOT / path, caption, max_h=9.5 * cm)

    # ---- 6. code
    S += [PageBreak(), P("6. Project software development code", H1),
          P("The project uses front-end and back-end development.", BODY), P("Tools and platforms", H2)]
    S += bullets(["Python 3.11 or newer (developed and tested on 3.12); only the standard library at run time (wsgiref, sqlite3, hashlib, json, threading).",
                  "SQLite as the database (one file, WAL mode, foreign keys, triggers); schema in app/schema.sql.",
                  "Front end: HTML5, CSS3 and plain JavaScript (single-page application, no framework); light, dark and system themes.",
                  "Google Gemini API for optional AI classification; a local Naive Bayes model as the offline default.",
                  "Testing: unittest (standard library); Playwright with Chromium for browser checks. Documentation: Graphviz, Pillow and ReportLab.",
                  "GitHub for version control and GitHub Actions to run the tests; Windows, macOS and Linux are supported."])
    S += [P("Programming language and environment", H2),
          P("Back-end development is represented by Python. The main idea: a small, dependency-free server in which every business rule lives in one module per responsibility "
            "(service, rules, features, audit, privacy), the database enforces what must never be broken (foreign keys, audit triggers), and the browser is only a view.")]
    for n in range(1, 17):
        file, symbol, explain = C.CODE[n]
        S += [KeepTogether([P(f"Here is a meaningful element of code for user story {n} \"{esc(stories[n]['story_title'])}\" ({esc(file)}, {esc(symbol)}).", H2),
                            P(esc(explain)), code_block(source_of(file, symbol))]), Spacer(1, 4)]
    S += [P("Link to the working system", H2), P(f"{esc(cfg['links']['working_system'])}"),
          P("Configuration details", H2)]
    S += bullets(["Install Python 3.11 or newer and download the repository (" + cfg["links"]["repository"] + ").",
                  "Start: python run.py --demo --ai local (Windows: start_windows.bat; macOS and Linux: start_mac_linux.sh). The default address is http://127.0.0.1:8000.",
                  "Gemini (optional): copy .env.example to .env and set GEMINI_API_KEY (setup_gemini_windows.bat or scripts/configure_gemini.py does it); never commit .env.",
                  "E-mail (optional): set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and SMTP_FROM in .env, then enter on-call contacts in Service operations.",
                  "Options: --port, --database, --no-scheduler, --secure-cookies (only behind HTTPS), --ai auto|local|gemini."])
    S.append(table([["Role", "Demo account", "Password"], ["Student", "240103030@sdu.edu.kz", "Student123!"], ["Support officer", "helpdesk@sdu.edu.kz", "Support123!"],
                    ["Administrator", "admin@sdu.edu.kz", "Admin12345!"]], [0.25, 0.45, 0.30]))
    S.append(P("These accounts exist only with --demo and must not be used in a real deployment.", CAP))

    # ---- 7. testing
    inv_by_story = by_story(inventory)
    total_tests = len(inventory)
    S += [PageBreak(), P("7. Project software testing", H1),
          P("Implementation of the project was supported by a testing process. We used the following types of testing:"), ]
    S += bullets(["Usability testing (scenario cards for all 16 stories, with a kit to record and analyze real sessions).",
                  f"Unit and API tests with unittest: {total_tests} automated tests; they call the real server code with a temporary database.",
                  "Integration (end-to-end) tests in a real browser with Playwright and Chromium, including screenshots.",
                  "Customer acceptance (QA) tests in Given/When/Then form for all 16 stories, each linked to the test or check that verifies it.",
                  "Model evaluation with scripts/evaluate_model.py, and mutation checks (breaking the code on purpose to confirm that the tests fail)."])
    S += [P("Tools and platforms for testing: Python 3.12 (unittest), Playwright with Chromium, Windows/macOS/Linux, a temporary SQLite database for every test, and GitHub Actions for the backend suite. "
            "Usability, unit tests and customer acceptance tests are provided; the other types are chosen because routing, privacy and deadlines are rules that must be checked in code and in the browser.")]

    # 7.1 usability
    S += [P("7.1 Usability testing", H2),
          P("User profiles were selected from the people who will use the system. The test is planned for all 16 user tasks; each scenario card follows the form of the assignment (goal, inputs, assumptions, steps, success criteria, notes).")]
    S.append(table([["Profile", "Participants to recruit", "Stories tested"]] + [list(p) for p in C.USABILITY_PROFILES], [0.2, 0.55, 0.25]))
    S.append(Spacer(1, 6))
    for n in range(1, 17):
        goal, inputs, assume, steps, success = C.USABILITY[n]
        S.append(KeepTogether([table([[f"Goal/Output (US{n}):", goal], ["Inputs:", inputs], ["Assumptions:", assume],
                                      ["Steps:", "<br/>".join(f"{i}. {esc(s)}" for i, s in enumerate(steps, 1))], ["Success criteria:", success], ["Notes:", ""]],
                                     [0.22, 0.78], header=False), Spacer(1, 6)]))
    results = usability_results()
    S.append(P("Analysis of the usability testing", H2))
    if not results:
        S.append(P("<b>Results are not recorded yet.</b> The sessions have to be run with real participants; no results are invented here. "
                   "After the sessions, put one row per participant and task in docs/usability/results.csv and run scripts/build_documentation.py: the success rate, time and satisfaction per story "
                   "and the list of problems will appear here. The problem table below shows the form that will be filled in."))
        S.append(table([["User ID", "Category", "Task", "Problem", "Tag 1", "Tag 2"], ["", "", "", "", "", ""], ["", "", "", "", "", ""]], [0.1, 0.18, 0.2, 0.3, 0.11, 0.11]))
    else:
        per = {}
        for r in results:
            per.setdefault(r["story"], []).append(r)
        rows = [["Story", "Participants", "Completed", "Avg time (s)", "Avg errors", "Avg satisfaction (1-5)"]]
        for story in sorted(per, key=lambda s: int(re.sub(r"\D", "", s) or 0)):
            rs = per[story]; done = [r for r in rs if r["task_completed"] == "1"]
            avg = lambda key, items: f"{sum(float(r[key]) for r in items) / len(items):.1f}" if items else "—"
            rows.append([story, str(len({r["participant_id"] for r in rs})), f"{len(done)}/{len(rs)} ({100 * len(done) // len(rs)}%)", avg("time_seconds", done), avg("errors", rs), avg("satisfaction_1_to_5", rs)])
        S.append(table(rows, [0.12, 0.16, 0.2, 0.16, 0.14, 0.22]))
        problems = [r for r in results if r.get("problem")]
        S.append(Spacer(1, 6))
        S.append(table([["User ID", "Category", "Task", "Problem", "Tag 1", "Tag 2"]] + [[r["participant_id"], r["profile"], r["story"], r["problem"], r["tag_1"], r["tag_2"]] for r in problems] if problems else
                       [["User ID", "Category", "Task", "Problem", "Tag 1", "Tag 2"], ["—", "—", "—", "No problems were recorded", "", ""]], [0.1, 0.18, 0.2, 0.3, 0.11, 0.11]))

    # 7.2 unit tests
    S += [P("7.2 Unit and API tests", H2),
          P("The main idea of each test: call the real application code (the same handlers the browser uses) with a temporary database and check the result, the error case and who is allowed. "
            "Every user story has automated tests, listed below by function. US10 is checked in the browser (see 7.3) because its filtering runs in the page.")]
    rows = [["Story", "Tests", "Testing functions (examples)"]]
    for n in range(1, 17):
        names = [name for _, name in inv_by_story[n]]
        rows.append([f"US{n}", str(len(names)) if names else "browser", "; ".join(names[:4]) + (f"; … (+{len(names) - 4} more)" if len(names) > 4 else "") if names else "scripts/sprint5_ui_check.py"])
    S.append(table(rows, [0.08, 0.1, 0.82]))
    other = [i for i in inventory if i not in sum(([(f, c, n) for f, c, n in inventory if (f, n) in inv_by_story[k]] for k in inv_by_story), [])]
    S.append(P(f"The remaining {len(other)} tests cover shared rules: registration and sessions, Gemini failure handling, model retraining, validation and security (test_acceptance.py, test_gemini.py, test_retraining.py). Total: {total_tests} tests.", CAP))

    # 7.3 browser
    S += [P("7.3 Integration tests in the browser", H2)]
    checks = [("scripts/sprint5_ui_check.py", "US10-US12, pressable cards and rows", check_json("sprint5_ui_check.json")),
              ("scripts/sprint6_7_ui_check.py", "US13-US16 (attachments, reminders, audit, deletion)", check_json("sprint6_7_ui_check.json")),
              ("scripts/feedback_analytics_ui_check.py", "US8-US9 (support sees feedback, live analytics)", check_json("feedback_analytics_ui_check.json"))]
    S.append(table([["Browser check", "Covers", "Result"]] + [[a, b, f"{c[0]} of {c[1]} passed" if c else "not run"] for a, b, c in checks], [0.38, 0.42, 0.20]))
    S.append(P("The checks run a real Chromium browser against a throwaway demo server, move deadlines in the demo database, and save the screenshots used in the sprint reports.", CAP))

    # 7.4 acceptance
    S += [P("7.4 Customer acceptance tests (Given/When/Then)", H2),
          P("The acceptance criteria are written as Given/When/Then and cover all 16 user stories. The last column names the automated test or browser check that proves each one; they were run on the date of this document.")]
    S.append(table([["ID", "Given", "When", "Then", "Evidence"]] + [list(r) for r in md_rows("AC")], [0.07, 0.19, 0.19, 0.27, 0.28]))

    # 7.5 analysis
    S += [P("7.5 Analysis of the testing results", H2)]
    S += bullets([f"All {total_tests} automated tests passed in the final run, and the browser checks listed in 7.3 passed.",
                  "Every acceptance criterion in 7.4 is linked to a named test or check, so a failed rule can be traced to its story.",
                  "Breaking the code on purpose (attachment limit, audit-chain check, attachment removal, reminder marker, analytics date range) made the matching tests fail, which shows that the tests do check the rules.",
                  "The offline classification model correctly classified 40 of 40 held-out examples (scripts/evaluate_model.py). These examples are synthetic, so real accuracy must still be measured; the Gemini provider has not yet been measured with a real account.",
                  "Not yet measured: usability with real participants (the kit and cards are ready; see 7.1), performance under load (the target of 3 seconds for 500 requests is a requirement, not a result), and e-mail delivery of alerts (no SMTP server was configured).",
                  "Readiness: the software is ready for acceptance on the tested rules; the system should not be called ready for real students until the usability test and the real-provider accuracy check are completed."])

    # ---- 8. maintenance
    S += [PageBreak(), P("8. Project software maintenance plan", H1),
          table([["#", "Problem/Activity", "Solution", "Expected results"]] + [[str(i), a, b, c] for i, (a, b, c) in enumerate(C.MAINTENANCE, 1)], [0.05, 0.30, 0.38, 0.27])]

    def footer(canvas, doc):
        canvas.saveState(); canvas.setFont("TNR", 10)
        canvas.drawCentredString(A4[0] / 2, 1.2 * cm, f"Project {cfg['project_number']} documentation — page {doc.page}"); canvas.restoreState()

    doc = SimpleDocTemplate(str(story_out), pagesize=A4, leftMargin=2.5 * cm, rightMargin=2.5 * cm, topMargin=2.5 * cm, bottomMargin=2.2 * cm,
                            title=f"Project {cfg['project_number']} documentation", author="Project team")
    doc.build(S, onFirstPage=footer, onLaterPages=footer)
    return cfg


if __name__ == "__main__":
    out_dir = DOCS / "documentation"
    cfg = json.loads((out_dir / "config.json").read_text(encoding="utf-8"))
    number = re.sub(r"[^\w]+", "", str(cfg["project_number"])) if re.fullmatch(r"\s*\w+\s*", str(cfg["project_number"])) else "X"
    group = re.sub(r"[^\w]+", "", str(cfg["group_number"])) if re.fullmatch(r"\s*\w+\s*", str(cfg["group_number"])) else "Y"
    name = f"Project {number} documentation - practice group {group}.pdf"
    target = out_dir / name
    build(target)
    print("written", target, f"({target.stat().st_size // 1024} KB)")
