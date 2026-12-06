#!/usr/bin/env python3
"""Render the architecture diagram and the E/R diagrams used by the project documentation.

Needs Graphviz (`dot`). The E/R diagrams are generated from app/schema.sql, so they always match the database.
    python scripts/build_diagrams.py
"""
import sqlite3
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "documentation" / "diagrams"
FONT = "Liberation Serif"

ARCHITECTURE = f'''digraph G {{
  graph [rankdir=TB, fontname="{FONT}", fontsize=13, nodesep=0.45, ranksep=0.55, dpi=200, pad=0.2, compound=true];
  node  [fontname="{FONT}", fontsize=11, shape=box, style="rounded,filled", fillcolor="#e3f1e6", color="#2f6b4f", margin="0.14,0.08"];
  edge  [fontname="{FONT}", fontsize=10, color="#333333"];

  users [shape=plaintext, style="", label=<<b>Users</b><br/>Student · Support officer · Administrator>];

  subgraph cluster_client {{
    label="Browser (client)"; style="dashed"; color="#777777"; fontsize=12;
    spa [label=<<b>Single-page web application</b><br/>HTML5 · CSS3 · JavaScript<br/>index.html, app.js, features.js, theme.css>];
  }}

  subgraph cluster_server {{
    label="Application server — Python 3 (standard library only)"; style="dashed"; color="#777777"; fontsize=12;
    router [label=<<b>HTTP router</b><br/>sessions, CSRF, role checks<br/>server.py, security.py>];
    service [label=<<b>Request service</b><br/>create, edit, route, status<br/>service.py, messaging.py, attachments.py>];
    ai [label=<<b>Classification</b><br/>local Naive Bayes model (ml.py)<br/>Gemini client (llm.py)>];
    rules [label=<<b>Rule modules</b><br/>urgency.py, language.py,<br/>business_time.py, university.py>];
    features [label=<<b>Feature modules</b><br/>feedback, analytics, SLA settings,<br/>retention, audit search (features.py)>];
    audit [label=<<b>Audit and privacy</b><br/>hash-chained log (audit.py)<br/>anonymization (privacy.py)>];
    scheduler [label=<<b>Background scheduler</b><br/>alerts, SLA reminders, retention<br/>scheduler.py, delivery.py>];
  }}

  db [shape=cylinder, style="filled", fillcolor="#fff4d6", color="#9a7b1f", label=<<b>SQLite database</b><br/>22 tables, WAL mode<br/>schema.sql>];
  gemini [shape=box, fillcolor="#e8e4f4", color="#6a5a9a", label=<<b>Google Gemini API</b><br/>(optional)>];
  smtp [shape=box, fillcolor="#e8e4f4", color="#6a5a9a", label=<<b>SMTP e-mail server</b><br/>(optional)>];

  users -> spa [label="use"];
  spa -> router [label="HTTP · JSON\\n(cookie + CSRF header)"];
  router -> service; router -> features;
  service -> ai; service -> rules; service -> audit; features -> audit;
  service -> db [label="SQL"]; features -> db [label="SQL"]; audit -> db [label="SQL"];
  ai -> gemini [label="HTTPS · JSON\\n(key stays on server)"];
  scheduler -> db [label="SQL"];
  scheduler -> smtp [label="SMTP · STARTTLS"];
  scheduler -> audit;

  subgraph cluster_legend {{
    label="LEGEND"; style="solid"; color="#999999"; fontsize=11; rank=sink;
    l1 [shape=box, style="rounded,filled", fillcolor="#e3f1e6", color="#2f6b4f", label="Internal component"];
    l2 [shape=cylinder, style="filled", fillcolor="#fff4d6", color="#9a7b1f", label="Database"];
    l3 [shape=box, style="rounded,filled", fillcolor="#e8e4f4", color="#6a5a9a", label="External service"];
    l1 -> l2 [label="PROTOCOL · FORMAT\\n(synchronous call)", style=solid];
    l2 -> l3 [style=invis];
  }}
}}
'''

