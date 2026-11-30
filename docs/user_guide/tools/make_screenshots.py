"""Regenerate every screenshot and practice file used by the User Guide (docs/user_guide/).

    python docs/user_guide/tools/make_screenshots.py

Safe to run on an advisor's computer: it works in a SEPARATE, throw-away database (capstone_userguide) and a temporary
backup folder, so the real `capstone` database and real backups are never touched. MySQL must be running
(docker compose up -d). All people, grades and instructors below are FICTIONAL.

Outputs:  docs/user_guide/images/*.png                       screenshots, in the order of an advising session
          docs/user_guide/samples/*.csv                      practice files that ship with the guide
          docs/user_guide/samples/Sample_Advising_Report.pdf
Overrides: GUIDE_REPO (the project folder), GUIDE_OUT (the docs/user_guide folder to write into).
"""
from __future__ import annotations

import csv
import os
import shutil
import sys
import tempfile
from pathlib import Path

GUIDE_DB = "capstone_userguide"
os.environ["DB_NAME"] = GUIDE_DB                                   # must be set BEFORE config is imported
os.environ["BACKUP_DIR"] = str(Path(tempfile.gettempdir()) / "DegreeTracker_guide" / "backups")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

HERE = Path(__file__).resolve().parent
GUIDE = Path(os.getenv("GUIDE_OUT", HERE.parent))                  # docs/user_guide
REPO = Path(os.getenv("GUIDE_REPO", HERE.parents[2]))
sys.path.insert(0, str(REPO))
IMG, SAMPLES = GUIDE / "images", GUIDE / "samples"

import mysql.connector                                              # noqa: E402
from PySide6.QtCore import QEvent, QRectF, QSizeF, QUrl, Qt                # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QTextDocument   # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox             # noqa: E402

import config as cfg                                                # noqa: E402

assert cfg.DB_NAME == GUIDE_DB, "refusing to run against the real database"

# ---------------------------------------------------------------------------- never block on a pop-up
QMessageBox.information = lambda *a, **k: QMessageBox.StandardButton.Ok
QMessageBox.critical = lambda *a, **k: QMessageBox.StandardButton.Ok
QMessageBox.warning = lambda *a, **k: QMessageBox.StandardButton.Ok
QMessageBox.question = lambda *a, **k: QMessageBox.StandardButton.Yes

app = QApplication.instance() or QApplication(["guide"])

import backup                                                       # noqa: E402
import catalog_tabs                                                 # noqa: E402
import db                                                           # noqa: E402
import main                                                         # noqa: E402
import migrate                                                      # noqa: E402
import panels                                                       # noqa: E402
import report                                                       # noqa: E402
import workspace                                                    # noqa: E402
from audit import missing_prereqs                                   # noqa: E402
from common import STYLE                                            # noqa: E402
from plan_tabs import EquivalencyDialog                             # noqa: E402

app.setStyleSheet(STYLE)
W, H = 1300, 720
PLANNED = "CMSCI 359"                                               # the course the advisor plans for Spring 2027 (it is in the sample schedule)
SHOW_DIR = Path(tempfile.gettempdir()) / "Advising Files"          # short, tidy path shown in the file boxes of the screenshots


# ---------------------------------------------------------------------------- helpers
def pump(n: int = 4):
    for _ in range(n):
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)    # really remove replaced widgets
        app.processEvents()


def shot(widget, name: str, size=None):
    if size:
        widget.resize(*size)
    widget.show(); pump()
    widget.grab().save(str(IMG / f"{name}.png"))
    print("  saved", name)


def msgbox(parent, kind, title, text, buttons, name):
    mb = QMessageBox(kind, title, text, buttons, parent)
    shot(mb, name)
    mb.close()


def find_row(table, col: int, text: str) -> int:
    for r in range(table.rowCount()):
        it = table.item(r, col)
        if it and text in it.text():
            return r
    return -1


def write_csv(name: str, header: list[str], rows: list[list]) -> Path:
    p = SAMPLES / name
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    return p


