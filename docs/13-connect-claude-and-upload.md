# 13: Connect your Claude to the repo, and upload your work

**Goal:** your Claude can read the whole project, you build in your own folder, and your result reaches the leader so the best parts can be merged into one final product. (We are one team: no sub-teams.)

The repo is **private** (`andrecrebelo1/Ups`). Nobody can read or clone it until the leader invites them. Pick **ONE** route below. **Route A is the best.** If anything fails for more than 10 minutes, use **Route D** (zip in the group chat): it always works.

| Route | Needs | Claude can read everything | You upload with |
|---|---|---|---|
| **A. Claude Code on your laptop** (recommended) | Git, Python, Claude Code | Yes, it reads the cloned folder | `git push` to your own branch `work-NAME` |
| **B. Claude Code on the web** (claude.ai/code) | Claude account, GitHub connected | Yes | the session's own branch (tell the leader its name) |
| **C. Claude chat with a GitHub project** | not recommended | Partly (a snapshot, no running code) | n/a |
| **D. No Git** | the team kit zip | Yes, if you open the folder in Claude Code | zip your `work/NAME/` folder in the group chat |

---

## 0. Leader: do this once (3 minutes)
1. GitHub, repo **Ups**, **Settings, Collaborators, Add people**: add all 9 GitHub usernames. Each person must **accept the email invitation** (or the repo shows "404 Not Found" to them).
2. For Route B only: install the **Claude GitHub App** on the repo (https://github.com/apps/claude/installations/select_target, pick **Ups**). Only the repo owner can do this.
3. Tell everyone: each person works on their own branch **`work-<yourname>`** (created in step A5; nothing to do on GitHub).

---

## Route A: Claude Code on your laptop (about 10 minutes)

**A1. Install** (once; skip what you already have). Windows PowerShell:
```powershell
winget install Git.Git
winget install Python.Python.3.12
irm https://claude.ai/install.ps1 | iex
```
Close and reopen PowerShell, then check: `git --version`, `python --version`, `claude --version`. (Installer alternatives: the Claude desktop app has a Code tab; or `npm install -g @anthropic-ai/claude-code`.) Log in the first time you run `claude` (browser opens).

**A2. Accept the GitHub invite** (email from GitHub, or github.com/andrecrebelo1/Ups).

**A3. Clone** (a browser window asks you to sign in to GitHub: do it, it is a one-time step):
```powershell
git clone -b claude/gracious-cannon-6tw8np https://github.com/andrecrebelo1/Ups.git
cd Ups
pip install -r requirements.txt
```
If the browser sign-in does not appear: install GitHub CLI (`winget install GitHub.cli`), run `gh auth login`, then clone again. Message `Repository not found`: you have not accepted the invite, or you signed in with a different GitHub account.

**A4. Start Claude inside the folder** (this is the step that makes it "read everything": Claude Code loads `CLAUDE.md` by itself):
```powershell
claude
```
Paste this as your **first message** (replace NAME with your first name):
```
I am NAME, a member of the one student team. Read CLAUDE.md and README.md fully, then docs/12-clean-data.md and STATUS.md. Then summarise in 8 lines: the challenge, the data facts I must not get wrong, what the shared engine must beat, and the rules. Run python starter/run_all.py to check the setup (it reads data/cube.csv). Then propose a plan of 3 steps for the next 30 minutes. Copy teams/_template/run.py to work/NAME/run.py and only edit files inside work/NAME/. Always say whether numbers are SIMULATED or REAL.
```

**A5. Make your own branch and folder (once):**
```powershell
git switch -c work-NAME
```

**A6. Upload your work** (do this every 20 to 30 minutes, not only at the end):
```powershell
git add work/NAME
git commit -m "NAME: what I did"
git push -u origin work-NAME
```
- `git add work/NAME` (**not** `git add -A`): only your folder goes up. `data/` and `outputs/` are blocked on purpose.
- Push rejected ("fetch first")? Run `git pull --rebase origin work-NAME`, then push again.
- Never `git push --force`. Never push to someone else's branch.
- You can ask Claude: "commit my changes in work/NAME and push to work-NAME". It will run the same commands.

**A7. Get the leader's updates** (data fixes, engine fixes):
```powershell
git fetch origin claude/gracious-cannon-6tw8np
git merge origin/claude/gracious-cannon-6tw8np
```

---

## Route B: Claude Code on the web (claude.ai/code)
1. Go to **claude.ai/code**, sign in, and when asked **connect GitHub** (authorise your GitHub account). The leader must have installed the Claude GitHub App on the repo (step 0.2).
2. Start a new session, choose the repo **andrecrebelo1/Ups**, branch **claude/gracious-cannon-6tw8np**.
3. Paste the same first message as A4.
4. The session works on its own branch named `claude/...`. **Send the leader that branch name** and a one-line summary when you have something. Do not open pull requests.
5. Web sessions do not see files on your laptop: your data is already in the repo (`data/cube.csv`).

## Route C: Claude chat with the repo as project knowledge (not recommended)
It gives a read-only snapshot, cannot run `run.py`, and would pull in the 75 MB raw file. Use Route A or B instead.

## Route D: no Git at all (always works)
1. Unzip **ups-team-kit.zip** from the group chat (it contains the code and `data/cube.csv`). Open **Claude Code in that folder** (`cd ups-team-kit`, then `claude`) and paste the A4 message. Or read the files yourself.
2. Work only inside `work/NAME/`.
3. To upload: zip your folder (PowerShell: `Compress-Archive work\NAME NAME-result.zip`) and post `NAME-result.zip` in the group chat. Add a message: who you are, what changed, the command to run, whether it works.

---

## What to upload, what NOT to upload
**Upload:** everything in `work/NAME/` (code, a dashboard or demo, a short `RESULT.md`).

Please add `work/NAME/RESULT.md` with exactly these lines, so the leader can compare fast:
```
Name: NAME      Run: python work/NAME/run.py data/cube.csv outputs/NAME
Method in ONE sentence:
Self-test numbers (REAL data, my own hold-out): total WAPE __%, per-customer WAPE __%, vs shared baseline __% / __%
What works / what does not:
Demo (how to start it, 90 seconds):
```
**Do NOT upload:** `data/`, `outputs/`, any raw file or customer name, screenshots, recordings, slide decks (send decks in the group chat). **Never** commit `customer_map.csv`.

## Leader: collecting the results
```bash
git fetch origin work-ana work-bob                # the branches people name; or: git branch -r
git checkout origin/work-ana -- work/ana          # each person only touches their own folder, so nothing collides
python work/ana/run.py data/cube.csv outputs/ana
```
Read each `RESULT.md`, compare numbers on the same self-test (`starter/holdout.py`, see README section 5) and merge the best parts into the final product. For Route B and D results: fetch the `claude/...` branch the person named, or unzip the result into `work/NAME/`.

## Troubleshooting
| Problem | Fix |
|---|---|
| `Repository not found` / 404 | Accept the GitHub invite; sign in to GitHub with the **same** account that was invited |
| `Authentication failed` | Run `gh auth login`, or sign out of old GitHub credentials in "Credential Manager" (Windows) and retry |
| `claude` is not recognised | Close and reopen PowerShell; if still missing, use the desktop app or `npm install -g @anthropic-ai/claude-code` |
| Claude says it cannot see the data | You are not in the repo folder: `cd Ups`, then `claude` |
| Push rejected | `git pull --rebase origin work-NAME`, then push; never force |
| It wants to add `data/` files | Stop. Use `git add work/NAME` only |
| `python` not found | Use `py` instead of `python` |
| Still stuck after 10 minutes | Route D, and tell your captain |
