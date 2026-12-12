"""User manual (PDF) for the CPU Scheduling Simulator, built with ReportLab.

The text lives in this module; screenshots are passed in (docs/build_manual.py captures
them from the running app). Run ``venv\\Scripts\\python.exe docs\\build_manual.py`` to rebuild
docs/User_Manual.pdf after changing the app.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph, Preformatted, Spacer, Table,
                                TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

from reports import branding, fonts

TITLE ="CPU Scheduling Simulator"
ACCENT = colors.HexColor("#1b64be")
INK = colors.HexColor("#191919")
MUTED = colors.HexColor("#5b6170")
CONTENT_WIDTH = A4[0] - 4.2 * cm


# --------------------------------------------------------------------------- text helpers
def _markup(text: str) -> str:
    """Escape user-visible text, then apply **bold** and `code` markers."""
    text = escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return re.sub(r"`(.+?)`", rf'<font face="{fonts.MONO}" size="8.5">\1</font>', text)


class _Styles:
    def __init__(self):
        base = dict(fontName=fonts.REGULAR, textColor=INK)
        self.body = ParagraphStyle("Body", fontSize=10, leading=14.5, spaceAfter=6, **base)
        self.bullet = ParagraphStyle("Bullet", parent=self.body, leftIndent=14, bulletIndent=3,
                                     spaceAfter=3)
        self.small = ParagraphStyle("Small", parent=self.body, fontSize=8.5, leading=11.5,
                                    textColor=MUTED)
        self.caption = ParagraphStyle("Caption", parent=self.small, fontName=fonts.ITALIC,
                                      alignment=TA_CENTER, spaceBefore=3, spaceAfter=12)
        # keepWithNext: a heading never ends a page without the text or figure below it
        self.h1 = ParagraphStyle("H1", fontName=fonts.BOLD, fontSize=19, leading=24,
                                 textColor=colors.HexColor("#0f2a4f"), spaceBefore=4,
                                 spaceAfter=10, keepWithNext=1)
        self.h2 = ParagraphStyle("H2", fontName=fonts.BOLD, fontSize=13, leading=17,
                                 textColor=ACCENT, spaceBefore=12, spaceAfter=6, keepWithNext=1)
        self.h3 = ParagraphStyle("H3", fontName=fonts.BOLD, fontSize=10.5, leading=14,
                                 textColor=INK, spaceBefore=8, spaceAfter=3, keepWithNext=1)
        self.cell = ParagraphStyle("Cell", fontName=fonts.REGULAR, fontSize=8.8, leading=11.5,
                                   textColor=INK)
        self.cell_head = ParagraphStyle("CellHead", parent=self.cell, fontName=fonts.BOLD,
                                        textColor=colors.HexColor("#1b3d6d"))
        self.toc = [ParagraphStyle("TOC1", fontName=fonts.BOLD, fontSize=10.5, leading=14,
                                   leftIndent=0, spaceBefore=3),
                    ParagraphStyle("TOC2", fontName=fonts.REGULAR, fontSize=9.3, leading=12.2,
                                   leftIndent=16, textColor=MUTED)]


class _Manual:
    """Small builder that turns calls into ReportLab flowables."""

    def __init__(self, images: dict[str, Path]):
        self.s = _Styles()
        self.images = images
        self.story: list = []

    def h1(self, text: str) -> None:
        self.story.append(Paragraph(_markup(text), self.s.h1))

    def h2(self, text: str) -> None:
        self.story.append(Paragraph(_markup(text), self.s.h2))

    def h3(self, text: str) -> None:
        self.story.append(Paragraph(_markup(text), self.s.h3))

    def p(self, text: str, style=None) -> None:
        self.story.append(Paragraph(_markup(text), style or self.s.body))

    def small(self, text: str) -> None:
        self.p(text, self.s.small)

    def bullets(self, items: list[str]) -> None:
        for item in items:
            self.story.append(Paragraph(_markup(item), self.s.bullet, bulletText="•"))

    def steps(self, items: list[str]) -> None:
        for number, item in enumerate(items, start=1):
            self.story.append(Paragraph(_markup(item), self.s.bullet, bulletText=f"{number}."))

    def table(self, rows: list[list[str]], widths: list[float], header: bool = True) -> None:
        data = [[Paragraph(_markup(str(c)), self.s.cell_head if header and r == 0
                           else self.s.cell) for c in row] for r, row in enumerate(rows)]
        table = Table(data, colWidths=[w * cm for w in widths], repeatRows=1 if header else 0)
        style = [("VALIGN", (0, 0), (-1, -1), "TOP"),
                 ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                 ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#d9dde3"))]
        if header:
            style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef3fb")))
        table.setStyle(TableStyle(style))
        # small tables stay on one page; long ones may split (header row repeats)
        self.story.append(KeepTogether([table]) if len(rows) <= 9 else table)
        self.story.append(Spacer(1, 8))

    def figure(self, key: str, caption: str, width_cm: float = 14.6) -> None:
        path = self.images.get(key)
        if path is None or not Path(path).exists():
            return
        image = Image(str(path))
        ratio = image.imageHeight / image.imageWidth
        width = min(width_cm * cm, CONTENT_WIDTH)
        image.drawWidth, image.drawHeight = width, width * ratio
        self.story.append(KeepTogether([image, Paragraph(_markup(caption), self.s.caption)]))

    def code(self, lines: list[str]) -> None:
        style = ParagraphStyle("Code", fontName=fonts.MONO, fontSize=8.5, leading=12,
                               backColor=colors.HexColor("#f3f5f8"), borderPadding=6,
                               leftIndent=6, spaceBefore=4, spaceAfter=10)
        self.story.append(Preformatted("\n".join(lines), style))

    def note(self, text: str) -> None:
        box = Table([[Paragraph(_markup(text), self.s.body)]], colWidths=[CONTENT_WIDTH])
        box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eef3fb")),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 10),
                                 ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                                 ("TOPPADDING", (0, 0), (-1, -1), 7),
                                 ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        self.story.append(box)
        self.story.append(Spacer(1, 8))

    def page_break(self) -> None:
        self.story.append(PageBreak())


class _ManualDoc(BaseDocTemplate):
    """Cover page without footer, then numbered pages; headings feed the contents list."""

    def __init__(self, path: str, generated: date):
        super().__init__(path, pagesize=A4, leftMargin=2.1 * cm, rightMargin=2.1 * cm,
                         topMargin=2 * cm, bottomMargin=2 * cm, title=f"{TITLE} — User Manual",
                         author=TITLE, subject="User manual")
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="main")
        self.generated = generated
        self.addPageTemplates([PageTemplate("cover", [frame]),
                               PageTemplate("body", [frame], onPage=self._footer)])
        self._heading_number = 0

    def beforeDocument(self) -> None:  # noqa: N802 (ReportLab naming)
        self._heading_number = 0  # multiBuild lays out several times; keys must repeat exactly

    def _footer(self, canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont(fonts.REGULAR, 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(self.leftMargin, 1.2 * cm, f"{TITLE} — User Manual")
        canvas.drawRightString(A4[0] - self.rightMargin, 1.2 * cm, f"Page {doc.page}")
        canvas.restoreState()

    def afterFlowable(self, flowable) -> None:  # noqa: N802 (ReportLab naming)
        if isinstance(flowable, Paragraph) and flowable.style.name in ("H1", "H2"):
            level = 0 if flowable.style.name == "H1" else 1
            text = flowable.getPlainText()
            self._heading_number += 1
            key = f"h{self._heading_number}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=level, closed=level > 0)
            self.notify("TOCEntry", (level, text, self.page, key))


# --------------------------------------------------------------------------- content
def _cover(m: _Manual, generated: date) -> None:
    logo = branding.logo_image(3.2 * cm)
    if logo is not None:
        logo.hAlign = "LEFT"
        m.story.append(Spacer(1, 1.2 * cm))
        m.story.append(logo)
        m.story.append(Spacer(1, 0.6 * cm))
    else:
        m.story.append(Spacer(1, 3.2 * cm))
    m.story.append(Paragraph(TITLE, ParagraphStyle("CoverTitle", fontName=fonts.BOLD,
                                                   fontSize=30, leading=36, textColor=ACCENT)))
    m.story.append(Paragraph("User Manual", ParagraphStyle("CoverSub", fontName=fonts.REGULAR,
                                                           fontSize=18, leading=24,
                                                           textColor=INK, spaceBefore=6)))
    m.story.append(Spacer(1, 10))
    m.p("An interactive desktop simulator for learning how an operating system's short-term "
        "scheduler decides which ready process runs on the CPU — with seven scheduling "
        "algorithms, an animated Gantt chart, performance and fairness metrics, comparisons "
        "and reports.")
    m.small(f"Generated on {generated:%d %B %Y}")
    m.story.append(Spacer(1, 0.8 * cm))
    m.figure("dashboard", "The Dashboard after signing in.", 16.5)
    m.story.append(NextPageTemplate("body"))
    m.page_break()


def _contents(m: _Manual) -> None:
    m.story.append(Paragraph("Contents", m.s.h1.clone("ContentsTitle")))
    toc = TableOfContents()
    toc.levelStyles = m.s.toc
    toc.tableStyle = TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0),
                                 ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                 ("TOPPADDING", (0, 0), (-1, -1), 0),
                                 ("BOTTOMPADDING", (0, 0), (-1, -1), 1)])
    toc.dotsMinLevel = 0
    m.story.append(toc)
    m.page_break()


def _introduction(m: _Manual) -> None:
    m.h1("1. Introduction")
    m.p("When several processes are ready to run, the operating system must decide which one "
        "gets the CPU next. The CPU Scheduling Simulator lets you define a set of processes, "
        "run a scheduling algorithm on them and see exactly what happens: an interactive Gantt "
        "chart, a step-by-step replay of process states and the ready queue, and the standard "
        "performance metrics. You can compare all seven algorithms on the same workload, keep "
        "a private history of your runs and export reports.")
    m.h2("What you can do")
    m.bullets([
        "Create processes by hand, load sample datasets, generate random workloads or import "
        "CSV files.",
        "Run **First Come First Serve (FCFS)**, **Shortest Job First (SJF)**, **Shortest "
        "Remaining Time First (SRTF)**, **Round Robin (RR)**, **Priority** scheduling "
        "(non-preemptive and preemptive) and a **Multilevel Feedback Queue (MLFQ)** with 2–4 "
        "levels and an optional priority boost.",
        "Model context-switch overhead and compare results with and without it.",
        "Turn on **aging** for priority scheduling and see how it limits starvation; every run "
        "reports **fairness** measures and flags processes that waited unusually long.",
        "Sweep the Round Robin **time quantum** to see the trade-off between response time "
        "and context switches.",
        "Replay any schedule one time unit or one event at a time.",
        "Analyse waiting, turnaround and response time, CPU utilisation, throughput and "
        "context switches, and compare all algorithms in the Algorithm Battle.",
        "Save runs to your account, reopen and compare them later, and export PDF or CSV.",
    ])
    m.note("**Educational simulation.** The simulator models scheduling on one simulated CPU. "
           "It does not read, control or change the Windows scheduler or any real program. The "
           "only real measurements in the app are the clearly labelled host CPU and memory "
           "readings on the Dashboard.")


def _installation(m: _Manual) -> None:
    m.h1("2. Installation and starting the app")
    m.h2("Requirements")
    m.bullets(["Windows 10 or 11.", "Python 3.12 or newer (python.org).",
               "About 500 MB of free disk space for the virtual environment.",
               "An internet connection only for installing packages and for the optional "
               "Google sign-in."])
    m.h2("One-time setup")
    m.p("Open a terminal (PowerShell or Command Prompt) in the project folder and run:")
    m.table([["Command", "What it does"],
             ["`python -m venv venv`", "Creates a private Python environment in the folder "
                                       "`venv` (no administrator rights needed)."],
             ["`venv\\Scripts\\python.exe -m pip install -r requirements.txt`",
              "Installs PySide6, Matplotlib, ReportLab, psutil, google-auth and the other "
              "libraries into that environment."]], [7.6, 9.2])
    m.h2("Starting the simulator")
    m.p("Double-click **run.bat** in the project folder, or run `venv\\Scripts\\python.exe "
        "main.py` in a terminal. The sign-in screen appears after about a second. If you "
        "chose “Remember me” last time, you are signed in straight away.")
    m.h2("Files the app creates")
    m.table([["File", "Contents"],
             ["`cpu_scheduler.db`", "Accounts and every account's saved simulations (SQLite)."],
             ["`settings.json`", "Preferences used on the sign-in screen and by guests."],
             ["`session.json`", "The “Remember me” sign-in (removed when you sign out)."],
             ["`config\\google_oauth_client.json`", "Added by you to enable Google sign-in."],
             ["`cpu_scheduler.pre-accounts-…db` / `.corrupt-…db`",
              "Backups kept when an older database is upgraded or a damaged one is replaced."]],
            [6.4, 10.4])


def _accounts(m: _Manual) -> None:
    m.h1("3. Accounts and signing in")
    m.p("Every person who uses the simulator on a computer can have their own **local "
        "account**. An account keeps a private history of simulation runs and its own "
        "preferences (theme, algorithm parameters, Gantt options, tour choice). Accounts are "
        "stored only in `cpu_scheduler.db` on this computer — nothing is sent over the "
        "internet.")
    m.figure("signin", "The sign-in screen.")
    m.h2("Creating an account")
    m.steps(["On the sign-in screen click **Create an account**.",
             "Enter your **name**, **e-mail address** and a **password** of at least 8 "
             "characters, then type the password again to confirm it.",
             "Tick **Remember me on this computer** only on your own computer.",
             "Click **Create Account**. Problems are explained in red under the form and the "
             "field at fault is outlined.",
             "Save the **recovery code** that appears (see below), tick “I have saved my "
             "recovery code”, then click **Continue**."])
    m.figure("recovery", "The one-time recovery code shown after creating an account.", 15)
    m.h2("Signing in")
    m.p("Enter your e-mail address and password and click **Sign In** (or press Enter). For "
        "security the message is the same whether the e-mail or the password is wrong. After "
        "**five wrong passwords** the account is locked for **five minutes**.")
    m.p("**Remember me on this computer** keeps you signed in for 30 days. The app stores a "
        "random token for this; the database only keeps its fingerprint (SHA-256). Leave it "
        "unticked on shared or lab computers.")
    m.h2("Forgot your password?")
    m.p("Click **Forgot password?**, enter your e-mail address, your **recovery code**, and a "
        "new password twice, then click **Reset Password**. You immediately receive a **new** "
        "recovery code — the old one can be used only once. All remembered sign-ins of the "
        "account are ended. Without the recovery code a password cannot be recovered, because "
        "passwords are never stored (only a salted scrypt hash is kept).")
    m.h2("Continue with Google (optional)")
    m.p("If Google sign-in has been set up on this computer (see `docs\\GOOGLE_SIGN_IN_SETUP.md`), "
        "click **Continue with Google**. Your web browser opens Google's own sign-in page; "
        "sign in there and return to the simulator. The app never sees your Google password; "
        "it receives only your name, e-mail address and profile picture address.")
    m.bullets(["**First time:** an account is created from your Google name and e-mail.",
               "**E-mail already used by a local account:** the app asks for that account's "
               "password once to link the two. Accounts are never merged silently.",
               "**Returning:** you are signed straight in.",
               "Use **Open the page again** if you closed the browser tab, or **Cancel** to "
               "stop. Sign-in times out after three minutes.",
               "Until the setup file is present the button is disabled and a note explains why."])
    m.h2("Using the app as a guest")
    m.p("**Continue as Guest** gives you every feature, but nothing is saved: the Save button "
        "is disabled, the History page shows a reminder and guest preferences are kept in "
        "`settings.json`. Choose **Sign In** in the sidebar at any time; guest work is cleared "
        "after confirmation.")
    m.h2("Signing out and changing your password")
    m.bullets(["**Sign out:** click the sign-out icon in the account box at the bottom of the "
               "sidebar, or Settings → Account → **Sign Out**. The current workload is cleared; "
               "saved runs stay in your history.",
               "**Change password:** Settings → Account → **Change Password…**. Accounts that "
               "only use Google can **Set a Password…** to also sign in with e-mail.",
               "**Simulations from before accounts:** if you upgrade from an older version, the "
               "first person to sign in is asked whether to import the old runs (a backup of the "
               "old database is kept)."])


def _tour(m: _Manual) -> None:
    m.h1("4. The guided tour")
    m.p("The first time you enter the app (and as a guest) a welcome window offers a short "
        "tour:")
    m.bullets(["**Start Tour** — thirteen steps that highlight the real controls, including fairness, the MLFQ and aging settings and the quantum sweep.",
               "**Not Now** — the tour is offered again the next time you start the app.",
               "**Don't Show Again** — the choice is saved for your account (or for guests)."])
    m.figure("tour", "A tour step: the highlighted control and its explanation.")
    m.p("During the tour the rest of the window is dimmed. Use **Next** / **Back** (or the → "
        "and ← keys, Enter for Next), **Skip tour** or **Esc** to close it. Some steps offer "
        "**Load the sample for me** and **Run it for me**, so you can see real results without "
        "typing anything. The tour adapts when you resize the window or change the theme. "
        "Replay it any time from **Settings → Help → Replay the Tour** or the **About** page.")


def _walkthrough(m: _Manual) -> None:
    m.h1("5. Your first simulation")
    m.steps(["Open **Process Manager**, choose “Classic textbook (4 processes)” and click "
             "**Load Sample**.",
             "Open **Scheduling Algorithms** and click the **Round Robin** card. Set the time "
             "quantum to 2.",
             "Click **Run Simulation**. The Simulation page opens with the Gantt chart and the "
             "run is saved to your history.",
             "Press **Reset** and then **Play**, or step with **Next**. Watch the ready "
             "queue, the CPU card and the process states change.",
             "Open **Performance Analysis** to see the metrics and per-process charts.",
             "Open **Algorithm Battle** and click **Run Battle** to compare all seven algorithms "
             "on the same processes.",
             "On the Simulation page choose **Export → PDF report…** to save a report."])
    m.note("Check your results: for this sample, Round Robin with quantum 2 gives an average "
           "waiting time of **9.75**, an average response time of **2.00** and **11** context "
           "switches (worked out by hand in section 7).")


def _pages(m: _Manual) -> None:
    m.h1("6. The pages in detail")
    m.p("The sidebar on the left lists all pages. The account box and the light/dark switch "
        "sit at the bottom. Pages scroll vertically; at the smallest window size (960 × 560) "
        "tiles and buttons rearrange themselves so nothing is cut off.")

    m.h2("Messages and confirmations")
    m.p("Questions and messages open inside the app window: the page behind is dimmed and "
        "cannot be clicked until you answer.")
    m.bullets(["**Enter** presses the highlighted button and **Esc** cancels. For actions that "
               "remove something (delete, clear, reset, sign out) the highlighted button is "
               "**Cancel**, so pressing Enter by accident never deletes anything.",
               "**Tab** moves between the dialog's own buttons and fields only.",
               "Short notices appear at the bottom of the window for a few seconds: a check "
               "mark when something was done, an **i** for a hint and a warning triangle when "
               "something went wrong (for example, a run could not be saved).",
               "Choosing files to import or export uses the standard Windows file window."])

    m.h2("Dashboard")
    m.p("The Dashboard greets you by name and summarises your work: number of processes, the "
        "selected algorithm, the latest average waiting and turnaround time, CPU utilisation "
        "and the number of saved runs.")
    m.bullets(["**CPU Performance — recent runs:** average waiting and turnaround time of your "
               "last 10 saved runs.",
               "**Quick Actions:** Create New Simulation, Manage Processes, Compare Algorithms, "
               "Load Sample Dataset.",
               "**Host System (live):** real CPU and memory use of this computer (psutil). It "
               "is not part of the simulation.",
               "**Process Distribution:** the burst time of each process (a histogram above 20 "
               "processes).",
               "**Recent Simulation History:** your latest runs; double-click one to open it."])

    m.h2("Process Manager")
    m.figure("processes", "Process Manager with the classic sample loaded.")
    m.p("Define the workload here. The header offers a **sample dataset** list with **Load "
        "Sample**, **Random…**, **Import CSV** and **Export CSV**.")
    m.table([["Field", "Rule"],
             ["Process ID", "Required, unique (case-insensitive), at most 20 characters, no "
                            "commas, semicolons, < > or line breaks. A free ID is suggested."],
             ["Name", "Optional, at most 40 characters."],
             ["Arrival Time", "Whole number ≥ 0 (up to 10,000,000)."],
             ["Burst Time", "Whole number > 0 (up to 10,000,000)."],
             ["Priority", "Whole number (may be negative); empty means 0."]], [3.4, 13.4])
    m.bullets(["Press **Add Process** (or Enter). Errors are listed in red and the fields at "
               "fault are outlined.",
               "Click a row to load it into the form, change values and press **Update "
               "Process**; **Cancel Edit** leaves editing.",
               "Search by ID or name; click a column header to sort (P2 sorts before P10).",
               "Select rows and press **Delete**, or **Clear All**. At most 500 processes.",
               "After a run, the result columns (completion, turnaround, waiting, response) "
               "fill in for the current workload."])
    m.figure("random", "The Random Process Generator.", 15)
    m.p("**Random…** opens a generator: choose the number of processes (1–100), the maximum "
        "arrival time and the burst and priority ranges. The preview updates immediately; "
        "**Regenerate** draws a new set and **Use These Processes** replaces the workload "
        "(after confirmation). The first process always arrives at t = 0.")

    m.h2("Scheduling Algorithms")
    m.figure("algorithms", "Algorithm cards, parameters and context-switch overhead.")
    m.p("Click a card to select an algorithm. Each card shows whether it is preemptive, its "
        "tie-breaking rule, strengths and weaknesses.")
    m.bullets(["**Time quantum (Round Robin):** 1 to 10,000 time units.",
               "**Priority interpretation:** “Smaller number = higher priority” or “Larger "
               "number = higher priority”.",
               "**Context-switch overhead:** tick “Enable context-switch overhead” and set the "
               "cost (0–1000 units). It is a simulation parameter, not a measurement of "
               "Windows.",
               "**Compare With / Without Overhead** shows how the overhead changes every metric "
               "for the selected algorithm.",
               "**Run Simulation** runs the selected algorithm and opens the Simulation page.",
               "Round Robin runs are limited to 20,000 time slices; if a workload needs more, "
               "the message names the smallest quantum that works."])
    m.h3("Multilevel feedback queue (MLFQ)")
    m.figure("mlfq_settings", "MLFQ settings next to aging and the starvation threshold.")
    m.bullets(["**Queue levels:** 2 to 4. Q0 has the highest priority.",
               "**Q0 … Q3 quantum:** how long a process may run at that level before it moves "
               "down. The last level can be **FCFS** (set it to 0) or round robin.",
               "**Priority boost every … units:** every so often all waiting processes move "
               "back to Q0, so long jobs cannot starve. **Off** turns it off.",
               "Adding a level keeps your quanta; the new level gets twice the quantum of the "
               "one above it."])
    m.h3("Aging and starvation")
    m.bullets(["**Aging: +1 priority every … units waited** applies to both priority "
               "algorithms, also in the Battle. **Off** turns it off.",
               "**Flag processes that wait longer than …** sets the starvation threshold. "
               "**Auto** uses twice the average waiting time; when several runs are compared, "
               "one threshold computed from all of them is used for every run.",
               "**Compare With / Without Aging** runs the selected priority algorithm (or "
               "Priority (Preemptive) when another algorithm is selected) twice and shows "
               "average and worst-case waits, fairness, and which processes waited longer than "
               "the threshold, with a chart of every process's waiting time."])
    m.figure("aging", "Aging on the starvation demo: P1's wait drops from 14 to 8 units.")
    m.p("Aging limits how long a low-priority process can wait, but the urgent processes may "
        "then wait a little longer. That is why the average waiting time and Jain's index can "
        "get worse while the longest wait gets better — a trade-off worth discussing.")
    m.h3("Round Robin: choosing the time quantum")
    m.figure("sweep", "Quantum sweep on the classic sample, with the knee and the 80 % rule.")
    m.p("**Run Quantum Sweep** runs Round Robin on the current processes for every quantum "
        "from 1 up to the longest burst (from there on Round Robin is identical to FCFS; very "
        "large workloads use up to 40 evenly spread values). The top chart shows average "
        "waiting, turnaround and response time, the bottom chart the number of context "
        "switches. Dashed line: the **knee**, where a larger quantum stops saving many "
        "switches; dash-dot line: the textbook **80 % rule** (80 % of bursts fit in one "
        "quantum); dotted line: your current quantum. **Use q = …** applies either value.")

    m.h2("Simulation")
    m.figure("simulation", "Simulation page: Gantt chart and playback at t = 9.")
    m.p("The header lets you pick an algorithm and **Run** it, **Save to History** (shows "
        "“Saved #n” once saved) and **Export** the run.")
    m.h3("Gantt chart")
    m.bullets(["The top row is the **CPU**: coloured bars are processes, hatched blocks are "
               "**idle** time, crossed blocks are **context switches**.",
               "Rows below show each process (up to 40 processes): a thin line while it waits "
               "in the ready queue, a bar while it runs, a tick at its arrival.",
               "Scroll the mouse wheel to zoom, drag to pan, hover for details. Toolbar: zoom "
               "in/out, reset, **Time labels**, **Process rows**, **Export** (PNG, SVG or PDF)."])
    m.h3("Playback")
    m.bullets(["**Reset**, **Previous**, **Play / Pause / Resume**, **Next** and **End**.",
               "**Step:** one time unit, or jump to the next event (arrival, dispatch, "
               "preemption, completion, switch).",
               "**Speed:** 0.5× to 16×. The slider and the large “t = …” show the current time.",
               "The not-yet-executed part of the chart is faded and a cursor marks “now”.",
               "Below: the **CPU** card (running process and its remaining time, idle or "
               "context switch), the **ready queue** in the order the algorithm would pick, "
               "completed and not-yet-arrived processes, a **process state** table (New, Ready, "
               "Running, Completed) with progress bars, and a log of **state transitions**.",
               "**MLFQ runs:** one queue row per level (Q0 · q=2, Q1 · q=4, …), a **Level** "
               "column, and log lines such as “P2 used its full Q0 quantum (2) → moved down to "
               "Q1” and “Priority boost: …”. Hover over a Gantt bar to see the level it ran in.",
               "**Priority runs:** a **Priority** column; with aging it shows the current "
               "(aged) priority and the log lists every aging step.",
               "**Results:** the six main metrics, a verification line confirming that the "
               "schedule is consistent, and a fairness line naming any process that waited "
               "longer than the starvation threshold. Such processes are marked ⚠ with a thick "
               "line in the Gantt chart."])
    m.figure("mlfq_simulation", "Playback of an MLFQ run: one queue row per level.")

    m.h2("Performance Analysis")
    m.figure("analysis", "Performance Analysis of a Round Robin run.")
    m.p("Choose the **current** run or any saved run from the list. Eight tiles show the "
        "metrics with their formulas; charts show each process's turnaround split into "
        "execution and waiting, response times and how total time divides into busy, "
        "context-switch and idle time. The **Fairness and starvation** section shows the "
        "longest wait, the spread of waiting times, the average normalized turnaround (TAT ÷ "
        "burst) and Jain's fairness index, and says which processes waited longer than the "
        "threshold. A per-process table (with TAT ÷ BT and ⚠ on long waits) and automatically "
        "generated observations follow. **Export** works as on the Simulation page.")
    m.figure("fairness", "Fairness and starvation for FCFS on the classic sample.")

    m.h2("Algorithm Battle")
    m.figure("battle", "All seven algorithms on the same workload.")
    m.p("**Run Battle** runs all seven algorithms with the same processes and settings (listed "
        "in the banner; it warns when they changed since the last battle). The table marks the "
        "best value of each metric with ★ (ties are all marked). Double-click a row to open "
        "that schedule. One small chart per metric follows. A second table and chart compare "
        "**fairness** (longest wait, spread, normalized turnaround, Jain's index) and count "
        "the processes above one shared starvation threshold. With aging on, the priority "
        "algorithms are labelled “with aging”. **Export CSV** saves both sets of measures. No "
        "algorithm wins every metric — the notes explain the trade-offs.")

    m.h2("Simulation History")
    m.figure("history", "Comparing three saved runs.")
    m.bullets(["Your saved runs, newest first. Other accounts' runs are never shown.",
               "**Open** (or double-click) loads a run into the Simulation page.",
               "Select 2–8 runs (Ctrl/Shift-click) and **Compare Selected** for a table and "
               "charts; the best values are highlighted.",
               "**Delete** removes the selected runs; **Clear My History** removes all of "
               "yours. Both ask for confirmation and cannot be undone."])

    m.h2("Settings")
    m.figure("settings", "Settings: account, appearance, behaviour, help and data.")
    m.bullets(["**Account:** name, e-mail, sign-in method, Change Password…, Sign Out.",
               "**Appearance:** dark or light theme (also the switch at the bottom of the "
               "sidebar). Changing theme takes a moment while every page is restyled.",
               "**Simulation behaviour:** automatically save every run, show segment time "
               "labels and per-process rows on new Gantt charts.",
               "**Help:** Replay the Tour and open this User Manual.",
               "**Data:** where the database and settings live, how many runs you have saved, "
               "**Delete My History** and **Reset Settings to Defaults**."])
    m.h2("About")
    m.p("A summary of the application, the OS concepts it demonstrates, the scheduling "
        "conventions, the metric formulas and the technology used, with buttons to replay the "
        "tour and open this manual.")


def _results(m: _Manual) -> None:
    m.h1("7. Understanding the results")
    m.h2("Metrics and formulas")
    m.p("For each process (AT = arrival time, BT = burst time, CT = completion time):")
    m.table([["Metric", "Formula", "Meaning"],
             ["Turnaround time", "TAT = CT − AT", "Time from arrival to completion."],
             ["Waiting time", "WT = TAT − BT", "Time spent ready but not running."],
             ["Response time", "RT = first start − AT", "Delay until the first time on the CPU."]],
            [3.4, 4.2, 9.2])
    m.table([["Overall metric", "Formula"],
             ["Average WT / TAT / RT", "Sum over all processes ÷ number of processes"],
             ["Total time", "Completion time of the last process (the timeline starts at 0)"],
             ["Busy time", "Time spent executing processes (the sum of all bursts)"],
             ["Idle time", "Time with no process ready to run"],
             ["Overhead time", "Context switches × switch cost"],
             ["CPU utilisation", "Busy time ÷ total time × 100 %"],
             ["Throughput", "Number of processes ÷ total time"]], [4.6, 12.2])
    m.p("Busy + idle + overhead time always equals the total time.")
    m.h2("Fairness and starvation measures")
    m.table([["Measure", "Formula", "Meaning"],
             ["Longest wait", "max WT", "How long the worst-off process waited."],
             ["Waiting-time spread", "standard deviation of WT", "0 = everyone waited equally."],
             ["Normalized turnaround", "TAT ÷ BT", "1 = never waited; 3 = stayed three times "
                                                  "as long as its burst."],
             ["Jain's fairness index", "(Σx)² ÷ (n · Σx²), x = BT ÷ TAT",
              "1 = every process slowed down by the same factor; 1/n = one process got all "
              "the benefit."],
             ["Possible starvation", "WT > threshold", "Threshold: your value, or twice the "
                                                       "average waiting time (Auto)."]],
            [3.6, 5.0, 8.2])
    m.h2("Scheduling conventions")
    m.bullets(["Times are whole time units; the timeline starts at t = 0.",
               "**Ties** are broken by the algorithm's key (burst, remaining time or priority), "
               "then by earlier **arrival**, then by **natural process ID** (P2 before P10).",
               "**Preemption** happens only when a newcomer is strictly better; on a tie the "
               "running process keeps the CPU.",
               "**Round Robin:** a process that arrives at the instant a quantum expires joins "
               "the ready queue **before** the preempted process. If no other process is "
               "ready, the running process simply continues.",
               "A **context switch** is counted when the dispatcher loads a process different "
               "from the one on the CPU. The first dispatch and dispatches after idle time are "
               "not switches.",
               "With overhead enabled, each switch inserts its cost before the incoming "
               "process. The decision is taken when the switch starts; preemptive algorithms "
               "re-check arrivals as soon as it ends."])
    m.h2("Multilevel feedback queue rules")
    m.bullets(["A new process joins the back of **Q0**. The CPU always runs the front process "
               "of the highest non-empty level; inside a level the order is first come, first "
               "served.",
               "A process may use its level's quantum in total (time is added up across "
               "interruptions). When it has used all of it, it moves to the back of the next "
               "lower level with a fresh quantum; on the last level it goes to the back of the "
               "same level (round robin) unless that level is FCFS.",
               "A process running below Q0 is **preempted** as soon as a process enters a higher "
               "level. It keeps its level and the rest of its quantum and waits at the **front** "
               "of its level.",
               "**Priority boost** (every S units): every process below Q0 moves to the back of "
               "Q0 with a fresh quantum, Q1 first, then Q2 … Processes already in Q0 are not "
               "affected.",
               "At the same instant: arrivals are queued first, then the process that just ran "
               "is put back, then the boost is applied. With switch overhead, arrivals and "
               "boosts during a switch take effect when it ends."])
    m.h2("Aging rule")
    m.bullets(["Effective priority = base priority improved by one step for every k units the "
               "process has waited so far (waiting = time in the system minus time on the "
               "CPU, including dispatcher overhead).",
               "A priority never passes the most urgent priority in the workload, and a running "
               "process does not age.",
               "Priority (Preemptive): a waiting process whose effective priority becomes "
               "strictly better than the running one preempts it at that moment."])
    m.p("Example (smaller number = higher priority, k = 3): P1 (arrival 0, burst 2, priority "
        "1), P2 (0, 14, 2), P3 (0, 4, 5). P1 runs 0–2 and P2 starts at 2. P3 waits, reaching "
        "priority 4, 3, 2 and 1 at t = 3, 6, 9 and 12. At 12 it is better than P2 (2) and "
        "preempts it: P3 runs 12–16, then P2 16–20. Without aging P3 would wait until 16.")
    m.h2("Worked example")
    m.p("The “Classic textbook” sample: P1 (arrival 0, burst 5, priority 2), P2 (1, 3, 1), "
        "P3 (2, 8, 4), P4 (3, 6, 3).")
    m.p("**FCFS** runs P1 0–5, P2 5–8, P3 8–16, P4 16–22. Waiting times are 0, 4, 6 and 13, "
        "so the average is 23 ÷ 4 = **5.75**.")
    m.p("**Round Robin with quantum 2** runs P1 0–2, P2 2–4, P3 4–6, P1 6–8, P4 8–10, P2 10–11, "
        "P3 11–13, P1 13–14, P4 14–16, P3 16–18, P4 18–20, P3 20–22. Completion times are 14, "
        "11, 22 and 20; waiting times 9, 7, 12 and 11 (average **9.75**); response times 0, 1, "
        "2 and 5 (average **2.00**); 12 dispatches give **11** context switches.")
    m.table([["Algorithm", "Avg WT", "Avg TAT", "Avg RT", "Switches"],
             ["FCFS", "5.75", "11.25", "5.75", "3"], ["SJF", "5.25", "10.75", "5.25", "3"],
             ["SRTF", "5.00", "10.50", "4.25", "4"], ["RR (q = 2)", "9.75", "15.25", "2.00", "11"],
             ["Priority NP", "5.25", "10.75", "5.25", "3"],
             ["Priority P", "5.00", "10.50", "4.25", "4"],
             ["MLFQ (2 / 4 / FCFS)", "9.25", "14.75", "1.50", "8"]], [4.0, 3.2, 3.2, 3.2, 3.2])
    m.p("**MLFQ** with Q0 q = 2, Q1 q = 4 and an FCFS bottom level runs P1 0–2, P2 2–4, P3 "
        "4–6, P4 6–8 (each used its Q0 quantum and moved to Q1), then P1 8–11 and P2 11–12 "
        "(finished in Q1), P3 12–16 (used its Q1 quantum and moved to Q2), P4 16–20 and P3 "
        "20–22. Waiting times are 6, 8, 12 and 11.")
    m.p("SRTF has the lowest average waiting time, while MLFQ and Round Robin respond fastest "
        "— the “best” algorithm depends on what matters. Every algorithm except FCFS keeps "
        "the longest wait at 12 units; FCFS makes P4 wait 13.")
    m.h2("Choosing the Round Robin quantum")
    m.p("A small quantum gives every process the CPU quickly (low response time) but causes "
        "many context switches; a quantum at least as long as the longest burst turns Round "
        "Robin into FCFS. The quantum sweep marks two guides: the **knee** of the "
        "context-switch curve (the point furthest below the straight line from its first to "
        "its last value, after both axes are scaled to 0–1) and the textbook rule that about "
        "**80 %** of CPU bursts should fit within one quantum.")


def _files(m: _Manual) -> None:
    m.h1("8. CSV files and exports")
    m.h2("Importing processes from CSV")
    m.p("The first row must name the columns. Required: process ID, arrival time and burst "
        "time; optional: name and priority. Common spellings are recognised:")
    m.table([["Column", "Accepted headers"],
             ["Process ID", "pid, id, process_id, process id, process"],
             ["Arrival time", "arrival, arrival_time, arrival time, at"],
             ["Burst time", "burst, burst_time, burst time, bt, cpu_burst"],
             ["Name (optional)", "name, process_name, process name"],
             ["Priority (optional)", "priority, prio, pr"]], [4.4, 12.4])
    m.p("Values may be separated by commas, semicolons or tabs (detected from the header). "
        "Files may be UTF-8 or the Windows encoding Excel uses. Every invalid row is reported "
        "with its row number and nothing is imported until all rows are valid. Example "
        "(`assets\\sample_processes.csv`):")
    m.code(["pid,name,arrival_time,burst_time,priority", "P1,Compiler,0,7,3",
            "P2,Text editor,1,3,1", "P3,Backup job,2,9,5"])
    m.h2("Exports")
    m.table([["Export", "Where", "Contents"],
             ["PDF report", "Simulation / Analysis → Export",
              "Settings (including MLFQ levels and aging), process input, Gantt chart, metrics "
              "with formulas, fairness and starvation, per-process results, charts and "
              "observations."],
             ["Scheduling results (CSV)", "Export menu", "One row per process with all times."],
             ["Performance metrics (CSV)", "Export menu", "The overall metrics and the "
                                                          "fairness measures."],
             ["Execution timeline (CSV)", "Export menu", "Every Gantt segment (process, idle, "
                                                         "context switch)."],
             ["Gantt chart image", "Gantt toolbar → Export", "PNG, SVG or PDF."],
             ["Comparison (CSV)", "Algorithm Battle → Export CSV", "The battle table."],
             ["Processes (CSV)", "Process Manager → Export CSV",
              "The workload, ready to import again."]], [4.2, 4.6, 8.0])


def _troubleshooting(m: _Manual) -> None:
    m.h1("9. Troubleshooting")
    m.table([["Problem", "What to do"],
             ["“History database damaged” when starting",
              "Choose **Back Up and Start New**: the damaged file is kept as "
              "`cpu_scheduler.corrupt-<date>.db` and a new history starts. Or continue without "
              "history (accounts are then unavailable; guest mode works)."],
             ["“Too many failed attempts”", "Wait five minutes, then sign in again."],
             ["Forgot password", "Use **Forgot password?** with your recovery code. Without the "
                                 "code, create a new account."],
             ["Continue with Google is disabled", "Google sign-in is not set up on this computer: "
              "follow `docs\\GOOGLE_SIGN_IN_SETUP.md`."],
             ["Google: “access denied” / not allowed", "While the Google project is in testing "
                                                       "mode only its test users can sign in."],
             ["Google: timed out / could not reach Google",
              "Finish signing in within three minutes; check the internet connection."],
             ["Round Robin run refused (too many time slices)",
              "Use the larger quantum suggested in the message, or smaller burst times."],
             ["MLFQ run refused (too many time slices)",
              "Use larger quanta, make the last level FCFS (0) or use a longer boost period."],
             ["“Set an aging interval first”", "Compare With / Without Aging needs an aging "
                                                "interval: set “+1 priority every …” first."],
             ["CSV import failed", "Fix the rows listed in the message (row numbers count the "
                                   "header as row 1) and import again."],
             ["Export failed: permission denied", "The file is open in another program (for "
                                                  "example a PDF viewer) or the folder is "
                                                  "read-only. Close it or choose another name."],
             ["Large workloads feel slow", "With hundreds of processes the per-process Gantt "
              "rows are hidden and drawing takes a moment. Use “Step: next event” in playback."],
             ["Theme switch pauses briefly", "Restyling every page takes about two seconds; "
                                             "the mouse pointer shows that the app is busy."]],
            [5.4, 11.4])


def _faq(m: _Manual) -> None:
    m.h1("10. Frequently asked questions")
    faq = [
        ("Does the simulator change how Windows schedules programs?",
         "No. It is a simulation for learning. The context-switch cost is a number you choose, "
         "not a measurement."),
        ("Where is my data, and can other people see it?",
         "In `cpu_scheduler.db` inside the project folder, on this computer only. Each account "
         "sees only its own simulations. Anyone with access to your Windows account can copy "
         "the file, so keep your Windows account private."),
        ("Can I use the simulator offline?",
         "Yes. Only Google sign-in needs the internet; local accounts and guest mode work "
         "offline."),
        ("Why do SRTF and Round Robin “win” different metrics?",
         "SRTF always runs the job closest to finishing, which minimises average waiting time. "
         "Round Robin gives every process the CPU quickly, which minimises response time but "
         "lengthens turnaround."),
        ("Why are there fewer context switches than dispatches?",
         "The first dispatch and dispatches after the CPU was idle do not save anyone's "
         "context, so they are not counted."),
        ("Why do my results differ from my textbook?",
         "Check the tie-breaking rules and the Round Robin convention in section 7. Some books "
         "put a preempted process back into the queue before a process arriving at the same "
         "instant; this simulator puts the new arrival first."),
        ("Why do process colours repeat?",
         "The palette has eight colours chosen to be distinguishable, also for colour-blind "
         "readers. With more processes colours repeat, but every bar is labelled and every "
         "process has its own row."),
        ("Aging made the longest wait shorter but the average longer — is that a bug?",
         "No. Aging lets a long-waiting low-priority process run earlier, so some urgent "
         "processes wait a little longer instead. Fairness measures look at who waits, not "
         "only how long on average."),
        ("Why does MLFQ let my long job wait so long?",
         "Short jobs that keep arriving stay in Q0 and always come first. Turn on the "
         "priority boost to lift waiting processes back to Q0 regularly."),
        ("Can several people share one computer?",
         "Yes — create one account each. Do not tick “Remember me” on shared computers."),
    ]
    for question, answer in faq:
        m.h3(question)
        m.p(answer)


def _glossary(m: _Manual) -> None:
    m.h1("11. Glossary of OS terms")
    terms = [
        ("Process", "A program in execution. Here each process needs one CPU burst."),
        ("Arrival time", "When a process enters the system and becomes ready."),
        ("Burst time", "How much CPU time a process needs."),
        ("Completion time", "When a process finishes."),
        ("Ready queue", "Processes that are ready and waiting for the CPU."),
        ("Dispatcher", "The part of the OS that gives the CPU to the process chosen by the "
                       "scheduler."),
        ("Context switch", "Saving the state of the running process and loading another one. "
                           "It costs time but does no useful work."),
        ("Preemptive scheduling", "The running process can be interrupted when a better one "
                                  "arrives (SRTF, Round Robin, Priority P, MLFQ)."),
        ("Non-preemptive scheduling", "A process keeps the CPU until it finishes (FCFS, SJF, "
                                      "Priority NP)."),
        ("Time quantum", "The maximum time a process runs before Round Robin moves to the "
                         "next one (also called time slice)."),
        ("Process states", "New → Ready → Running → Completed in this simulator (real systems "
                           "also have Waiting/Blocked for I/O)."),
        ("Turnaround time", "Completion time − arrival time."),
        ("Waiting time", "Turnaround time − burst time."),
        ("Response time", "First time on the CPU − arrival time."),
        ("Throughput", "Processes completed per unit of time."),
        ("CPU utilisation", "Share of time the CPU spends executing processes."),
        ("Idle time", "Time when no process is ready, so the CPU does nothing."),
        ("Starvation", "A process waits indefinitely because others keep being preferred "
                       "(possible with SJF, SRTF and Priority)."),
        ("Aging", "Gradually raising the priority of waiting processes to prevent "
                  "starvation (an option for both priority algorithms)."),
        ("Multilevel feedback queue", "Several ready queues of different priority; a process "
                                      "moves down when it uses its whole quantum, so short "
                                      "jobs finish first without knowing burst times."),
        ("Priority boost", "Moving every waiting MLFQ process back to the top queue at regular "
                           "intervals to prevent starvation."),
        ("Normalized turnaround", "Turnaround time ÷ burst time: how much a process was "
                                  "slowed down."),
        ("Jain's fairness index", "(Σx)² ÷ (n · Σx²) over the processes' x = burst ÷ "
                                  "turnaround; 1 means equally fair."),
        ("Convoy effect", "Short processes stuck behind a long one under FCFS."),
        ("Gantt chart", "A timeline showing which process runs when."),
    ]
    m.table([["Term", "Meaning"]] + [[t, d] for t, d in terms], [4.4, 12.4])


def build_user_manual(path: str | Path, images: dict[str, Path],
                      generated: date | None = None) -> Path:
    """Write the user manual PDF to ``path`` using the given screenshots."""
    fonts.register_fonts()
    generated = generated or date.today()
    m = _Manual(images)
    _cover(m, generated)
    _contents(m)
    for section in (_introduction, _installation, _accounts, _tour, _walkthrough, _pages,
                    _results, _files, _troubleshooting, _faq, _glossary):
        section(m)
    doc = _ManualDoc(str(path), generated)
    doc.multiBuild(m.story)
    return Path(path)
