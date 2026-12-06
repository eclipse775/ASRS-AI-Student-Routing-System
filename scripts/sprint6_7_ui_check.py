#!/usr/bin/env python3
"""Browser check for Sprint 6 (US13 SLA reminders, US14 attachments) and Sprint 7 (US15 audit log, US16 deletion).

Needs Python Playwright with Chromium:  pip install playwright && playwright install chromium
Start a clean demo server first (the script edits deadlines in that database, so use a throwaway one):
    python run.py --demo --ai local --no-scheduler --port 8765 --database /tmp/s67.sqlite3
Then run it from the repository root:
    python scripts/sprint6_7_ui_check.py --db /tmp/s67.sqlite3 --out docs/evidence/sprint6_7_ui_check.json --shots /tmp/shots
The last step deletes the demo student's data, so run it only on a throwaway database.
"""
import argparse, json, os, sqlite3, struct, sys, zlib
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from playwright.sync_api import sync_playwright
from app.scheduler import run_sla_reminders

checks = []


def check(name, ok, detail=""):
    checks.append({"name": name, "passed": bool(ok), "detail": str(detail)})
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))


def png_file(path):
    """Write a small valid PNG (a red error banner) so no image library is needed."""
    width, height = 480, 200
    rows = b"".join(b"\x00" + (b"\xb4\x23\x18" * width if 60 <= y < 120 else b"\xf4\xf6\xf8" * width) for y in range(height))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) +
                           chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--base", default="http://127.0.0.1:8765"); ap.add_argument("--db", required=True)
    ap.add_argument("--out", default=""); ap.add_argument("--shots", default="")
    args = ap.parse_args(); base = args.base
    if args.shots: os.makedirs(args.shots, exist_ok=True)
    shot = lambda page, name: page.screenshot(path=os.path.join(args.shots, name)) if args.shots else None

    def sql(query, params=()):
        db = sqlite3.connect(args.db, timeout=10); db.row_factory = sqlite3.Row
        with db: rows = db.execute(query, params).fetchall()
        db.close(); return rows

    def login(ctx, email, password):
        page = ctx.new_page(); page.set_viewport_size({"width": 1280, "height": 1300}); page.goto(base)
        page.wait_for_selector("input[name=email]"); page.fill("input[name=email]", email); page.fill("input[name=password]", password)
        page.click("button[type=submit]:has-text('Sign in')"); page.wait_for_selector(".workspace"); page.wait_for_timeout(700)
        return page

    image = "/tmp/sprint6_7_check.png"; png_file(image)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        st = login(browser.new_context(viewport={"width": 1280, "height": 1300}), "240103030@sdu.edu.kz", "Student123!")
        # US14: attach while submitting
        st.fill("#request-title", "Wi-Fi login fails in dorm"); st.fill("#request-message", "I cannot connect my laptop to campus Wi-Fi. The screenshot shows the error.")
        st.set_input_files("#request-attachments", image); st.click("#request-form button[type=submit]"); st.wait_for_timeout(1500)
        for title, text in [("Tuition receipt missing", "I paid my tuition yesterday but the receipt is missing in the portal."),
                            ("Transcript for scholarship", "I need an official transcript for my scholarship application.")]:
            st.fill("#request-title", title); st.fill("#request-message", text); st.click("#request-form button[type=submit]"); st.wait_for_timeout(900)
        stored = sql("SELECT original_name,content_type FROM request_attachments")
        check("US14 attachment sent with a new request is stored", [(r[0], r[1]) for r in stored] == [("sprint6_7_check.png", "image/png")], [tuple(r) for r in stored])
        st.locator(".request-card:has-text('Wi-Fi login fails') [data-action=detail]").first.click(); st.wait_for_selector(".thread"); st.wait_for_timeout(800)
        dialog = st.inner_text(".thread").replace("\n", " ") if st.locator(".thread").count() else ""
        page_text = st.inner_text("body")
        check("US14 student dialog lists the file with a Download button", "sprint6_7_check.png" in page_text and st.locator("a:has-text('Download')").count() >= 1)
        shot(st, "01_student_attachment.png"); st.keyboard.press("Escape"); st.wait_for_timeout(300)

        # US13: make one request overdue and one due soon, run the reminder job
        now = datetime.now(timezone.utc)
        ids = {r["title"]: r["id"] for r in sql("SELECT id,title FROM requests ORDER BY id DESC LIMIT 3")}
        sql("UPDATE requests SET sla_due_at=? WHERE id=?", ((now - timedelta(hours=3)).isoformat(), ids["Wi-Fi login fails in dorm"]))
        sql("UPDATE requests SET sla_due_at=? WHERE id=?", ((now + timedelta(minutes=35)).isoformat(), ids["Tuition receipt missing"]))
        run_sla_reminders(args.db); run_sla_reminders(args.db)
        notices = sql("SELECT COUNT(*) FROM staff_notifications WHERE kind='sla_overdue'")[0][0]
        staff = sql("SELECT COUNT(*) FROM users WHERE role='support' AND disabled_at IS NULL")[0][0]
        check("US13 reminder job notifies staff once even when run twice", notices == staff, f"{notices} notice(s) for {staff} staff")
        sp = login(browser.new_context(viewport={"width": 1280, "height": 1300}), "helpdesk@sdu.edu.kz", "Support123!"); sp.wait_for_timeout(1200)
        text = sp.inner_text("body")
        check("US13 support queue shows the reminder, an Overdue badge and a Due-soon badge",
              "Staff reminders" in text and "overdue for its first response" in text and "Overdue" in text and "Due in" in text)
        shot(sp, "02_support_queue_overdue.png")
        sp.select_option("#filter-sla", "overdue"); sp.wait_for_timeout(1200)
        cards = sp.locator("article:has-text('REQ-')").count() or sp.locator(".request-card").count()
        body = sp.inner_text("body")
        check("US13 Overdue filter shows the overdue request only", "Wi-Fi login fails in dorm" in body and "Tuition receipt missing" not in body)
        shot(sp, "03_support_overdue_filter.png")
        sp.select_option("#filter-sla", ""); sp.wait_for_timeout(800)
        sp.locator("[data-action=detail]").first.click(); sp.wait_for_timeout(1200)
        check("US14 support sees the attachment in the request details", "sprint6_7_check.png" in sp.inner_text("body") and sp.locator("a:has-text('Download')").count() >= 1)
        shot(sp, "04_support_detail.png")
        with sp.expect_download(timeout=8000) as download:
            sp.locator("a:has-text('Download')").first.click()
        check("US14 downloaded file is identical to the uploaded file", open(download.value.path(), "rb").read() == open(image, "rb").read())

        # US15 and settings
        ad = login(browser.new_context(viewport={"width": 1280, "height": 1300}, accept_downloads=True), "admin@sdu.edu.kz", "Admin12345!")
        ad.goto(base + "/audit"); ad.wait_for_timeout(1500); audit_text = ad.inner_text("body")
        check("US15 audit page verifies the hash chain and labels automatic actions", "Hash chain verified" in audit_text and "System (automatic)" in audit_text)
        shot(ad, "05_admin_audit.png")
        with ad.expect_download(timeout=8000) as download: ad.click("[data-action=feature-export-audit]")
        check("US15 CSV export downloads", download.value.suggested_filename == "campus-route-audit.csv", download.value.suggested_filename)
        ad.goto(base + "/operations"); ad.wait_for_timeout(1000); ad.click("[data-action=feature-op-tab][data-tab=sla]"); ad.wait_for_timeout(800)
        check("US13 response targets tab shows business hours and department targets", ad.locator("#business-open").count() == 1 and "IT Helpdesk" in ad.inner_text("body"))
        shot(ad, "07_admin_response_targets.png")

        # US16: student asks for deletion, administrator approves
        st.goto(base + "/"); st.wait_for_selector("[data-action=feature-request-deletion]")
        st.once("dialog", lambda d: d.accept()); st.click("[data-action=feature-request-deletion]"); st.wait_for_timeout(1200)
        check("US16 student sees the deletion request as pending", "pending" in st.inner_text("body").lower())
        shot(st, "08_student_deletion_pending.png")
        ad.goto(base + "/operations"); ad.wait_for_timeout(1000); ad.click("[data-action=feature-op-tab][data-tab=privacy]"); ad.wait_for_timeout(900)
        check("US16 administrator sees the pending request with Approve and Deny", ad.locator("[data-action=feature-approve-deletion]").count() == 1 and ad.locator("[data-action=feature-deny-deletion]").count() == 1)
        shot(ad, "09_admin_deletion_pending.png")
        ad.once("dialog", lambda d: d.accept()); ad.click("[data-action=feature-approve-deletion]"); ad.wait_for_timeout(1500)
        shot(ad, "10_admin_deletion_done.png")
        left = sql("SELECT COUNT(*) FROM requests r JOIN users u ON u.id=r.student_id WHERE u.email='anonymized@invalid.local' AND r.title='Anonymized request' AND r.message=''")[0][0]
        check("US16 approval anonymizes all the student's requests and removes attachments",
              left >= 3 and sql("SELECT COUNT(*) FROM request_attachments")[0][0] == 0, f"{left} anonymized")
        check("US16 account becomes Former student and cannot sign in again",
              sql("SELECT COUNT(*) FROM users WHERE name='Former student' AND disabled_at IS NOT NULL")[0][0] == 1)
        ad.goto(base + "/audit"); ad.wait_for_timeout(1500)
        text = ad.inner_text("body")
        check("US16 audit log keeps the deletion events and the chain stays valid", "personal data deleted" in text.lower() and "Hash chain verified" in text)
        shot(ad, "11_admin_audit_after.png")
        retry = browser.new_context().new_page(); retry.goto(base); retry.fill("input[name=email]", "240103030@sdu.edu.kz"); retry.fill("input[name=password]", "Student123!")
        retry.click("button[type=submit]:has-text('Sign in')"); retry.wait_for_timeout(1200)
        check("US16 deleted student cannot sign in", retry.locator(".workspace").count() == 0)
        browser.close()
    result = {"status": "passed" if all(c["passed"] for c in checks) else "failed", "checks": checks}
    if args.out: open(args.out, "w", encoding="utf-8").write(json.dumps(result, indent=2) + "\n")
    print(result["status"], f"{sum(c['passed'] for c in checks)}/{len(checks)}")
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