def fresh_database():
    c = mysql.connector.connect(host=cfg.DB_HOST, port=cfg.DB_PORT, user=cfg.DB_USER, password=cfg.DB_PASSWORD, **cfg.DB_EXTRA)
    c.cursor().execute(f"DROP DATABASE IF EXISTS `{GUIDE_DB}`")     # the guide's own scratch database only
    c.close()
    shutil.rmtree(cfg.BACKUP_DIR, ignore_errors=True)
    migrate.run()


# ---------------------------------------------------------------------------- fictional practice files
INSTRUCTORS = ["Brooks, Elijah", "Singh, Anita", "Haddad, Sara", "Okafor, Daniel", "Lindqvist, Mara", "Reyes, Tomas"]
PATTERNS = [("M W F", "9:00 AM", "9:50 AM"), ("T R", "9:30 AM", "10:45 AM"), ("M W F", "11:00 AM", "11:50 AM"),
            ("T R", "12:30 PM", "1:45 PM"), ("M W", "2:00 PM", "3:15 PM"), ("T R", "3:30 PM", "4:45 PM")]


def make_samples() -> dict[str, Path]:
    SAMPLES.mkdir(parents=True, exist_ok=True)
    # Spring 2027 schedule: every Math/CS-department course the catalog offers in spring, plus a few CORE courses
    rows, k = [], 0
    for c in db.all_courses():
        dept = c["code"].split()[0]
        if dept not in ("CMSCI", "CYBER", "DATA", "MATH", "THEOL", "PHIL", "AMER", "WCIV") or c["when_offered"] in ("Fall", "Not Offered"):
            continue
        n = 2 if c["code"] in ("CMSCI 120", "CMSCI 125", "MATH 247") else 1
        for s in range(n):
            days, start, finish = PATTERNS[k % len(PATTERNS)]
            rows.append([f"{c['code'].replace(' ', '-')}-{'AB'[s]}", "Full Semester", c["name"], c["credits"], "Classroom (IP)", 25, 8 + k % 15,
                         "EMMIT", f"ACNTR {300 + k % 30}", INSTRUCTORS[k % len(INSTRUCTORS)], days, start, finish, "Jan 20 2027", "May 7 2027"])
            k += 1
        if c["code"] == "CMSCI 120":                                       # a lab section
            rows.append(["CMSCI-120-A-L", "Full Semester", c["name"] + " Lab", 0, "Classroom (IP)", 20, 9, "EMMIT", "ACNTR 112",
                         "Brooks, Elijah", "R", "2:00 PM", "3:50 PM", "Jan 20 2027", "May 7 2027"])
    files = {"schedule": write_csv("sample_schedule_spring2027.csv", [
        "code", "subterm", "title", "credits", "type", "capacity", "enrollment", "location", "room", "professor", "days",
        "start", "finish", "start_date", "end_date"], rows)}

    files["roster"] = write_csv("sample_roster.csv", ["first_name", "last_name", "email", "catalog_year", "programs", "advisor_email"], [
        ["Maya", "Chen", "maya.chen@example.edu", "2026-2027", "Data;Math-M", "advisor@example.edu"],
        ["Leo", "Park", "leo.park@example.edu", "2025-2026", "Cyber", "advisor@example.edu"],
        ["Ben", "Byte", "ben@example.edu", "2024-2025", "Cyber;CS", "advisor@example.edu"]])          # already exists -> rejected

    files["programs"] = write_csv("sample_programs_music_minor.csv", [
        "program_code", "program_name", "type", "credits_required", "department", "course_code", "requirement_type",
        "electives_needed", "catalog_year", "course_title", "course_credits"], [
        ["MUSC-M", "Music Minor", "Minor", 18, "Fine Arts", "MUSC 101", "Core", 1, "", "Music Theory I", 3],
        ["MUSC-M", "Music Minor", "Minor", 18, "Fine Arts", "MUSC 102", "Core", 1, "", "Music Theory II", 3],
        ["MUSC-M", "Music Minor", "Minor", 18, "Fine Arts", "MUSC 210", "Core", 1, "", "Music History", 3],
        ["MUSC-M", "Music Minor", "Minor", 18, "Fine Arts", "MUSC 305", "Elective", 1, "", "Jazz Ensemble", 3],
        ["MUSC-M", "Music Minor", "Minor", 18, "Fine Arts", "MUSC 310", "Elective", 1, "", "Composition", 3]])

    j = "jordan.rivers@example.edu"
    files["transcript"] = write_csv("sample_transcript_jordan_rivers.csv", [
        "student_email", "course_code", "term", "year", "status", "grade", "transfer", "title", "credits"], [
        [j, "CSC 151", "Fall", 2024, "Completed", "A", "yes", "Introduction to Computer Science I", 3],
        [j, "MAT 210", "Fall", 2024, "Completed", "B+", "yes", "Discrete Mathematics", 3],
        [j, "ENG 101", "Fall", 2024, "Completed", "A-", "yes", "English Composition I", 3],
        [j, "HIS 120", "Fall", 2024, "Completed", "B", "yes", "World Civilizations to 1500", 3],
        [j, "CMSCI 125", "Spring", 2025, "Completed", "B+", "", "Introduction to Computer Science II", 3],
        [j, "CYBER 100", "Spring", 2025, "Completed", "A", "", "Foundations of Cybersecurity", 3],
        [j, "FSYM 101", "Spring", 2025, "Completed", "A-", "", "First-Year Symposium", 3],
        [j, "MATH 247", "Spring", 2025, "Completed", "B", "", "Calculus I", 4],
        [j, "CMSCI 256", "Fall", 2025, "Completed", "B", "", "Principles of Software Development", 3],
        [j, "CYBER 260", "Fall", 2025, "Completed", "B+", "", "Networking Administration", 3],
        [j, "PHIL 103", "Fall", 2025, "Completed", "B+", "", "", 3],
        [j, "WCIV 102", "Fall", 2025, "Completed", "B", "", "", 3],
        [j, "CYBER 261", "Spring", 2026, "Completed", "A-", "", "Unix and Windows Operating Systems", 3],
        [j, "THEOL 220", "Spring", 2026, "Completed", "A-", "", "Foundations of Theology", 3],
        [j, "AMER 202", "Spring", 2026, "Completed", "B", "", "America in the World", 3],
        [j, "CMSCI 254", "Fall", 2026, "In Progress", "", "", "Data Structures and Algorithms", 3],
        [j, "CMSCI 277", "Fall", 2026, "In Progress", "", "", "Computer Systems", 3],
        ["sam.unknown@example.edu", "CMSCI 120", "Fall", 2026, "In Progress", "", "", "", 3]])   # not on the advisee list -> rejected
    return files


