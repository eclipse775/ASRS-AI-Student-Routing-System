"""Sprint 6 (US13 SLA reminders, US14 attachments) and Sprint 7 (US15 audit log, US16 retention and deletion)."""
import base64
import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.business_time import add_business_hours, deadline_state
from app.database import connection, seed_demo
from app.ml import Classifier
from app.scheduler import run_daily_sla_summaries, run_retention, run_sla_reminders
from app.server import Application
from tests.test_acceptance import Client

TRAINING = Path(__file__).parents[1] / "data" / "training.json"
PNG = b"\x89PNG\r\n\x1a\n" + b"png-body" * 4
JPG = b"\xff\xd8\xff\xe0" + b"jpg-body" * 4
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def encode(name, content, type_=None):
    item = {"name": name, "data": base64.b64encode(content).decode()}
    if type_:
        item["type"] = type_
    return item


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "test.sqlite3"
        self.app = Application(self.path, classifier=Classifier(TRAINING))
        seed_demo(self.path)
        self.student, self.other, self.support, self.admin = [Client(self.app) for _ in range(4)]
        for client, email, password in [(self.student, "240103030@sdu.edu.kz", "Student123!"),
                                        (self.other, "250103031@sdu.edu.kz", "Student123!"),
                                        (self.support, "helpdesk@sdu.edu.kz", "Support123!"),
                                        (self.admin, "admin@sdu.edu.kz", "Admin12345!")]:
            self.assertEqual(client.login(email, password)[0], 200)

    def tearDown(self):
        self.temp.cleanup()

    def open_request(self, client=None, **extra):
        status, data = (client or self.student).create(**extra)
        self.assertEqual(status, 201, data)
        return data["request"]

    def sql(self, query, params=()):
        db = connection(self.path)
        try:
            with db:
                rows = db.execute(query, params).fetchall()
            return rows
        finally:
            db.close()

    def queue(self, query=""):
        status, data = self.support.call("GET", "/api/staff/requests" + query)
        return status, data

    def attach(self, request, *files, client=None):
        return (client or self.student).call("POST", f"/api/requests/{request['id']}/attachments", {"files": list(files)})

    def resolve(self, request):
        r = self.support.call("POST", f"/api/requests/{request['id']}/status",
                              {"status": "In Progress", "version": request["version"]})[1]["request"]
        status, result = self.support.call("POST", f"/api/requests/{request['id']}/status",
                                           {"status": "Resolved", "resolution": "Access restored.", "version": r["version"]})
        self.assertEqual(status, 200, result)
        return result["request"]


