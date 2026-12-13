"""Synthetic exam fixtures. Called only in an explicitly selected demo database.
Existing examiner work is preserved. No external AI calls are made while seeding.
"""
import base64
from pathlib import Path
from datetime import datetime, timedelta, timezone

from app.attachments import add_attachments
from app.audit import append_audit
from app.database import connection
from app.features import submit_feedback
from app.messaging import post_message
from app.security import verify_password
from app.service import create_request, get_request, route_request, update_status

STUDENT = '240103030@sdu.edu.kz'
DISPOSABLE = '250103031@sdu.edu.kz'
PREFIX = '[Synthetic exam fixture] '
SAMPLE = Path(__file__).resolve().parents[1] / 'static' / 'exam_wifi_example.png'
# title, message, department (None = review), status, optional rating
CASES = (
    ('Exam Follow-up 05', 'I have a question about the campus clinic appointment schedule.', 'health', 'Received', None),
    ('Exam Demo Manual Review A', 'I have a confusing situation and would like somebody to look into it.', None, 'Escalated', None),
    ('Exam Demo Manual Review B', 'I have an unclear situation and would like somebody to look into it.', None, 'Escalated', None),
    ('Exam Demo Conversation', 'I paid my tuition, but the payment is not showing in the system.', 'finance', 'In Progress', None),
    ('Exam Demo Attachment', 'My laptop cannot connect to campus Wi-Fi.', 'it', 'In Progress', None),
    ('Exam Demo Finance Backup', 'I paid my tuition, but the payment is not showing in the system.', 'finance', 'Received', None),
    ('Exam Demo Feedback A', 'I need a copy of my tuition payment receipt.', 'finance', 'Resolved', None),
    ('Exam Demo Feedback B', 'I need help with my course schedule and class registration.', 'academic', 'Resolved', None),
    ('Exam Demo Feedback C', 'I cannot log in to the student portal or reset my password.', 'it', 'Resolved', None),
    ('Exam Demo Rated Finance', 'My tuition payment is not showing in the system.', 'finance', 'Resolved', 4),
    ('Exam Demo Rated Academic', 'I need help with my course schedule and class registration.', 'academic', 'Resolved', 5),
    ('Exam Demo Rated Health', 'I would like to book a routine appointment at the campus clinic.', 'health', 'Resolved', 3),
    ('Exam Demo Security', 'I lost my student ID card on campus and want to report the lost card.', 'security', 'Resolved', 4),
)


def seed_exam_data(path, classifier):
    with connection(path) as db:
        db.execute('BEGIN IMMEDIATE')
        student = db.execute("SELECT * FROM users WHERE email=? AND role='student' AND disabled_at IS NULL", (STUDENT,)).fetchone()
        staff = db.execute("SELECT * FROM users WHERE email='helpdesk@sdu.edu.kz' AND role='support' AND disabled_at IS NULL").fetchone()
        disposable = db.execute("SELECT * FROM users WHERE email=? AND role='student' AND disabled_at IS NULL", (DISPOSABLE,)).fetchone()
        if not student or not staff or not disposable:
            raise RuntimeError('Exam demo accounts must be seeded before exam fixtures.')
        # Do not add exam data to accounts whose password was changed or is not the demo password.
        for user, password in ((student, 'Student123!'), (staff, 'Support123!'), (disposable, 'Student123!')):
            if not verify_password(password, user['password_hash']):
                raise RuntimeError('Exam demo account does not have its expected demo password; use a fresh demo database.')
        cases = [(student, *case) for case in CASES]
        cases.append((disposable, 'Exam Demo Privacy', 'I need a copy of my tuition payment receipt.', 'finance', 'Received', None))
        for owner, title, message, department, status, rating in cases:
            # Use exact synthetic text and owner, never change a matching real request.
            if db.execute('SELECT 1 FROM requests WHERE student_id=? AND title=? AND message=? AND anonymized_at IS NULL',
                          (owner['id'], title, PREFIX + message)).fetchone():
                continue
            # Classify the actual sample, not the synthetic marker. Explicitly route the
            # pre-seeded review examples to manual review if the model has changed.
            classification = classifier.classify(message)
            if department is None:
                classification = {**classification, 'review_required': True}
            created = create_request(db, owner, {'title': title, 'message': PREFIX + message}, classifier, classification=classification)
            rid = created['id']
            row = get_request(db, rid, staff)
            if row['priority'] != 'normal':
                raise RuntimeError('Non-emergency exam fixture unexpectedly detected as urgent: ' + title)
            if department and (row['status'] == 'Escalated' or row['department_code'] != department):
                route_request(db, staff, row, {'department_code': department, 'version': row['version'], 'reason': 'Synthetic exam fixture preparation'})
                row = get_request(db, rid, staff)
            if status in ('In Progress', 'Resolved'):
                update_status(db, staff, row, {'status': 'In Progress', 'version': row['version']})
                row = get_request(db, rid, staff)
            if status == 'Resolved':
                update_status(db, staff, row, {'status': 'Resolved', 'version': row['version'], 'resolution': 'Synthetic exam resolution: the reported issue has been reviewed and addressed.'})
                row = get_request(db, rid, staff)
            if rating is not None:
                submit_feedback(db, owner, row, {'rating': rating, 'comment': 'Synthetic exam feedback for demonstration only.'})
            if title in ('Exam Demo Conversation', 'Exam Demo Attachment'):
                post_message(db, owner, row, {'body': 'Could you please check the details of my request?'})
                post_message(db, staff, row, {'body': 'We are reviewing your request and will provide an update.'})
                if title == 'Exam Demo Attachment':
                    add_attachments(db, owner, row, {'files': [{'name': SAMPLE.name, 'type': 'image/png', 'data': base64.b64encode(SAMPLE.read_bytes()).decode('ascii')}]})
            # Historical synthetic rated requests populate analytics with realistic elapsed times.
            # Do not change signed audit records or timestamps of any existing user work.
            if rating is not None:
                base = datetime.now(timezone.utc) - timedelta(days=1, hours=1)
                stamp = lambda delta: (base + timedelta(minutes=delta)).isoformat(timespec='microseconds')
                db.execute('UPDATE requests SET created_at=?, updated_at=?, resolved_at=?, sla_started_at=? WHERE id=?', (stamp(0), stamp(20), stamp(20), stamp(0), rid))
                for i, event in enumerate(db.execute('SELECT id FROM request_events WHERE request_id=? ORDER BY id', (rid,)).fetchall()):
                    db.execute('UPDATE request_events SET created_at=? WHERE id=?', (stamp(i*5), event['id']))
                    db.execute('UPDATE notifications SET created_at=? WHERE event_id=?', (stamp(i*5), event['id']))
                db.execute('UPDATE request_feedback SET created_at=? WHERE request_id=?', (stamp(25), rid))
            append_audit(db, None, 'demo_exam_fixture_prepared', rid, metadata={'synthetic_exam_fixture': True})