# ---------------------------------------------------------------------------- report pages as pictures
def render_report_pages(html: str, images: dict, prefix: str, scale: float = 1.4):
    doc = QTextDocument()
    for n, im in images.items():
        doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl(n), im)
    doc.setHtml(html)
    margin = 14 / 25.4 * 96                                             # same page as report.save_pdf: US Letter, 14 mm margins
    pw, ph = 8.5 * 96 - 2 * margin, 11 * 96 - 2 * margin
    doc.setPageSize(QSizeF(pw, ph))
    for i in range(doc.pageCount()):
        img = QImage(int((pw + 2 * margin) * scale), int((ph + 2 * margin) * scale), QImage.Format.Format_ARGB32)
        img.fill(QColor("white"))
        p = QPainter(img); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(scale, scale); p.translate(margin, margin - i * ph)
        doc.drawContents(p, QRectF(0, i * ph, pw, ph)); p.end()
        img.save(str(IMG / f"{prefix}{i + 1}.png")); print("  saved", f"{prefix}{i + 1}")


# ---------------------------------------------------------------------------- the session, in guide order
def run():
    IMG.mkdir(parents=True, exist_ok=True)
    fresh_database()

    # ---- 1. account + sign in
    login = main.LoginDialog()
    shot(login, "01_login_first_time", (460, 170))
    na = main.NewAdvisorDialog(login)
    na.first.setText("Jane"); na.last.setText("Doe"); na.email.setText("advisor@example.edu")
    shot(na, "02_create_account"); na.close()
    db.add_advisor("Jane", "Doe", "advisor@example.edu")
    login.close()
    login = main.LoginDialog(); login.msg.setStyleSheet("color:#364;"); login.msg.setText("Account created. You can now sign in.")
    login.email.setText("advisor@example.edu")
    shot(login, "03_sign_in", (460, 170)); login.close()

    main.seed_demo()
    SHOW_DIR.mkdir(parents=True, exist_ok=True)
    samples = {k: Path(shutil.copy(p, SHOW_DIR / p.name)) for k, p in make_samples().items()}
    user = db.find_advisor("advisor@example.edu")
    win = main.AdvisorWindow(user); win.resize(W, H); win.show(); pump()
    st = win.students
    shot(win, "04_main_window")

    # ---- 2. advisees: add, search, delete
    d = panels.AddStudentDialog(user, win)
    d.first.setText("Jordan"); d.last.setText("Rivers"); d.email.setText("jordan.rivers@example.edu")
    d.cy.setCurrentIndex(d.cy.findText("2025-2026"))
    for i in range(d.progs.count()):
        if d.progs.item(i).text().split(" - ")[0] in ("CS", "Cyber"):
            d.progs.item(i).setCheckState(Qt.CheckState.Checked)
    shot(d, "05_add_student"); d.close()
    jordan = db.add_student("Jordan", "Rivers", "jordan.rivers@example.edu", d.cy.currentData(), user["advisor_id"], d.program_ids())
    temp = db.add_student("Sam", "Sample", "sam.sample@example.edu", d.cy.currentData(), user["advisor_id"], [])
    st.refresh(); pump()
    for text, name in (("Rivers", "06_search_name"), ("pia@", "07_search_email"), ("Cyber", "08_search_program")):
        st.search.setText(text); shot(win, name)
    st.search.setText(""); st.select_student(temp); pump()
    shot(win, "09a_delete_selected")
    msgbox(win, QMessageBox.Icon.Question, "Please confirm",
           "Delete this student and ALL of their course records and notes?\n"
           "A safety backup is taken first so this can be undone from the Backup tab.",
           QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, "09_delete_confirm")
    st.delete_student(); pump()

    # ---- 3. CSV import: schedule FIRST, then roster / programs, then transcripts
    imp = win.tabs.widget(1); win.tabs.setCurrentIndex(1)
    imp.kind.setCurrentIndex(3); imp.path.setText(str(samples["schedule"])); imp.preview()
    shot(win, "10_import_schedule"); imp.commit()
    imp.kind.setCurrentIndex(1); imp.path.setText(str(samples["roster"])); imp.preview()
    shot(win, "11_import_roster"); imp.commit()
    imp.kind.setCurrentIndex(2); imp.path.setText(str(samples["programs"])); imp.preview()
    shot(win, "12_import_programs"); imp.commit()
    imp.kind.setCurrentIndex(0); imp.add_missing.setChecked(True); imp.path.setText(str(samples["transcript"])); imp.preview()
    shot(win, "13_import_transcript"); imp.commit()
    win._import_done(); pump()

    # Semester Offerings (the imported schedule) and Courses
    win.tabs.setCurrentIndex(4); off = win.offerings; off.refresh()
    r = find_row(off.courses, 0, "CMSCI 120")
    if r >= 0:
        off.courses.selectRow(r)
    shot(win, "14_semester_offerings")
    win.tabs.setCurrentIndex(3); win.courses.search.setText("CMSCI"); shot(win, "15_courses_tab"); win.courses.search.setText("")

    # ---- 4. the student's dashboard
    win.tabs.setCurrentIndex(0); st.refresh(); st.select_student(jordan); pump()
    ws = st.ws
    ws.tabs.setCurrentIndex(0); shot(win, "16_degree_progress")

    # CORE: mark satisfied / clear mark
    core_items = ws.audit.core.items
    target = next((i for i in core_items if i.status == "Remaining" and "anguage" in i.req.name),
                  next(i for i in core_items if i.status == "Remaining"))
    row = next(k for k, i in enumerate(core_items) if i is target)
    ws.core_table.selectRow(row)
    ws.prog_area.verticalScrollBar().setValue(ws.prog_area.verticalScrollBar().maximum()); pump()
    shot(win, "17_core_selected")
    cd = workspace.CoreOverrideDialog(target.req.name, win)
    cd.note.setText("Placement exam waiver - Registrar letter, Nov 2026")
    shot(cd, "18_mark_satisfied_dialog"); cd.close()
    db.set_core_override(jordan, target.req.id, "", "Placement exam waiver - Registrar letter, Nov 2026"); ws.reload(); pump()
    row = next(k for k, i in enumerate(ws.audit.core.items) if i.req.id == target.req.id); ws.core_table.selectRow(row)
    ws.prog_area.verticalScrollBar().setValue(ws.prog_area.verticalScrollBar().maximum()); pump()
    shot(win, "19_core_marked")

    # Programs & Substitutions
    ws.tabs.setCurrentIndex(4); shot(win, "20_programs_tab")
    remaining = sorted({(i.code, i.name) for pa in ws.audit.programs for i in pa.items if i.status == "Remaining" and i.kind == "Core"})
    if remaining:
        pdlg = workspace.PairDialog(remaining, win)
        pdlg.note.setPlainText("Approved by the department chair, Nov 2026")
        shot(pdlg, "21_substitution_dialog"); pdlg.close()

    # Semester Plan
    ws.tabs.setCurrentIndex(1); shot(win, "22_semester_plan")

    # Schedule Editor
    ws.tabs.setCurrentIndex(3); shot(win, "23_schedule_editor")
    cr = workspace.CourseRecordDialog(win)
    cr.course.setCurrentIndex(cr.course.findData(PLANNED)); cr.term.setCurrentText("Spring"); cr.year.setValue(2027)
    cr.status.setCurrentText("Planned")
    shot(cr, "24_add_course_dialog"); cr.close()
    have = {c.code for c in ws.student.courses if c.status in ("Completed", "In Progress")}
    for code in ("CMSCI 474", "CMSCI 453", "CMSCI 485", "CMSCI 349"):
        miss = missing_prereqs(ws.catalog, code, have)
        if miss:
            msgbox(win, QMessageBox.Icon.Question, "Please confirm",
                   f"{code} requires: " + "; ".join(" or ".join(g) for g in miss) + "\n\nPrerequisites not met. Save anyway?",
                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, "25_prereq_warning")
            break
    db.save_student_course(jordan, PLANNED, "Spring", 2027, "Planned", "", False, None); ws.reload(); pump()
    ws.tabs.setCurrentIndex(3); r = find_row(ws.sched, 0, PLANNED)
    if r >= 0:
        ws.sched.selectRow(r)
    shot(win, "26_schedule_editor_planned")

    # Transfer Credit
    ws.tabs.setCurrentIndex(2); shot(win, "27_transfer_before")
    ln = next((x for x in ws.transfer.lines if x.code == "CSC 151"), ws.transfer.lines[0])
    eq = EquivalencyDialog(ln.code, ln.title, ln.credits, ln.grade, ln.suggestions, False, ln.notes, win)
    shot(eq, "28_equivalency_dialog"); eq.close()
    todo = [(x, x.suggestions[0]) for x in ws.transfer.lines if x.state == "unreviewed" and x.suggestions and x.suggestions[0][2] >= 0.90]
    if todo:
        text = "\n".join(f"{x.code}  {x.title}   ->   {s[0]} {s[1]}   ({s[2]:.0%})" for x, s in todo)
        msgbox(win, QMessageBox.Icon.Question, "Please confirm",
               f"Count these transfer courses as the MSMU courses shown?\n\n{text}\n\nCheck the list: it is based on titles only.",
               QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, "29_accept_confident")
    ws.transfer.accept_confident(); pump()
    eng = next((x for x in ws.transfer.lines if x.code == "ENG 101"), None)
    if eng and eng.state == "unreviewed":
        db.set_transfer_equivalency("ENG 101", None, "general education elective"); ws.reload(); pump()
    ws.tabs.setCurrentIndex(2); shot(win, "30_transfer_after")
    ws.tabs.setCurrentIndex(0); ws.prog_area.verticalScrollBar().setValue(0); shot(win, "31_degree_after_transfer")

    # Graduation & What-If
    ws.tabs.setCurrentIndex(5); sc = ws.tabs.widget(5); sc.verticalScrollBar().setValue(0); shot(win, "32_graduation")
    wi = ws.whatif
    for i in range(wi.prog_list.count()):
        if wi.prog_list.item(i).text().startswith("Math-M "):
            wi.prog_list.item(i).setCheckState(Qt.CheckState.Checked)
    wi.run(); pump()
    sc.verticalScrollBar().setValue(sc.verticalScrollBar().maximum()); pump(); shot(win, "33_what_if")
    wi.reset(); sc.verticalScrollBar().setValue(0)

    # ---- 5. advising report
    ws.tabs.setCurrentIndex(0)
    rd = report.ReportDialog(ws.row, ws.student, ws.catalog, ws.audit, ws.proj, ws.rows,
                             f"{user['first_name']} {user['last_name']}", ws.transfer.lines, win)
    rd.notes.setPlainText("Register on your assigned date. Take the courses ticked below in Spring.\n"
                          "If a section is full, bring this sheet to the Registrar. Next meeting: early April.")
    shot(rd, "34_report_dialog", (600, 640))
    html, images = rd.html(), rd.images()
    render_report_pages(html, images, "35_report_page")
    report.save_pdf(html, SAMPLES / "Sample_Advising_Report.pdf", "Advising summary - Jordan Rivers", images)
    rd.close()

    # ---- 6. catalog & administration tabs
    win.tabs.setCurrentIndex(5); win.transfers.refresh(); win.transfers.table.selectRow(0); shot(win, "40_transfer_equivalencies")
    win.tabs.setCurrentIndex(6); core = win.core; core.refresh(); core.table.selectRow(0); shot(win, "41_core_curriculum")
    rid = catalog_tabs.selected_id(core.table)
    if rid:
        cdl = catalog_tabs.CoreDialog(core._rows[rid], win); shot(cdl, "42_core_edit_dialog"); cdl.close()
    win.tabs.setCurrentIndex(7); pr = win.programs; pr.refresh()
    r = find_row(pr.table, 0, "MUSC-M")
    pr.table.selectRow(max(r, 0)); shot(win, "43_majors_minors")
    pid = catalog_tabs.selected_id(pr.table)
    if pid:
        pdl = catalog_tabs.ProgramDialog(pr.year.currentData(), pr._rows[pid], win); shot(pdl, "44_program_dialog"); pdl.close()
    win.tabs.setCurrentIndex(8); win.prereq.search.setText("CMSCI"); shot(win, "45_prerequisites")
    backup.make_backup("manual", "requested by advisor")
    win.tabs.setCurrentIndex(9); win.backups.refresh(); win.backups.table.selectRow(0); shot(win, "46_backup")
    p = win.backups._sel()
    if p:
        dd = backup.verify(p)
        msgbox(win, QMessageBox.Icon.Information, "Done",
               f"OK - checksum matches. Contains {dd['counts'].get('students', 0)} students, {dd['counts'].get('student_courses', 0)} course records.",
               QMessageBox.StandardButton.Ok, "47_verify_ok")
        msgbox(win, QMessageBox.Icon.Question, "Please confirm",
               f"Replace ALL current data with the backup\n{p.name}?\n\nA safety backup of the current data is taken first, and the restore is "
               "all-or-nothing (if anything fails, nothing changes).",
               QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, "48_restore_confirm")

    # J1 PDF tab: reuse the existing (fictional) README screenshot
    src = REPO / "img" / "pdf_import.png"
    if src.exists():
        shutil.copy(src, IMG / "13a_pdf_import.png"); print("  copied 13a_pdf_import")
    win.close()
    print("done:", IMG)


if __name__ == "__main__":
    run()