class SlaTests(Base):
    """US13 - SLA tracking and overdue reminders."""

    def set_utc(self):
        self.sql("UPDATE settings SET value='UTC' WHERE key='business_timezone'")

    def test_US13_business_deadline_skips_weekend_and_holiday(self):
        self.set_utc()
        db = connection(self.path)
        try:
            self.assertTrue(add_business_hours(db, "2026-11-13T16:00:00+00:00", 2).startswith("2026-11-16T10:00:00"))
            with db:
                db.execute("INSERT INTO school_holidays (day,label) VALUES ('2026-11-16','Test holiday')")
            self.assertTrue(add_business_hours(db, "2026-11-13T16:00:00+00:00", 2).startswith("2026-11-17T10:00:00"))
        finally:
            db.close()

    def test_US13_deadline_state_boundaries(self):
        now = datetime.now(timezone.utc)
        self.assertEqual(deadline_state(None)[0], "untracked")
        self.assertEqual(deadline_state((now - timedelta(minutes=1)).isoformat())[0], "overdue")
        self.assertEqual(deadline_state((now + timedelta(minutes=30)).isoformat())[0], "due_soon")
        self.assertEqual(deadline_state((now + timedelta(hours=3)).isoformat())[0], "on_track")

    def test_US13_routed_request_gets_department_deadline(self):
        request = self.open_request()
        row = next(r for r in self.queue()[1]["requests"] if r["id"] == request["id"])
        self.assertTrue(row["sla_due_at"] and row["sla_started_at"])
        self.assertLess(row["sla_started_at"], row["sla_due_at"])
        self.assertIn(row["sla_state"], ("on_track", "due_soon", "overdue", "untracked"))

    def test_US13_queue_filters_overdue_and_due_soon(self):
        late, soon = self.open_request(), self.open_request()
        now = datetime.now(timezone.utc)
        self.sql("UPDATE requests SET sla_due_at=? WHERE id=?", ((now - timedelta(minutes=5)).isoformat(), late["id"]))
        self.sql("UPDATE requests SET sla_due_at=? WHERE id=?", ((now + timedelta(minutes=30)).isoformat(), soon["id"]))
        overdue = [r["id"] for r in self.queue("?sla=overdue")[1]["requests"]]
        due_soon = [r["id"] for r in self.queue("?sla=due_soon")[1]["requests"]]
        self.assertIn(late["id"], overdue); self.assertNotIn(soon["id"], overdue)
        self.assertIn(soon["id"], due_soon); self.assertNotIn(late["id"], due_soon)
        self.assertEqual(self.queue("?sla=bogus")[0], 400)

    def test_US13_overdue_requests_sort_first(self):
        first, late = self.open_request(), self.open_request()
        self.sql("UPDATE requests SET sla_due_at=? WHERE id=?",
                 ((datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(), late["id"]))
        ids = [r["id"] for r in self.queue()[1]["requests"]]
        self.assertLess(ids.index(late["id"]), ids.index(first["id"]))

    def test_US13_one_reminder_per_overdue_cycle(self):
        request = self.open_request()
        self.sql("UPDATE requests SET sla_due_at=? WHERE id=?",
                 ((datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(), request["id"]))
        staff = self.sql("SELECT COUNT(*) FROM users WHERE role='support' AND disabled_at IS NULL")[0][0]
        run_sla_reminders(self.path); run_sla_reminders(self.path)
        notices = self.sql("SELECT COUNT(*) FROM staff_notifications WHERE request_id=? AND kind='sla_overdue'", (request["id"],))[0][0]
        audits = self.sql("SELECT COUNT(*) FROM audit_log WHERE action='sla_overdue_notified' AND request_ref=?",
                          (request["reference"],))[0][0]
        self.assertEqual((notices, audits), (staff, 1))
        self.assertIsNotNone(self.sql("SELECT sla_notified_at FROM requests WHERE id=?", (request["id"],))[0][0])

    def test_US13_started_work_stops_reminders(self):
        request = self.open_request()
        self.assertEqual(self.support.call("POST", f"/api/requests/{request['id']}/status",
                                           {"status": "In Progress", "version": request["version"]})[0], 200)
        self.sql("UPDATE requests SET sla_due_at=? WHERE id=?",
                 ((datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(), request["id"]))
        run_sla_reminders(self.path)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM staff_notifications WHERE request_id=?", (request["id"],))[0][0], 0)

    def test_US13_admin_target_change_recalculates_open_deadlines(self):
        request = self.open_request()
        settings = self.admin.call("GET", "/api/admin/sla")[1]
        before = self.sql("SELECT sla_due_at FROM requests WHERE id=?", (request["id"],))[0][0]
        for department in settings["departments"]:
            department["response_hours"] = 72
        body = {"business_open": settings["business_open"], "business_close": settings["business_close"],
                "business_timezone": settings["business_timezone"], "departments": settings["departments"],
                "holidays": [{"day": "2026-12-25", "label": "Test holiday"}]}
        status, result = self.admin.call("PUT", "/api/admin/sla", body)
        self.assertEqual(status, 200, result)
        self.assertGreater(self.sql("SELECT sla_due_at FROM requests WHERE id=?", (request["id"],))[0][0], before)
        self.assertEqual(self.support.call("PUT", "/api/admin/sla", body)[0], 403)
        body["business_open"] = "18:00"
        self.assertEqual(self.admin.call("PUT", "/api/admin/sla", body)[0], 400)

    def test_US13_daily_summary_needs_configured_email(self):
        request = self.open_request()
        self.sql("UPDATE requests SET sla_due_at=? WHERE id=?",
                 ((datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(), request["id"]))
        run_daily_sla_summaries(self.path)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sla_daily_summaries")[0][0], 0)


class AttachmentTests(Base):
    """US14 - private request attachments."""

    def test_US14_student_attaches_and_staff_downloads_original_bytes(self):
        request = self.open_request()
        status, result = self.attach(request, encode("screen.png", PNG, "image/png"), encode("form.pdf", PDF))
        self.assertEqual(status, 201, result)
        self.assertEqual([a["original_name"] for a in result["attachments"]], ["screen.png", "form.pdf"])
        first = result["attachments"][0]["id"]
        status, body = self.support.call("GET", f"/api/attachments/{first}")
        self.assertEqual((status, body), (200, PNG))
        self.assertIn("attachment", self.support.headers.get("Content-Disposition", ""))
        self.assertEqual(self.support.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(self.student.call("GET", f"/api/attachments/{first}")[1], PNG)
        listed = self.support.call("GET", f"/api/requests/{request['id']}/attachments")[1]["attachments"]
        self.assertEqual(len(listed), 2)

    def test_US14_other_student_admin_and_anonymous_are_refused(self):
        request = self.open_request()
        attachment = self.attach(request, encode("screen.png", PNG))[1]["attachments"][0]["id"]
        self.assertEqual(self.other.call("GET", f"/api/attachments/{attachment}")[0], 404)
        self.assertEqual(self.admin.call("GET", f"/api/attachments/{attachment}")[0], 403)
        self.assertEqual(Client(self.app).call("GET", f"/api/attachments/{attachment}")[0], 401)
        self.assertEqual(self.attach(request, encode("x.png", PNG), client=self.other)[0], 404)
        self.assertEqual(self.attach(request, encode("x.png", PNG), client=self.support)[0], 403)

    def test_US14_type_and_signature_checks(self):
        request = self.open_request()
        for item in (encode("run.exe", b"MZ" + b"0" * 20),
                     encode("fake.png", b"this is not a png"),
                     encode("photo.jpg", PNG),
                     encode("doc.pdf", b"%PDF-1.4 no end marker"),
                     encode("screen.png", PNG, "application/pdf")):
            status, result = self.attach(request, item)
            self.assertEqual(status, 400, (item["name"], result))
        self.assertEqual(self.attach(request, {"name": "a.png", "data": "!!!not-base64!!!"})[0], 400)
        self.assertEqual(self.attach(request, encode("ok.jpg", JPG))[0], 201)

    def test_US14_size_and_count_limits(self):
        request = self.open_request()
        too_big = PNG + b"0" * (5 * 1024 * 1024)
        self.assertEqual(self.attach(request, encode("big.png", too_big))[0], 413)
        exactly = PNG + b"0" * (5 * 1024 * 1024 - len(PNG))
        self.assertEqual(self.attach(request, encode("limit.png", exactly))[0], 201)
        self.assertEqual(self.attach(request, encode("a.png", PNG), encode("b.png", PNG), encode("c.png", PNG))[0], 400)
        self.assertEqual(self.attach(request, encode("b.png", PNG), encode("c.png", PNG))[0], 201)
        self.assertEqual(self.attach(request, encode("d.png", PNG))[0], 400)
        self.assertEqual(self.student.call("POST", f"/api/requests/{request['id']}/attachments", {"files": []})[0], 400)

    def test_US14_path_in_file_name_is_stripped(self):
        request = self.open_request()
        result = self.attach(request, encode("..\\..\\secret/evil.png", PNG))[1]["attachments"][0]
        self.assertEqual(result["original_name"], "evil.png")

    def test_US14_resolved_request_refuses_new_files(self):
        request = self.open_request()
        self.resolve(request)
        self.assertEqual(self.attach(request, encode("late.png", PNG))[0], 409)

    def test_US14_upload_is_audited_without_file_content(self):
        request = self.open_request()
        self.attach(request, encode("screen.png", PNG))
        row = self.sql("SELECT new_value,metadata FROM audit_log WHERE action='attachments_added' AND request_ref=?",
                       (request["reference"],))[0]
        self.assertEqual(json.loads(row["new_value"]), {"count": 1})
        self.assertNotIn("png-body", row["metadata"])

    def test_US14_student_list_shows_attachment_count(self):
        request = self.open_request()
        self.attach(request, encode("screen.png", PNG), encode("form.pdf", PDF))
        rows = self.student.call("GET", "/api/requests")[1]["requests"]
        self.assertEqual(next(r for r in rows if r["id"] == request["id"])["attachments_count"], 2)


class AuditTests(Base):
    """US15 - tamper-evident audit log."""

    def entries(self, query=""):
        status, data = self.admin.call("GET", "/api/admin/audit" + query)
        self.assertEqual(status, 200, data)
        return data

    def test_US15_actions_are_chained_and_verified(self):
        request = self.open_request()
        self.resolve(request)
        data = self.entries(f"?request_ref={request['reference']}")
        actions = [e["action"] for e in data["entries"]]
        self.assertIn("request_created", actions); self.assertIn("status_changed", actions)
        self.assertTrue(data["chain_valid"])
        self.assertGreaterEqual(data["total_entries"], 3)

    def test_US15_log_never_contains_request_text(self):
        request = self.open_request(message="My laptop cannot connect to campus wifi, secret-phrase-7731.")
        self.resolve(request)
        raw = json.dumps(self.entries()["entries"])
        self.assertNotIn("secret-phrase-7731", raw)

    def test_US15_database_refuses_update_and_delete(self):
        self.open_request()
        db = connection(self.path)
        try:
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute("UPDATE audit_log SET action='request_deleted' WHERE id=1")
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute("DELETE FROM audit_log WHERE id=1")
        finally:
            db.close()

    def test_US15_tampering_is_detected_by_hash_chain(self):
        self.open_request()
        db = connection(self.path)
        try:
            with db:
                db.execute("DROP TRIGGER audit_log_no_update")
                db.execute("UPDATE audit_log SET actor_id=999 WHERE id=1")
        finally:
            db.close()
        self.assertFalse(self.entries()["chain_valid"])

    def test_US15_search_by_reference_user_action_and_date(self):
        request = self.open_request()
        student_id = self.sql("SELECT id FROM users WHERE email='240103030@sdu.edu.kz'")[0][0]
        by_ref = self.entries(f"?request_ref={request['reference']}")["entries"]
        self.assertTrue(by_ref and all(e["request_ref"] == request["reference"] for e in by_ref))
        by_user = self.entries(f"?user_id={student_id}")["entries"]
        self.assertTrue(by_user and all(e["actor_id"] == student_id for e in by_user))
        by_action = self.entries("?action=request_created")["entries"]
        self.assertTrue(by_action and all(e["action"] == "request_created" for e in by_action))
        today = datetime.now(timezone.utc).date().isoformat()
        self.assertTrue(self.entries(f"?from={today}&to={today}")["entries"])
        self.assertEqual(self.entries("?from=2000-01-01&to=2000-01-02")["entries"], [])
        for bad in ("?request_ref=nope", "?action=bogus", "?user_id=abc", "?from=01-02-2026"):
            self.assertEqual(self.admin.call("GET", "/api/admin/audit" + bad)[0], 400, bad)

    def test_US15_automatic_actions_are_labelled_as_system(self):
        request = self.open_request()
        self.sql("UPDATE requests SET sla_due_at=? WHERE id=?",
                 ((datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(), request["id"]))
        run_sla_reminders(self.path)
        entry = self.entries("?action=sla_overdue_notified")["entries"][0]
        self.assertEqual((entry["actor_role"], entry["actor_name"]), ("system", "System (automatic)"))

    def test_US15_pagination(self):
        for _ in range(3):
            self.open_request()
        page = self.entries("?limit=2")
        self.assertEqual((len(page["entries"]), page["has_more"], page["next_offset"]), (2, True, 2))

    def test_US15_csv_export_matches_filter_and_neutralizes_formulas(self):
        self.sql("UPDATE users SET name='=1+1' WHERE email='240103030@sdu.edu.kz'")
        request = self.open_request()
        status, data = self.admin.call("GET", f"/api/admin/audit/export?request_ref={request['reference']}")
        self.assertEqual(status, 200)
        import csv, io
        rows = list(csv.DictReader(io.StringIO(data["csv"])))
        self.assertTrue(rows and all(r["request_ref"] == request["reference"] for r in rows))
        self.assertEqual(list(rows[0])[:5], ["request_ref", "actor_id", "actor_name", "actor_role", "action"])
        self.assertTrue(all(len(r["entry_hash"]) == 64 for r in rows))
        self.assertEqual(rows[0]["actor_name"], "'=1+1")

    def test_US15_only_administrator_can_read_or_export(self):
        for client in (self.student, self.support, Client(self.app)):
            self.assertIn(client.call("GET", "/api/admin/audit")[0], (401, 403))
            self.assertIn(client.call("GET", "/api/admin/audit/export")[0], (401, 403))


class PrivacyTests(Base):
    """US16 - retention anonymization and approved deletion."""

    def populated_request(self):
        request = self.open_request(message="My laptop cannot connect to wifi. Call me on 8-700-000-0000.")
        self.attach(request, encode("screen.png", PNG))
        self.student.call("POST", f"/api/requests/{request['id']}/messages", {"body": "Private detail 5521 here."})
        return request

    def test_US16_deletion_request_is_single_and_visible_to_admin(self):
        status, first = self.student.call("POST", "/api/privacy/deletion", {})
        status2, second = self.student.call("POST", "/api/privacy/deletion", {})
        self.assertEqual((status, status2), (201, 201))
        self.assertEqual(first["deletion_request"]["id"], second["deletion_request"]["id"])
        self.assertEqual(self.student.call("GET", "/api/privacy/deletion")[1]["deletion_request"]["status"], "pending")
        listed = self.admin.call("GET", "/api/admin/deletions")[1]["deletions"]
        self.assertEqual([d["status"] for d in listed], ["pending"])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM audit_log WHERE action='deletion_requested'")[0][0], 1)

    def test_US16_approval_removes_personal_data_everywhere(self):
        request = self.populated_request()
        deletion = self.student.call("POST", "/api/privacy/deletion", {})[1]["deletion_request"]["id"]
        status, result = self.admin.call("POST", f"/api/admin/deletions/{deletion}/approve", {})
        self.assertEqual((status, result["status"], result["requests_anonymized"]), (200, "completed", 1))
        row = self.sql("SELECT title,message,resolution,anonymized_at FROM requests WHERE id=?", (request["id"],))[0]
        self.assertEqual((row["title"], row["message"]), ("Anonymized request", ""))
        self.assertTrue(row["anonymized_at"])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM request_attachments WHERE request_id=?", (request["id"],))[0][0], 0)
        self.assertNotIn("5521", json.dumps([dict(r) for r in self.sql("SELECT body FROM request_messages")]))
        user = self.sql("SELECT name,email,disabled_at FROM users WHERE email LIKE 'former-student-%'")[0]
        self.assertEqual(user["name"], "Former student"); self.assertTrue(user["disabled_at"])
        self.assertEqual(self.student.call("GET", "/api/requests")[0], 401)
        self.assertNotEqual(Client(self.app).login("240103030@sdu.edu.kz", "Student123!")[0], 200)
        actions = [r[0] for r in self.sql("SELECT action FROM audit_log")]
        self.assertIn("request_anonymized", actions); self.assertIn("personal_data_deleted", actions)
        self.assertTrue(self.admin.call("GET", "/api/admin/audit")[1]["chain_valid"])

    def test_US16_denial_keeps_data(self):
        request = self.populated_request()
        deletion = self.student.call("POST", "/api/privacy/deletion", {})[1]["deletion_request"]["id"]
        status, result = self.admin.call("POST", f"/api/admin/deletions/{deletion}/deny", {})
        self.assertEqual((status, result["status"]), (200, "denied"))
        row = self.sql("SELECT title,anonymized_at FROM requests WHERE id=?", (request["id"],))[0]
        self.assertEqual((row["title"], row["anonymized_at"]), ("Support request", None))
        self.assertEqual(self.student.call("GET", "/api/requests")[0], 200)
        self.assertEqual(self.admin.call("POST", f"/api/admin/deletions/{deletion}/approve", {})[0], 404)

    def test_US16_roles_are_enforced(self):
        self.assertEqual(self.support.call("POST", "/api/privacy/deletion", {})[0], 403)
        self.assertEqual(self.admin.call("POST", "/api/privacy/deletion", {})[0], 403)
        deletion = self.student.call("POST", "/api/privacy/deletion", {})[1]["deletion_request"]["id"]
        for client in (self.student, self.support):
            self.assertEqual(client.call("POST", f"/api/admin/deletions/{deletion}/approve", {})[0], 403)
        self.assertEqual(self.other.call("GET", "/api/privacy/deletion")[1]["deletion_request"], None)

    def test_US16_retention_anonymizes_only_old_requests(self):
        old, recent = self.populated_request(), self.open_request()
        self.sql("UPDATE requests SET created_at=? WHERE id=?",
                 ((datetime.now(timezone.utc) - timedelta(days=400)).isoformat(timespec="microseconds"), old["id"]))
        run_retention(self.path)
        rows = {r["id"]: r for r in self.sql("SELECT id,title,anonymized_at FROM requests")}
        self.assertTrue(rows[old["id"]]["anonymized_at"]); self.assertEqual(rows[old["id"]]["title"], "Anonymized request")
        self.assertIsNone(rows[recent["id"]]["anonymized_at"])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM request_attachments WHERE request_id=?", (old["id"],))[0][0], 0)
        reason = json.loads(self.sql("SELECT metadata FROM audit_log WHERE action='request_anonymized'")[0][0])["reason"]
        self.assertEqual(reason, "retention")
        run_retention(self.path)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM audit_log WHERE action='request_anonymized'")[0][0], 1)

    def test_US16_admin_sets_retention_period_with_bounds(self):
        self.assertEqual(self.admin.call("PUT", "/api/admin/retention", {"retention_days": 90})[0], 200)
        self.assertEqual(self.admin.call("GET", "/api/admin/retention")[1]["retention_days"], 90)
        for bad in (29, 36501, "90", 12.5, None):
            self.assertEqual(self.admin.call("PUT", "/api/admin/retention", {"retention_days": bad})[0], 400, bad)
        self.assertEqual(self.support.call("PUT", "/api/admin/retention", {"retention_days": 90})[0], 403)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM audit_log WHERE action='retention_policy_updated'")[0][0], 1)
        old = self.open_request()
        self.sql("UPDATE requests SET created_at=? WHERE id=?",
                 ((datetime.now(timezone.utc) - timedelta(days=100)).isoformat(timespec="microseconds"), old["id"]))
        run_retention(self.path)
        self.assertTrue(self.sql("SELECT anonymized_at FROM requests WHERE id=?", (old["id"],))[0][0])

    def test_US16_anonymized_request_refuses_attachments_and_downloads(self):
        request = self.populated_request()
        attachment = self.sql("SELECT id FROM request_attachments WHERE request_id=?", (request["id"],))[0][0]
        deletion = self.student.call("POST", "/api/privacy/deletion", {})[1]["deletion_request"]["id"]
        self.admin.call("POST", f"/api/admin/deletions/{deletion}/approve", {})
        self.assertEqual(self.support.call("GET", f"/api/attachments/{attachment}")[0], 404)


if __name__ == "__main__":
    unittest.main()