GROUPS = {
    "er_accounts_requests": ("Figure 4.1 — Accounts, requests and notifications",
                              ["users", "sessions", "settings", "departments", "requests", "request_events", "notifications", "request_feedback"]),
    "er_communication_learning": ("Figure 4.2 — Messages, attachments, corrections and model learning",
                                   ["requests", "request_messages", "request_attachments", "routing_corrections", "training_samples",
                                    "model_versions", "model_events", "staff_notifications"]),
    "er_operations_compliance": ("Figure 4.3 — Alerts, response targets, audit and privacy",
                                  ["urgent_alerts", "alert_deliveries", "on_call_contacts", "sla_daily_summaries", "school_holidays",
                                   "audit_log", "deletion_requests", "departments", "users"]),
}


def schema():
    db = sqlite3.connect(":memory:")
    db.executescript((ROOT / "app" / "schema.sql").read_text(encoding="utf-8"))
    tables = {}
    for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
        columns = db.execute(f"PRAGMA table_info({name})").fetchall()
        fks = db.execute(f"PRAGMA foreign_key_list({name})").fetchall()
        tables[name] = {"columns": columns, "fks": {f[3]: (f[2], f[4]) for f in fks}}
    return tables


def entity(name, info, full):
    rows, shown = [], 0
    fk_columns = info["fks"]
    ordered = sorted(info["columns"], key=lambda c: (not c[5], c[1] not in fk_columns, c[0]))
    limit = 11 if full else 0
    for cid, column, ctype, notnull, default, pk in ordered:
        if shown >= limit:
            break
        tag = "PK" if pk else ("FK" if column in fk_columns else "")
        rows.append(f'<tr><td align="left"><font point-size="9">{('<b>' + tag + '</b>') if tag else '&nbsp;'}</font></td><td align="left">{column}</td>'
                    f'<td align="left"><font color="#666666" point-size="9">{ctype.lower() or "text"}</font></td></tr>')
        shown += 1
    hidden = len(info["columns"]) - shown
    if hidden > 0 and full:
        rows.append(f'<tr><td></td><td align="left" colspan="2"><font color="#777777" point-size="9"><i>+ {hidden} more columns</i></font></td></tr>')
    header = f'<tr><td colspan="3" bgcolor="#2f6b4f"><font color="white"><b>{name}</b></font></td></tr>'
    return (f'{name} [shape=none, margin=0, label=<<table border="1" cellborder="0" cellspacing="0" cellpadding="3" '
            f'color="#2f6b4f">{header}{"".join(rows)}</table>>];')


def er_dot(title, members, tables):
    lines = [f'digraph ER {{ graph [rankdir=LR, fontname="{FONT}", fontsize=14, label="{title}", labelloc=t, nodesep=0.35, ranksep=0.9, dpi=200, pad=0.2];',
             f'node [fontname="{FONT}", fontsize=11]; edge [fontname="{FONT}", fontsize=9, color="#555555", dir=both, arrowtail=crow, arrowhead=tee];']
    primary = [m for m in members if m in tables]
    stubs = set()
    edges = []
    for name in primary:
        for column, (parent, _target) in tables[name]["fks"].items():
            if parent not in primary:
                stubs.add(parent)
            edges.append(f'{name} -> {parent} [taillabel="*", headlabel="1", labeldistance=1.4];')
    for name in primary:
        lines.append(entity(name, tables[name], True))
    for stub in sorted(stubs):
        lines.append(f'{stub} [shape=box, style="dashed,rounded", color="#888888", fontcolor="#555555", label="{stub}\\n(see another figure)"];')
    lines += sorted(set(edges))
    lines.append("}")
    return "\n".join(lines)


def render(dot_source, target):
    subprocess.run(["dot", "-Tpng", "-o", str(target)], input=dot_source.encode("utf-8"), check=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    render(ARCHITECTURE, OUT / "architecture.png")
    tables = schema()
    for key, (title, members) in GROUPS.items():
        render(er_dot(title, members, tables), OUT / f"{key}.png")
    print("rendered", sorted(p.name for p in OUT.glob("*.png")))


if __name__ == "__main__":
    main()
