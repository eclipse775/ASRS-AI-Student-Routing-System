#!/usr/bin/env python3
"""Draw low-fidelity wireframes (grey boxes, numbered task markers) for every screen of the application.

    python scripts/build_wireframes.py          (needs Pillow)
The images are written to docs/documentation/ui/ and are used by the project documentation.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "docs" / "documentation" / "ui"
W, H = 1200, 760
FONTS = "/usr/share/fonts/truetype/liberation/LiberationSans-{}.ttf"
INK, MUTED, LINE, FILL, ACCENT, MARK = "#2b2b2b", "#777777", "#8a8a8a", "#f2f2f2", "#9ec9b4", "#c0392b"


GLYPHS = [("★ ★ ★ ★ ★", "5 of 5 stars"), ("★ ★ ★ ★ ☆", "4 of 5 stars"), ("★ ★ ☆ ☆ ☆", "2 of 5 stars"), ("★ ", "rating "),
          ("▾", "v"), ("⧉", "copy"), ("→", "->"), ("☆", "")]


def clean(s):
    for a, b in GLYPHS:
        s = s.replace(a, b)
    return s


class _Fonts(dict):
    def __init__(self, style):
        super().__init__()
        self.style = style

    def __missing__(self, size):
        self[size] = ImageFont.truetype(FONTS.format(self.style), size)
        return self[size]


class Screen:
    def __init__(self, title, role, nav, active):
        self.im = Image.new("RGB", (W, H), "white")
        self.d = ImageDraw.Draw(self.im)
        self.f = _Fonts("Regular")
        self.b = _Fonts("Bold")
        self.d.rectangle((0, 0, W - 1, H - 1), outline=LINE, width=2)
        if nav is not None:
            self.d.rectangle((0, 0, 190, H), fill="#e4e4e4", outline=LINE)
            self.text(16, 16, "Campus Route", 15, bold=True)
            for i, item in enumerate(nav):
                y = 70 + i * 42
                if item == active:
                    self.d.rounded_rectangle((10, y - 8, 180, y + 26), 8, fill=ACCENT)
                self.text(24, y, item, 13, bold=(item == active))
            self.d.rectangle((190, 0, W, 52), fill="#fafafa", outline=LINE)
            self.text(206, 17, "AI Student Request Routing and Support System", 12, color=MUTED)
            self.box(W - 330, 10, 54, 30, "theme", 11)
            self.box(W - 262, 10, 150, 30, role, 11)
            self.box(W - 104, 10, 88, 30, "Sign out", 11)
        self.text(0, H - 18, "", 11)
        self.title = title

    def text(self, x, y, s, size=13, bold=False, color=INK, anchor="la"):
        self.d.text((x, y), clean(s), font=(self.b if bold else self.f)[size], fill=color, anchor=anchor)

    def box(self, x, y, w, h, label="", size=12, fill=FILL, bold=False, r=6, color=INK, anchor_center=True):
        self.d.rounded_rectangle((x, y, x + w, y + h), r, fill=fill, outline=LINE)
        if label:
            if anchor_center:
                self.d.text((x + w / 2, y + h / 2), clean(label), font=(self.b if bold else self.f)[size], fill=color, anchor="mm")
            else:
                self.text(x + 10, y + h / 2 - size / 2 - 1, label, size, bold, color)

    def button(self, x, y, w, h, label, primary=False):
        self.box(x, y, w, h, label, 12, fill=("#5f9a7d" if primary else "white"), bold=primary, color=("white" if primary else INK))

    def field(self, x, y, w, h, label, hint="", multiline=False):
        self.text(x, y - 17, label, 12, bold=True)
        self.box(x, y, w, h, hint, 12, fill="white", color=MUTED, anchor_center=False)

    def chip(self, x, y, label, fill="#dcdcdc"):
        label = clean(label)
        w = 12 + 7 * len(label)
        self.d.rounded_rectangle((x, y, x + w, y + 22), 10, fill=fill, outline=LINE)
        self.text(x + 8, y + 4, label, 11)
        return w

    def card(self, x, y, w, h, title="", sub="", chips=()):
        self.d.rounded_rectangle((x, y, x + w, y + h), 10, fill="white", outline=LINE)
        if title:
            self.text(x + 14, y + 12, title, 13, bold=True)
        if sub:
            self.text(x + 14, y + 34, sub, 11, color=MUTED)
        cx = x + w - 14
        for label, fill in chips:
            cw = 12 + 7 * len(label)
            cx -= cw
            self.chip(cx, y + 10, label, fill)
            cx -= 6

    def stat(self, x, y, w, label, value, foot=""):
        self.d.rounded_rectangle((x, y, x + w, y + 92), 10, fill="white", outline=LINE)
        self.text(x + 14, y + 10, label, 12, color=MUTED)
        self.text(x + 14, y + 32, str(value), 24, bold=True)
        self.text(x + 14, y + 68, foot, 11, color=MUTED)

    def heading(self, eyebrow, h1, sub=""):
        self.text(206, 72, eyebrow.upper(), 11, bold=True, color=MUTED)
        self.text(206, 90, h1, 24, bold=True)
        if sub:
            self.text(206, 124, sub, 12, color=MUTED)

    def mark(self, x, y, label):
        self.d.ellipse((x - 13, y - 13, x + 13, y + 13), fill=MARK)
        self.d.text((x, y), label, font=self.b[11], fill="white", anchor="mm")

    def lines(self, x, y, rows, widths, gap=30, header=True):
        cx = x
        for i, (label, w) in enumerate(zip(rows[0], widths)):
            self.text(cx, y, label, 11, bold=True, color=MUTED)
            cx += w
        self.d.line((x, y + 20, x + sum(widths), y + 20), fill=LINE)
        for r, row in enumerate(rows[1:]):
            cx = x
            for cell, w in zip(row, widths):
                self.text(cx, y + 30 + r * gap, cell, 11)
                cx += w

    def save(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        self.im.save(OUT / f"{name}.png", optimize=True)


STUDENT_NAV = ["My requests", "Notifications", "My profile"]
SUPPORT_NAV = ["Support queue", "Student feedback", "My profile"]
ADMIN_NAV = ["Routing settings", "Support analytics", "Service operations", "Audit log", "My profile"]


def w1():
    s = Screen("", "", None, "")
    s.d.rounded_rectangle((330, 110, 870, 640), 14, fill="white", outline=LINE, width=2)
    s.text(600, 150, "Campus Route", 24, bold=True, anchor="ma")
    s.text(600, 188, "AI Student Request Routing and Support System", 12, color=MUTED, anchor="ma")
    s.button(370, 230, 220, 36, "Sign in", True); s.button(610, 230, 220, 36, "Create an account")
    s.field(370, 312, 460, 38, "Email address", "240103030@sdu.edu.kz")
    s.field(370, 388, 460, 38, "Password", "••••••••")
    s.button(370, 450, 460, 42, "Sign in", True)
    s.text(370, 515, "Students register with their nine-digit ID at sdu.edu.kz.", 11, color=MUTED)
    s.text(370, 535, "Support and administrator accounts are provisioned by the school.", 11, color=MUTED)
    s.mark(350, 248, "T1"); s.mark(850, 407, "T2"); s.mark(850, 471, "T3")
    s.save("01_sign_in")


def w2():
    s = Screen("", "Student", STUDENT_NAV, "My requests")
    s.heading("Student workspace", "How can we help?", "You describe the issue. We will find the team that can help you.")
    for i, (a, b, c) in enumerate([("Total requests", 5, "All your support conversations"), ("Open requests", 3, "With a team or awaiting review"), ("Resolved", 2, "Support completed")]):
        s.stat(206 + i * 262, 150, 246, a, b, c)
    s.card(206, 262, 380, 470); s.text(222, 276, "Send a new request", 15, bold=True)
    s.field(222, 330, 348, 36, "Subject", "A short description of your issue")
    s.field(222, 398, 348, 110, "Your request", "Describe what happened…")
    s.field(222, 540, 348, 34, "Priority", "Normal  ▾")
    s.field(222, 610, 348, 34, "Attachments (optional)", "Choose files…  (PNG, JPG, PDF)")
    s.button(222, 668, 130, 40, "Send request", True)
    s.card(606, 262, 580, 470); s.text(622, 276, "My requests", 15, bold=True)
    s.field(622, 330, 200, 34, "Search requests", "Subject, message, or ID"); s.field(836, 330, 150, 34, "Status", "All statuses ▾"); s.field(1000, 330, 170, 34, "Department", "All departments ▾")
    s.text(622, 378, "Showing 3 of 5 requests", 11, color=MUTED); s.text(1090, 378, "Clear filters", 11, bold=True)
    for i, (t, chips) in enumerate([("Library access card", [("Escalated", "#e6d9f2")]), ("Tuition payment receipt", [("Received", "#d6e3f5"), ("1 new message", "#fbe7c6")]), ("Wi-Fi login fails in dorm", [("In Progress", "#d6f0e0")])]):
        s.card(622, 410 + i * 104, 548, 92, t, "REQ-0000%d · Department · updated today" % (9 - i), chips)
        s.text(1000, 478 + i * 104, "Open request & messages", 11, bold=True)
    s.mark(580, 290, "T4"); s.mark(1176, 346, "T5"); s.mark(222, 150, "T6"); s.mark(590, 626, "T7")
    s.save("02_student_home")


def w3():
    s = Screen("", "Student", STUDENT_NAV, "My requests")
    s.d.rectangle((190, 53, W, H), fill="#c9c9c9")
    s.d.rounded_rectangle((280, 70, 920, 745), 14, fill="white", outline=LINE, width=2)
    s.text(300, 86, "REQ-00007", 11, color=MUTED); s.text(300, 104, "Tuition payment receipt", 18, bold=True)
    s.chip(300, 140, "Resolved", "#d6f0e0"); s.text(300, 172, "I paid my tuition fee yesterday but the receipt is missing in the portal.", 12)
    s.button(300, 200, 170, 30, "This is an emergency")
    s.text(300, 246, "History", 13, bold=True)
    for i, t in enumerate(["Received · sent to Financial Aid", "In Progress · status changed", "Resolved · Receipt attached to your account"]):
        s.d.ellipse((303, 274 + i * 28, 311, 282 + i * 28), fill=ACCENT); s.text(322, 270 + i * 28, t, 11)
    s.text(300, 366, "Messages", 13, bold=True)
    s.box(300, 392, 360, 30, "SDU Helpdesk: Could you send the payment date?", 11, anchor_center=False)
    s.box(480, 430, 360, 30, "You: Paid on 12 November, ref. TR-48213.", 11, fill="#e1efe7", anchor_center=False)
    s.box(300, 474, 540, 38, "Write a reply or add a missing detail…", 11, fill="white", color=MUTED, anchor_center=False); s.button(770, 520, 70, 28, "Send", True)
    s.text(300, 566, "Attachments", 13, bold=True); s.text(300, 592, "receipt.pdf  0.2 MB", 12); s.button(750, 586, 90, 26, "Download")
    s.text(300, 636, "Rate the support", 13, bold=True); s.text(300, 660, "★ ★ ★ ★ ☆", 18, color="#c98a1a"); s.box(420, 656, 330, 34, "Optional comment…", 11, fill="white", color=MUTED, anchor_center=False)
    s.button(766, 656, 74, 34, "Send", True); s.button(300, 704, 130, 30, "Reopen request")
    for x, y, t in [(870, 215, "T8"), (870, 310, "T9"), (870, 450, "T10"), (870, 596, "T11"), (870, 676, "T12")]:
        s.mark(x, y, t)
    s.save("03_request_details")


def w4():
    s = Screen("", "Student", STUDENT_NAV, "Notifications")
    s.heading("Student workspace", "Notifications", "Confirmations and updates about your requests.")
    for i, (t, m) in enumerate([("REQ-00012 was routed to IT Helpdesk", "Estimated first response: 8 business hours"), ("REQ-00010 status changed to In Progress", "Financial Aid started working on your request"), ("REQ-00007 was resolved", "Please rate the support you received")]):
        s.card(206, 160 + i * 98, 970, 82, t, m, [("New", "#fbe7c6")] if i == 0 else [])
        s.button(1070, 200 + i * 98, 96, 28, "Mark read")
    s.button(206, 470, 150, 34, "Mark all read")
    s.mark(190, 176, "T13"); s.mark(1180, 214, "T14")
    s.save("04_notifications")


def w5():
    s = Screen("", "Student", STUDENT_NAV, "My profile")
    s.heading("Your account", "My profile", "Your student and academic details linked to this account.")
    s.d.rounded_rectangle((206, 150, 1176, 300), 12, fill="white", outline=LINE); s.d.rectangle((207, 151, 1175, 215), fill="#dfe9e3")
    s.d.ellipse((230, 175, 310, 255), fill=ACCENT, outline=LINE); s.text(270, 215, "KM", 18, bold=True, anchor="mm")
    s.text(330, 232, "Karakat Maxutova", 18, bold=True); s.chip(330, 262, "Student · Year 3"); s.chip(450, 262, "240103030@sdu.edu.kz  ⧉")
    s.text(1160, 230, "Member since  November 15, 2026", 12, color=MUTED, anchor="ra")
    for i, (a, b) in enumerate([("Total requests", 5), ("Open requests", 3), ("Resolved", 2)]):
        s.stat(206 + i * 330, 320, 310, a, b, "Press to open the list")
    s.card(206, 430, 470, 310); s.text(222, 444, "Account details", 15, bold=True)
    for i, (a, b) in enumerate([("Student ID", "240103030"), ("Admission year", "2024"), ("Study year", "Year 3"), ("Academic year", "2026-2027")]):
        s.text(222, 486 + i * 56, a, 11, color=MUTED); s.text(222, 502 + i * 56, b, 14, bold=True); s.box(620, 490 + i * 56, 40, 30, "⧉", 12)
    s.card(696, 430, 480, 120); s.text(712, 444, "Appearance", 15, bold=True)
    for i, t in enumerate(["Light", "Dark", "System"]):
        s.box(712 + i * 150, 480, 136, 56, t, 12)
    s.card(696, 566, 480, 174); s.text(712, 580, "Recent requests", 15, bold=True); s.text(1100, 582, "View all", 11, bold=True)
    for i, t in enumerate(["Library access card", "Transcript for scholarship"]):
        s.box(712, 614 + i * 54, 448, 44, t, 12, anchor_center=False)
    s.mark(190, 336, "T15"); s.mark(690, 506, "T16"); s.mark(1160, 440, "T17")
    s.save("05_profile")


def w6():
    s = Screen("", "Support", SUPPORT_NAV, "Support queue")
    s.d.rounded_rectangle((206, 70, 1176, 150), 10, fill="#fdeaea", outline="#c0392b", width=2)
    s.text(222, 82, "Urgent request · REQ-00001 · Health Services", 13, bold=True); s.text(222, 106, "Emergency signals detected: chest_pain, breathing · 6s ago", 11); s.button(1010, 96, 70, 30, "Open"); s.button(1090, 96, 70, 30, "Acknowledge")
    s.card(206, 164, 970, 62, "Staff reminders", "REQ-00006 is overdue for its first response in IT Helpdesk.", [("1 unread", "#fbe7c6")]); s.button(1090, 190, 70, 26, "Mark read")
    for i, (a, b, c) in enumerate([("In this view", 7, "Urgent first, then oldest"), ("Awaiting route review", 1, "Review target: 4 business hours"), ("Marked urgent", 1, "Automatic emergency flag")]):
        s.stat(206 + i * 330, 242, 310, a, b, c)
    for i, (a, b) in enumerate([("Status", "All"), ("Department", "All"), ("Priority", "All"), ("Response target", "Overdue ▾")]):
        s.field(206 + i * 200, 372, 180, 32, a, b)
    for i, (t, ch, sub) in enumerate([("Wi-Fi login fails in dorm", [("Overdue", "#f6c9c4"), ("Received", "#d6e3f5")], "IT Helpdesk · AI: IT 98%"), ("Transcript for scholarship", [("Escalated", "#e6d9f2")], "Unassigned · AI: Academic 49%")]):
        s.card(206, 430 + i * 150, 970, 135, t, "REQ-0000%d · Karakat Maxutova · %s" % (6 + i, sub), ch)
        s.box(900, 480 + i * 150, 160, 32, "IT Helpdesk ▾", 12); s.button(1070, 480 + i * 150, 90, 32, "Route", True); s.button(900, 524 + i * 150, 100, 30, "Start work")
        s.text(222, 530 + i * 150, "Details and messages (2)    ★ 5/5", 11, bold=True)
    s.mark(190, 120, "T18"); s.mark(190, 195, "T19"); s.mark(190, 388, "T20"); s.mark(890, 496, "T21"); s.mark(190, 490, "T22")
    s.save("06_support_queue")


def w7():
    s = Screen("", "Support", SUPPORT_NAV, "Student feedback")
    s.heading("Support", "Student feedback", "Ratings and comments students leave after a request is resolved.")
    for i, (a, b, c) in enumerate([("Average rating", "3.1 / 5", "7 ratings"), ("Low ratings (1-2)", 3, "Worth a follow-up"), ("With a comment", 7, "Written feedback")]):
        s.stat(206 + i * 330, 150, 310, a, b, c)
    s.field(222, 290, 220, 34, "Rating", "All ratings ▾"); s.field(462, 290, 240, 34, "Department", "All departments ▾"); s.button(722, 290, 120, 34, "Apply filters", True)
    s.card(206, 350, 600, 390); s.text(222, 364, "Recent feedback", 15, bold=True)
    for i, (st, c) in enumerate([("★ ★ ★ ★ ★", "Fast and very clear instructions."), ("★ ★ ☆ ☆ ☆", "The answer took three days.")]):
        s.box(222, 400 + i * 150, 568, 134, "", 12); s.text(236, 412 + i * 150, st, 15, color="#c98a1a"); s.text(380, 414 + i * 150, "REQ-0000%d · IT Helpdesk" % (6 - i), 11, color=MUTED)
        s.text(236, 444 + i * 150, c, 12); s.button(236, 490 + i * 150, 110, 28, "Open request")
    s.card(826, 350, 350, 220); s.text(842, 364, "By department", 15, bold=True)
    s.lines(842, 404, [("Department", "Ratings", "Avg"), ("IT Helpdesk", "6", "3.3"), ("Financial Aid", "1", "2.0")], [160, 90, 60])
    s.mark(190, 166, "T23"); s.mark(860, 306, "T24"); s.mark(800, 560, "T25")
    s.save("07_support_feedback")


def w8():
    s = Screen("", "Administrator", ADMIN_NAV, "Routing settings")
    s.heading("Administration", "Routing settings", "Confidence threshold, model status and staff corrections.")
    s.card(206, 150, 470, 150); s.text(222, 164, "Review threshold", 15, bold=True); s.text(222, 194, "Requests below this confidence go to staff review.", 11, color=MUTED)
    s.box(222, 226, 240, 34, "0.65", 13, fill="white", anchor_center=False); s.button(476, 226, 90, 34, "Save", True)
    s.card(696, 150, 480, 150); s.text(712, 164, "Routing model", 15, bold=True); s.text(712, 194, "Provider: local model · version nb-2dc33a68aede", 11, color=MUTED); s.text(712, 214, "Training examples: 214 · accuracy: 0.84", 11, color=MUTED); s.button(712, 250, 160, 32, "Retrain from corrections")
    s.card(206, 320, 970, 410); s.text(222, 334, "Recent staff corrections", 15, bold=True)
    s.lines(222, 374, [("Request", "AI route", "Staff route", "Reason", "When"), ("REQ-00008", "Academic", "Academic", "Escalated, confirmed", "today"), ("REQ-00009", "IT", "Library", "Reassigned", "today")], [150, 170, 190, 260, 140], 34)
    s.mark(190, 166, "T26"); s.mark(1190, 340, "T27")
    s.save("08_routing_settings")


def w9():
    s = Screen("", "Administrator", ADMIN_NAV, "Support analytics")
    s.heading("Administration", "Support analytics", "Live figures through today. Date filters use the school's time zone.")
    s.field(222, 174, 150, 32, "From", "2026-10-17"); s.field(392, 174, 150, 32, "To", "2026-11-16"); s.button(562, 174, 110, 32, "Apply", True)
    for i, (a, b, c) in enumerate([("Requests", 12, "in the selected period"), ("Routing agreement", "86%", "6 labeled examples"), ("Average rating", "3.9", "7 ratings")]):
        s.stat(206 + i * 330, 230, 310, a, b, c)
    s.card(206, 346, 470, 190); s.text(222, 360, "Requests by department", 15, bold=True)
    s.lines(222, 396, [("Department", "Requests"), ("IT Helpdesk", "6"), ("Financial Aid", "3"), ("Staff review", "3")], [300, 100], 30)
    s.card(696, 346, 480, 190); s.text(712, 360, "First response time", 15, bold=True)
    s.lines(712, 396, [("Department", "Average", "Max"), ("IT Helpdesk", "12 min", "40 min"), ("Financial Aid", "1 h", "2 h")], [220, 110, 100], 30)
    s.card(206, 556, 970, 180); s.text(222, 570, "Requests by category and feedback by department", 15, bold=True)
    s.mark(190, 190, "T28"); s.mark(190, 246, "T29"); s.mark(690, 362, "T30"); s.mark(1190, 362, "T31")
    s.save("09_admin_analytics")


def w10():
    s = Screen("", "Administrator", ADMIN_NAV, "Service operations")
    s.heading("Administration", "Service operations", "Escalation contacts, response targets, school holidays and data retention.")
    for i, t in enumerate(["On-call contacts", "Response targets", "Data and deletion"]):
        s.box(206 + i * 190, 156, 176, 34, t, 12, fill=(ACCENT if i == 1 else FILL), bold=(i == 1))
    s.card(206, 210, 580, 360); s.text(222, 224, "Business calendar and response targets", 15, bold=True)
    s.field(222, 280, 140, 32, "Opens", "09:00"); s.field(382, 280, 140, 32, "Closes", "17:00"); s.field(542, 280, 230, 32, "Time zone", "Asia/Almaty")
    for i, (d, hrs) in enumerate([("IT Helpdesk", "8"), ("Financial Aid", "24"), ("Academic Advising", "24"), ("Health Services", "4"), ("Campus Security", "1")]):
        s.box(222 + (i % 2) * 280, 350 + (i // 2) * 44, 260, 34, "%s    %s business hours" % (d, hrs), 11, fill="white", anchor_center=False)
    s.button(222, 510, 150, 36, "Save calendar", True); s.button(660, 510, 112, 36, "Add holiday")
    s.card(806, 210, 370, 160); s.text(822, 224, "Retention period", 15, bold=True); s.box(822, 262, 200, 34, "365 days", 12, fill="white", anchor_center=False); s.button(822, 310, 170, 34, "Save retention", True)
    s.card(806, 386, 370, 184); s.text(822, 400, "Student deletion requests", 15, bold=True); s.text(822, 434, "Karakat Maxutova · 4 requests", 12); s.button(822, 466, 150, 32, "Approve and erase", True); s.button(984, 466, 70, 32, "Deny")
    s.mark(190, 172, "T32"); s.mark(790, 326, "T33"); s.mark(1190, 226, "T34"); s.mark(1190, 400, "T35")
    s.save("10_service_operations")


def w11():
    s = Screen("", "Administrator", ADMIN_NAV, "Audit log")
    s.heading("Administration", "Audit log", "Append-only record of routing, status, alerts and privacy actions. Request text is never included.")
    s.field(222, 182, 200, 32, "Request reference", "REQ-00012"); s.field(440, 182, 130, 32, "User ID", ""); s.field(588, 182, 190, 32, "Action", "All actions ▾"); s.field(796, 182, 150, 32, "From", "mm/dd/yyyy"); s.field(964, 182, 150, 32, "To", "mm/dd/yyyy")
    s.button(222, 232, 130, 34, "Search", True); s.button(366, 232, 130, 34, "Export CSV")
    s.box(206, 282, 970, 36, "Hash chain verified", 13, fill="#dcefe4", bold=True, anchor_center=False)
    s.lines(222, 338, [("Time", "Request", "Actor", "Action", "Change"), ("Nov 16 04:06", "REQ-00006", "System (automatic)", "sla overdue notified", "{} → {state: overdue}"), ("Nov 16 04:06", "REQ-00008", "Karakat Maxutova", "request created", "→ {status: Escalated}"), ("Nov 16 04:05", "REQ-00005", "SDU Helpdesk", "status changed", "In Progress → Resolved")], [130, 120, 200, 200, 300], 40)
    s.text(222, 700, "Showing 100 of 31 entries · Next page", 11, color=MUTED)
    s.mark(190, 198, "T36"); s.mark(510, 249, "T37"); s.mark(1190, 300, "T38")
    s.save("11_audit_log")


if __name__ == "__main__":
    for build in (w1, w2, w3, w4, w5, w6, w7, w8, w9, w10, w11):
        build()
    print("wireframes:", sorted(p.name for p in OUT.glob("*.png")))
