#!/usr/bin/env python3
"""
Canvas Study Dashboard
======================
A local desktop assistant for Canvas (configured for HCC Eagle Online by default,
but works with any Canvas instance).

THREE TABS
  1. Assignments        - browse courses/assignments, read the full prompt,
                          draft a response with Claude, edit it, export .txt/.docx
  2. Ask About This Class - ask questions answered from the course's real
                          assignments, syllabus, and announcements
  3. Help & Setup       - built-in instructions plus buttons that open the exact
                          pages you need to get your tokens/keys

WHAT IT DOES NOT DO
  It does not submit anything to Canvas. You stay in control of what is turned in.

CREDENTIALS
  Your Canvas token and Anthropic API key are entered at runtime (or via the
  CANVAS_TOKEN / ANTHROPIC_API_KEY environment variables, or a local .env file).
  They are NEVER written to disk by this app. Only non-secret preferences
  (Canvas URL, model, max tokens) are saved, to ~/.canvas_dashboard.json.

RUN
  Easiest: double-click run_windows.bat (Windows) or run_mac_linux.sh (Mac/Linux).
  Manual:  pip install -r requirements.txt   then   python canvas_dashboard.py
"""

import os
import re
import json
import threading
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

# Optional: load a local .env file if python-dotenv is installed.
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

import requests

try:
    from anthropic import Anthropic
    HAVE_ANTHROPIC = True
except ImportError:
    HAVE_ANTHROPIC = False

# --- defaults & links -------------------------------------------------------
DEFAULT_CANVAS_URL = "https://eagleonline.hccs.edu"
DEFAULT_MODEL = "claude-sonnet-4-6"
MODEL_CHOICES = [
    "claude-opus-4-8",
    "claude-sonnet-4-6",
    "claude-haiku-4-5-20251001",
]

LINK_CANVAS_TOKEN = "https://eagleonline.hccs.edu/profile/settings"
LINK_ANTHROPIC_KEYS = "https://console.anthropic.com/settings/keys"
LINK_MODEL_DOCS = "https://docs.claude.com/en/docs/about-claude/models"
LINK_PYTHON = "https://www.python.org/downloads/"

CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".canvas_dashboard.json")


def load_prefs():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_prefs(d):
    # Stores ONLY non-secret preferences. Never tokens or keys.
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(d, f)
    except Exception:
        pass


HELP_TEXT = """CANVAS STUDY DASHBOARD - HELP & SETUP

WHAT THIS TOOL DOES
A local desktop assistant for Canvas. It connects to your Canvas account to
(1) browse your courses and assignments, (2) draft assignment responses with
Claude that you review and edit yourself, and (3) answer questions about a course
using its real assignments, syllabus, and announcements.

It runs entirely on your computer and does NOT submit anything to Canvas -
you stay in control of what gets turned in.

QUICK START (3 STEPS)
1. Paste your Canvas URL and Access Token in the Connection bar, click Connect.
2. Paste your Anthropic API key in the Claude Settings bar and pick a model.
3. Open the Assignments tab, pick a course, and go - or use the
   "Ask About This Class" tab to ask questions about the course.

GETTING A CANVAS ACCESS TOKEN
1. Log into Canvas in your browser.
2. Go to Account -> Settings.
3. Scroll to "Approved Integrations" and click "+ New Access Token".
4. Enter a purpose (e.g. "Study Dashboard") and click Generate.
5. Copy the token and paste it into this app. Canvas shows it only once.
   (Use the "Open Canvas settings" button below to jump straight there.)

GETTING AN ANTHROPIC API KEY
1. Go to console.anthropic.com and sign in or create an account.
2. Open Settings -> API Keys.
3. Click "Create Key", name it, and copy it.
4. Paste it into the Claude Settings bar in this app.
   (Use the "Open Anthropic API keys" button below.)

THE THREE TABS
- Assignments: browse courses/assignments, read the full prompt, draft with
  Claude, edit, and export to .txt or .docx.
- Ask About This Class: pick a course first, then ask things like "what's due
  this week?" or "explain the rubric." Answers are grounded in that course's data.
- Help & Setup: you're here.

YOUR CREDENTIALS
Your token and API key are typed in at runtime and are never written to disk by
this app. Only non-secret preferences (Canvas URL, chosen model, max tokens) are
saved to a small settings file in your home folder for convenience.

ACADEMIC HONESTY
Use this in classes where your instructor permits AI assistance. The drafting
feature is meant for learning and review - read, understand, and revise anything
before you submit it.

TROUBLESHOOTING
- "Connection failed": check the URL (https://eagleonline.hccs.edu) and that the
  token is current and not expired.
- "Claude error" or invalid model: confirm your API key and that the model name
  is current (see the model docs button below).
- "No module named ...": run the included run script (it installs dependencies),
  or run: pip install requests anthropic python-docx
"""


