"""Synthetic SLA fixtures for the opt-in classroom demo, never production."""
from datetime import datetime, timedelta, timezone
from app.audit import append_audit
from app.business_time import add_business_hours, deadline_state
from app.database import connection
from app.service import create_request, get_request, route_request

CASES = (
    ("Exam SLA Overdue", "[Synthetic exam SLA fixture] My laptop cannot connect to the campus Wi-Fi network or access the university portal.", True),
    ("Exam SLA On Time", "[Synthetic exam SLA fixture] I cannot connect my laptop to the university Wi-Fi network or log in to the campus portal.", False),
)


def seed_exam_sla(path, classifier):
    """Create two Received IT requests; preserve unrelated requests and real audit entries."""
    now = datetime.now(timezone.utc)
    with connection(path) as db:
        db.execute("BEGIN IMMEDIATE")
        student = db.execute("SELECT * FROM users WHERE email=? AND role='student' AND disabled_at IS NULL", ("240103030@sdu.edu.kz",)).fetchone()
        staff = db.execute("SELECT * FROM users WHERE email=? AND role='support' AND disabled_at IS NULL", ("helpdesk@sdu.edu.kz",)).fetchone()
        if not student or not staff:
            return
        hours = db.execute("SELECT response_hours FROM departments WHERE code='it'").fetchone()[0]
        for title, message, overdue in CASES:
            row = db.execute("""SELECT * FROM requests WHERE student_id=? AND title=? AND message=?
                         AND status='Received' AND anonymized_at IS NULL AND priority='normal'
                         AND department_id=(SELECT id FROM departments WHERE code='it')
                         ORDER BY id DESC LIMIT 1""", (student['id'], title, message)).fetchone()
            existing = row is not None
            if existing and row['sla_due_at']:
                state, remaining = deadline_state(row['sla_due_at'], now)
                if (overdue and state == 'overdue') or (not overdue and remaining > 3600):
                    continue
            if not existing:
                created = create_request(db, student, {'title': title, 'message': message}, classifier)
                row = get_request(db, created['id'], staff)
                if row['status'] == 'Escalated' or row['department_code'] != 'it':
                    route_request(db, staff, row, {'department_code': 'it', 'version': row['version']})
                    row = get_request(db, created['id'], staff)
            start = now
            if overdue:
                # Backdate only the synthetic fixture, using the actual configured business calendar.
                start = now - timedelta(days=7)
                while datetime.fromisoformat(add_business_hours(db, start, hours)) >= now - timedelta(hours=1):
                    start -= timedelta(days=7)
            started = start.isoformat(timespec='microseconds')
            due = add_business_hours(db, start, hours)
            old_due = row['sla_due_at']
            db.execute("""UPDATE requests SET created_at=?,updated_at=?,sla_started_at=?,sla_due_at=?,
                        sla_notified_at=NULL,version=version+1 WHERE id=?""",
                       (started, now.isoformat(timespec='microseconds'), started, due, row['id']))
            if not existing:
                db.execute("UPDATE request_events SET created_at=? WHERE request_id=?", (started, row['id']))
                db.execute("UPDATE notifications SET created_at=? WHERE request_id=?", (started, row['id']))
            elif not overdue:
                # Hide stale reminder for this synthetic on-time fixture only.
                db.execute("DELETE FROM staff_notifications WHERE request_id=? AND kind='sla_overdue'", (row['id'],))
            append_audit(db, None, 'demo_sla_fixture_prepared', row['id'],
                         old_value={'sla_due_at': old_due}, new_value={'sla_due_at': due},
                         metadata={'synthetic_exam_fixture': True, 'expected_state': 'overdue' if overdue else 'on_time'})
