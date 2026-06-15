# Canvas Study Dashboard

A small desktop app that connects to Canvas and uses Claude to help you
study and draft coursework. It runs entirely on your own computer.

It has three tabs:

1. **Assignments** — browse your courses and assignments (with due dates, points,
   and submitted/open status), read the full assignment prompt, draft a response
   with Claude, edit it, and export it to a `.txt` or `.docx` file.
2. **Ask About This Class** — pick a course and ask plain-language questions like
   *"what's due this week?"* or *"explain the rubric for the paper."* Answers are
   grounded in that course's real assignments, syllabus, and announcements.
3. **Help & Setup** — built-in instructions with buttons that open the exact pages
   you need.

> **What it does *not* do:** it never submits anything to Canvas. You always
> review and turn in your own work. This is a study aid, not an auto-submitter.

---

## 1. What you need

- **Python 3** (3.9 or newer). Don't have it? Get it at
  <https://www.python.org/downloads/> — on Windows, check
  *"Add Python to PATH"* during install.
- **A Canvas access token** (free, from your Canvas account — steps below).
- **An Anthropic API key** (from <https://console.anthropic.com> — steps below).

---

## 2. Install and run (the easy way)

**Windows:** double-click **`run_windows.bat`**.
**Mac / Linux:** double-click **`run_mac_linux.sh`** (or run `./run_mac_linux.sh`
in a terminal).

The script installs the few required packages the first time, then launches the
app. After the first run it starts almost instantly.

**Manual way (any OS):**
```
pip install -r requirements.txt
python canvas_dashboard.py
```

---

## 3. Get a Canvas access token

1. Log into Canvas in your browser.
2. Go to **Account → Settings**.
3. Scroll down to **Approved Integrations** and click **"+ New Access Token"**.
4. Enter a purpose (for example, *"Study Dashboard"*) and click **Generate Token**.
5. **Copy the token now** — Canvas only shows it once — and paste it into the app's
   *Access Token* field.

(The Help & Setup tab has a button that opens your Canvas settings page directly.)

> Keep this token private. It can act on your Canvas account. If it's ever exposed,
> delete it on that same settings page and generate a new one.

---

## 4. Get an Anthropic API key

1. Go to <https://console.anthropic.com> and sign in (or create an account).
2. Open **Settings → API Keys**.
3. Click **Create Key**, give it a name, and copy it.
4. Paste it into the app's *Anthropic Key* field.

(The Help & Setup tab has a button for this too.)

---

## 5. Using the app

1. Fill in the **Canvas URL** (defaults to `https://eagleonline.hccs.edu`) and your
   **Access Token**, then click **Connect**. Your active courses appear on the left.
2. Add your **Anthropic Key** and pick a **Model** in the Claude Settings bar.
3. **Assignments tab:** click a course, then an assignment, to see its full prompt.
   Click **Draft with Claude**, edit the result in the lower box, and **Export** it.
4. **Ask About This Class tab:** with a course selected, type a question and press
   **Enter**. Use **Refresh course context** if you switch courses or want the
   latest syllabus/announcements pulled in.

---

## 6. Your credentials & privacy

- Your **token and API key are typed in at runtime and are never written to disk**
  by this app.
- Only **non-secret preferences** (Canvas URL, chosen model, max tokens) are saved,
  to `~/.canvas_dashboard.json`, so you don't have to re-pick them each time.
- Optionally, you can rename `.env.example` to `.env` and put your credentials there
  so they load automatically. That `.env` file stays on your machine — don't share it.

---

## 7. Academic honesty

Use this in classes where your instructor permits AI assistance. The drafting
feature is for learning and review: read it, understand it, and revise it in your
own voice before submitting. The tool deliberately keeps you in the loop and never
submits on your behalf.

---

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| **"Connection failed"** | Check the Canvas URL and that your token is current (not expired). Tokens can expire or be revoked. |
| **"Claude error" / model not found** | Confirm your Anthropic key, and that the selected model name is current. The Help tab's *Model list / docs* button opens the up-to-date list. |
| **"No module named ..."** | Run the included run script (it installs everything), or run `pip install -r requirements.txt`. |
| **Nothing happens on double-click (Mac/Linux)** | Open a terminal in this folder and run `./run_mac_linux.sh`. |
| **Python not found** | Install Python 3 from python.org and re-run. On Windows, reinstall with *"Add Python to PATH"* checked. |

---

*Built as a project for an AI History & Ethics course. Runs locally; your data
stays on your machine and goes only to Canvas (your account) and the Anthropic API
(for drafting and answering), using credentials you provide.*