def strip_html(html):
    text = re.sub(r"<[^>]+>", " ", html or "")
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n", "\n\n", text)).strip()


# --- Canvas API layer -------------------------------------------------------
class Canvas:
    def __init__(self, base_url, token):
        self.base = base_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {token}"}

    def _get(self, path, params=None):
        url = f"{self.base}/api/v1{path}"
        out = []
        while url:
            r = requests.get(url, headers=self.headers, params=params, timeout=30)
            r.raise_for_status()
            data = r.json()
            out.extend(data if isinstance(data, list) else [data])
            url, params = None, None
            link = r.headers.get("Link", "")
            for part in link.split(","):
                if 'rel="next"' in part:
                    url = part[part.find("<") + 1:part.find(">")]
        return out

    def courses(self):
        cs = self._get("/courses", {"enrollment_state": "active", "per_page": 100})
        return [c for c in cs if c.get("name")]

    def assignments(self, course_id):
        return self._get(f"/courses/{course_id}/assignments",
                         {"per_page": 100, "order_by": "due_at"})

    def submission(self, course_id, assignment_id):
        s = self._get(f"/courses/{course_id}/assignments/{assignment_id}/submissions/self")
        return s[0] if s else {}

    def syllabus(self, course_id):
        c = self._get(f"/courses/{course_id}", {"include[]": "syllabus_body"})
        return (c[0].get("syllabus_body") if c else "") or ""

    def announcements(self, course_id):
        return self._get(f"/courses/{course_id}/discussion_topics",
                         {"only_announcements": True, "per_page": 20})


# --- App --------------------------------------------------------------------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Canvas Study Dashboard")
        self.geometry("1150x780")
        self.minsize(940, 620)

        self.canvas = None
        self.courses = []
        self.assignments = []
        self.current_course = None
        self.current_assignment = None
        self.qa_history = []
        self.qa_context = ""

        prefs = load_prefs()

        self._build_connect_bar(prefs)
        self._build_settings_bar(prefs)
        self._build_notebook()
        self._build_status_bar()

        env_tok = os.environ.get("CANVAS_TOKEN")
        if env_tok:
            self.token_var.set(env_tok)

        # Save non-secret prefs whenever they change.
        for var in (self.url_var, self.model_var, self.maxtok_var):
            var.trace_add("write", lambda *a: self._save_prefs())

    def _save_prefs(self):
        save_prefs({
            "url": self.url_var.get().strip(),
            "model": self.model_var.get(),
            "max_tokens": int(self.maxtok_var.get() or 4000),
        })

    # --- top: connection ---
    def _build_connect_bar(self, prefs):
        f = ttk.LabelFrame(self, text="Connection")
        f.pack(fill="x", padx=8, pady=(8, 4))
        ttk.Label(f, text="Canvas URL:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.url_var = tk.StringVar(value=prefs.get("url", DEFAULT_CANVAS_URL))
        ttk.Entry(f, textvariable=self.url_var, width=40).grid(row=0, column=1, padx=4, pady=4)
        ttk.Label(f, text="Access Token:").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.token_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.token_var, width=40, show="*").grid(row=0, column=3, padx=4, pady=4)
        ttk.Button(f, text="Connect", command=self.connect).grid(row=0, column=4, padx=8, pady=4)

    # --- settings (Claude) ---
    def _build_settings_bar(self, prefs):
        f = ttk.LabelFrame(self, text="Claude Settings")
        f.pack(fill="x", padx=8, pady=4)
        ttk.Label(f, text="Anthropic Key:").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.ak_var = tk.StringVar(value=os.environ.get("ANTHROPIC_API_KEY", ""))
        ttk.Entry(f, textvariable=self.ak_var, width=38, show="*").grid(row=0, column=1, padx=4, pady=4)
        ttk.Label(f, text="Model:").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.model_var = tk.StringVar(value=prefs.get("model", DEFAULT_MODEL))
        ttk.Combobox(f, textvariable=self.model_var, values=MODEL_CHOICES,
                     width=26, state="readonly").grid(row=0, column=3, padx=4, pady=4)
        ttk.Label(f, text="Max tokens:").grid(row=0, column=4, sticky="w", padx=4, pady=4)
        self.maxtok_var = tk.IntVar(value=int(prefs.get("max_tokens", 4000)))
        ttk.Spinbox(f, from_=500, to=8000, increment=500, textvariable=self.maxtok_var,
                    width=8).grid(row=0, column=5, padx=4, pady=4)

    # --- notebook ---
    def _build_notebook(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=8, pady=4)
        self.tab_assignments = ttk.Frame(self.nb)
        self.tab_qa = ttk.Frame(self.nb)
        self.tab_help = ttk.Frame(self.nb)
        self.nb.add(self.tab_assignments, text="Assignments")
        self.nb.add(self.tab_qa, text="Ask About This Class")
        self.nb.add(self.tab_help, text="Help & Setup")
        self._build_assignments_tab()
        self._build_qa_tab()
        self._build_help_tab()

    def _build_assignments_tab(self):
        outer = ttk.PanedWindow(self.tab_assignments, orient="horizontal")
        outer.pack(fill="both", expand=True, padx=4, pady=4)

        left = ttk.Frame(outer, width=200)
        ttk.Label(left, text="Courses").pack(anchor="w", padx=4, pady=2)
        self.course_list = tk.Listbox(left, exportselection=False)
        self.course_list.pack(fill="both", expand=True, padx=4, pady=2)
        self.course_list.bind("<<ListboxSelect>>", self.on_course_select)
        outer.add(left, weight=1)

        mid = ttk.Frame(outer, width=320)
        bar = ttk.Frame(mid)
        bar.pack(fill="x", padx=4, pady=2)
        ttk.Label(bar, text="Assignments").pack(side="left")
        self.hide_submitted = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="Hide submitted", variable=self.hide_submitted,
                        command=self._refresh_assignment_tree).pack(side="right")
        cols = ("due", "pts", "status")
        self.assign_tree = ttk.Treeview(mid, columns=cols, show="tree headings", height=20)
        self.assign_tree.heading("#0", text="Name")
        self.assign_tree.heading("due", text="Due")
        self.assign_tree.heading("pts", text="Pts")
        self.assign_tree.heading("status", text="Status")
        self.assign_tree.column("#0", width=200)
        self.assign_tree.column("due", width=90)
        self.assign_tree.column("pts", width=45, anchor="center")
        self.assign_tree.column("status", width=80, anchor="center")
        self.assign_tree.pack(fill="both", expand=True, padx=4, pady=2)
        self.assign_tree.bind("<<TreeviewSelect>>", self.on_assignment_select)
        outer.add(mid, weight=2)

        right = ttk.Frame(outer)
        ttk.Label(right, text="Assignment Prompt").pack(anchor="w", padx=4, pady=2)
        self.prompt_box = scrolledtext.ScrolledText(right, height=10, wrap="word")
        self.prompt_box.pack(fill="both", expand=True, padx=4, pady=2)
        btns = ttk.Frame(right)
        btns.pack(fill="x", padx=4, pady=2)
        self.draft_btn = ttk.Button(btns, text="Draft with Claude", command=self.draft, state="disabled")
        self.draft_btn.pack(side="left")
        ttk.Button(btns, text="Export .txt", command=lambda: self.export("txt")).pack(side="left", padx=4)
        ttk.Button(btns, text="Export .docx", command=lambda: self.export("docx")).pack(side="left")
        ttk.Button(btns, text="Clear", command=lambda: self.draft_box.delete("1.0", "end")).pack(side="left", padx=4)
        ttk.Label(right, text="Draft (editable - review before you submit anything)").pack(anchor="w", padx=4, pady=2)
        self.draft_box = scrolledtext.ScrolledText(right, height=14, wrap="word")
        self.draft_box.pack(fill="both", expand=True, padx=4, pady=2)
        outer.add(right, weight=4)

    def _build_qa_tab(self):
        top = ttk.Frame(self.tab_qa)
        top.pack(fill="x", padx=6, pady=4)
        ttk.Label(top, text="Pick a course on the Assignments tab, then ask away. "
                            "Answers use that course's assignments, syllabus, and announcements.").pack(side="left")
        ttk.Button(top, text="Refresh course context", command=self.load_qa_context).pack(side="right")

        self.qa_view = scrolledtext.ScrolledText(self.tab_qa, height=24, wrap="word", state="disabled")
        self.qa_view.pack(fill="both", expand=True, padx=6, pady=4)
        self.qa_view.tag_config("you", foreground="#1a5fb4", font=("TkDefaultFont", 10, "bold"))
        self.qa_view.tag_config("claude", foreground="#a51d2d", font=("TkDefaultFont", 10, "bold"))

        row = ttk.Frame(self.tab_qa)
        row.pack(fill="x", padx=6, pady=(0, 6))
        self.qa_entry = ttk.Entry(row)
        self.qa_entry.pack(side="left", fill="x", expand=True)
        self.qa_entry.bind("<Return>", lambda e: self.ask_question())
        ttk.Button(row, text="Ask", command=self.ask_question).pack(side="left", padx=4)
        ttk.Button(row, text="New conversation", command=self.reset_qa).pack(side="left")

    def _build_help_tab(self):
        box = scrolledtext.ScrolledText(self.tab_help, wrap="word", state="normal")
        box.insert("1.0", HELP_TEXT)
        box.config(state="disabled")
        box.pack(fill="both", expand=True, padx=6, pady=(6, 2))

        links = ttk.LabelFrame(self.tab_help, text="Open a page in your browser")
        links.pack(fill="x", padx=6, pady=(2, 8))
        ttk.Button(links, text="Open Canvas settings (get token)",
                   command=lambda: webbrowser.open(LINK_CANVAS_TOKEN)).pack(side="left", padx=4, pady=6)
        ttk.Button(links, text="Open Anthropic API keys",
                   command=lambda: webbrowser.open(LINK_ANTHROPIC_KEYS)).pack(side="left", padx=4, pady=6)
        ttk.Button(links, text="Model list / docs",
                   command=lambda: webbrowser.open(LINK_MODEL_DOCS)).pack(side="left", padx=4, pady=6)
        ttk.Button(links, text="Install Python",
                   command=lambda: webbrowser.open(LINK_PYTHON)).pack(side="left", padx=4, pady=6)

    def _build_status_bar(self):
        self.status = tk.StringVar(value="Not connected. See the Help & Setup tab to get started.")
        ttk.Label(self, textvariable=self.status, relief="sunken", anchor="w").pack(fill="x", side="bottom")

    def set_status(self, msg):
        self.status.set(msg)
        self.update_idletasks()

    # --- connection / loading ---
    def connect(self):
        url = self.url_var.get().strip()
        tok = self.token_var.get().strip()
        if not url or not tok:
            messagebox.showerror("Missing info", "Enter both the Canvas URL and your access token.")
            return
        self.set_status("Connecting...")

        def work():
            try:
                c = Canvas(url, tok)
                courses = c.courses()
                self.canvas = c
                self.courses = courses
                self.course_list.delete(0, "end")
                for course in courses:
                    self.course_list.insert("end", course["name"])
                self.set_status(f"Connected. {len(courses)} active courses.")
            except Exception as e:
                self.set_status("Connection failed.")
                messagebox.showerror("Connection error", str(e))

        threading.Thread(target=work, daemon=True).start()

    def on_course_select(self, _evt):
        sel = self.course_list.curselection()
        if not sel or not self.canvas:
            return
        self.current_course = self.courses[sel[0]]
        self.qa_context = ""
        self.set_status(f"Loading assignments for {self.current_course['name']}...")
        self.assign_tree.delete(*self.assign_tree.get_children())

        def work():
            try:
                items = self.canvas.assignments(self.current_course["id"])
                for a in items:
                    try:
                        sub = self.canvas.submission(self.current_course["id"], a["id"])
                        a["_state"] = sub.get("workflow_state") or "none"
                    except Exception:
                        a["_state"] = "?"
                self.assignments = items
                self._refresh_assignment_tree()
                self.set_status(f"{len(items)} assignments loaded for {self.current_course['name']}.")
            except Exception as e:
                self.set_status("Failed to load assignments.")
                messagebox.showerror("Error", str(e))

        threading.Thread(target=work, daemon=True).start()

    def _refresh_assignment_tree(self):
        self.assign_tree.delete(*self.assign_tree.get_children())
        for a in self.assignments:
            submitted = a.get("_state") == "submitted"
            if submitted and self.hide_submitted.get():
                continue
            due = (a.get("due_at") or "-")[:10]
            pts = a.get("points_possible") or "-"
            status = "submitted" if submitted else "open"
            self.assign_tree.insert("", "end", iid=str(a["id"]),
                                    text=a["name"], values=(due, pts, status))

    def on_assignment_select(self, _evt):
        sel = self.assign_tree.selection()
        if not sel:
            return
        aid = int(sel[0])
        self.current_assignment = next((a for a in self.assignments if a["id"] == aid), None)
        if not self.current_assignment:
            return
        desc = strip_html(self.current_assignment.get("description", "")) or "(no description provided)"
        self.prompt_box.delete("1.0", "end")
        self.prompt_box.insert("1.0", f"{self.current_assignment['name']}\n\n{desc}")
        self.draft_btn.config(state="normal" if HAVE_ANTHROPIC else "disabled")
        if not HAVE_ANTHROPIC:
            self.set_status("Install the 'anthropic' package to enable drafting.")

    def draft(self):
        if not self.current_assignment:
            return
        key = self.ak_var.get().strip()
        if not key:
            messagebox.showerror("Missing key", "Enter your Anthropic API key in Claude Settings.")
            return
        self.set_status("Drafting with Claude...")
        self.draft_btn.config(state="disabled")
        prompt_text = self.prompt_box.get("1.0", "end").strip()

        def work():
            try:
                client = Anthropic(api_key=key)
                resp = client.messages.create(
                    model=self.model_var.get(),
                    max_tokens=int(self.maxtok_var.get()),
                    messages=[{"role": "user", "content": (
                        "Write a complete, well-structured draft response to this assignment. "
                        "Aim for something the student can read, edit, and learn from:\n\n" + prompt_text
                    )}],
                )
                text = "".join(b.text for b in resp.content if b.type == "text")
                self.draft_box.delete("1.0", "end")
                self.draft_box.insert("1.0", text)
                self.set_status("Draft ready. Review and edit before doing anything with it.")
            except Exception as e:
                self.set_status("Draft failed.")
                messagebox.showerror("Claude error", str(e))
            finally:
                self.draft_btn.config(state="normal")

        threading.Thread(target=work, daemon=True).start()

    # --- class Q&A ---
    def load_qa_context(self):
        if not self.canvas or not self.current_course:
            messagebox.showinfo("Pick a course", "Select a course on the Assignments tab first.")
            return
        self.set_status("Building course context...")

        def work():
            try:
                cid = self.current_course["id"]
                parts = [f"COURSE: {self.current_course['name']}", ""]
                items = self.assignments or self.canvas.assignments(cid)
                parts.append("ASSIGNMENTS:")
                for a in items:
                    due = (a.get("due_at") or "no due date")[:10]
                    desc = strip_html(a.get("description", ""))[:400]
                    parts.append(f"- {a['name']} (due {due}, {a.get('points_possible','?')} pts): {desc}")
                parts.append("")
                syl = strip_html(self.canvas.syllabus(cid))
                if syl:
                    parts.append("SYLLABUS:")
                    parts.append(syl[:3000])
                    parts.append("")
                anns = self.canvas.announcements(cid)
                if anns:
                    parts.append("RECENT ANNOUNCEMENTS:")
                    for an in anns[:8]:
                        body = strip_html(an.get("message", ""))[:400]
                        parts.append(f"- {an.get('title','(untitled)')}: {body}")
                self.qa_context = "\n".join(parts)
                self.set_status(f"Course context ready for {self.current_course['name']}.")
            except Exception as e:
                self.set_status("Failed to build context.")
                messagebox.showerror("Error", str(e))

        threading.Thread(target=work, daemon=True).start()

    def _append_qa(self, who, text, tag):
        self.qa_view.config(state="normal")
        self.qa_view.insert("end", f"{who}: ", tag)
        self.qa_view.insert("end", text + "\n\n")
        self.qa_view.see("end")
        self.qa_view.config(state="disabled")

    def reset_qa(self):
        self.qa_history = []
        self.qa_view.config(state="normal")
        self.qa_view.delete("1.0", "end")
        self.qa_view.config(state="disabled")
        self.set_status("Started a new conversation.")

    def ask_question(self):
        q = self.qa_entry.get().strip()
        if not q:
            return
        key = self.ak_var.get().strip()
        if not key:
            messagebox.showerror("Missing key", "Enter your Anthropic API key in Claude Settings.")
            return
        if not self.current_course:
            messagebox.showinfo("Pick a course", "Select a course on the Assignments tab first.")
            return
        self.qa_entry.delete(0, "end")
        self._append_qa("You", q, "you")
        self.set_status("Asking Claude...")

        def work():
            try:
                if not self.qa_context:
                    self.qa_context = f"COURSE: {self.current_course['name']}"
                client = Anthropic(api_key=key)
                system = (
                    "You are a study assistant helping a student understand their course. "
                    "Answer using the course context below. Be accurate; if the context "
                    "doesn't contain the answer, say so rather than guessing.\n\n"
                    + self.qa_context
                )
                self.qa_history.append({"role": "user", "content": q})
                resp = client.messages.create(
                    model=self.model_var.get(),
                    max_tokens=int(self.maxtok_var.get()),
                    system=system,
                    messages=self.qa_history[-12:],
                )
                answer = "".join(b.text for b in resp.content if b.type == "text")
                self.qa_history.append({"role": "assistant", "content": answer})
                self._append_qa("Claude", answer, "claude")
                self.set_status("Ready.")
            except Exception as e:
                self.set_status("Question failed.")
                messagebox.showerror("Claude error", str(e))

        threading.Thread(target=work, daemon=True).start()

    # --- export ---
    def export(self, kind):
        content = self.draft_box.get("1.0", "end").strip()
        if not content:
            messagebox.showinfo("Nothing to export", "The draft is empty.")
            return
        name = (self.current_assignment["name"] if self.current_assignment else "draft")
        name = re.sub(r"[^\w\- ]", "", name).strip().replace(" ", "_")
        if kind == "txt":
            path = filedialog.asksaveasfilename(defaultextension=".txt",
                                                initialfile=f"{name}.txt",
                                                filetypes=[("Text", "*.txt")])
            if path:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
                self.set_status(f"Saved {path}")
        else:
            try:
                from docx import Document
            except ImportError:
                messagebox.showerror("Missing package", "Run: pip install python-docx")
                return
            path = filedialog.asksaveasfilename(defaultextension=".docx",
                                                initialfile=f"{name}.docx",
                                                filetypes=[("Word", "*.docx")])
            if path:
                doc = Document()
                for para in content.split("\n"):
                    doc.add_paragraph(para)
                doc.save(path)
                self.set_status(f"Saved {path}")


if __name__ == "__main__":
    App().mainloop()
