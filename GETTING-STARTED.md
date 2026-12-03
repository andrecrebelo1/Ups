# Getting started (5 minutes)

> **We are 9 people in 3 parallel teams (T1, T2, T3).** Find your team in [TEAM.md](TEAM.md), your folder is `teams/tN/`, and the plan is [docs/11-three-teams-bakeoff.md](docs/11-three-teams-bakeoff.md). The older 4-group table below is superseded.

**Goal of the day:** a customer-level volume forecast for 2027 with signals, service-level switching and revenue effects, shown in a dashboard. Read [docs/08-ups-requirements.md](docs/08-ups-requirements.md) first (2 minutes): it says what UPS asked for.

## 1. Get access
The **leader** adds you on GitHub (repo → Settings → Collaborators). Accept the email invite.

## 2. Download the repo
```bash
git clone -b claude/gracious-cannon-6tw8np https://github.com/andrecrebelo1/Ups.git
cd Ups
```
No Git on your laptop? Use **GitHub Desktop** (File → Clone repository → paste the URL, choose that branch), or on the GitHub page use **Code → Download ZIP** just to read.

## 3. Check Python (3.10 or newer)
```bash
python --version          # on Windows try:  py --version
pip install -r requirements.txt            # numpy + pandas (everyone)
pip install -r requirements-app.txt        # dash + plotly (dashboard group only)
```

## 4. Run the demo on fake data (works offline)
```bash
python starter/synth_customers.py          # writes data/cube.csv  (SIMULATED customers)
python starter/run_all.py                  # writes outputs/forecast.csv, accuracy.csv, signals.json
python teams/tN/run.py data/cube.csv outputs/tN     # your team's version (replace N with 1, 2 or 3)
```
Then double-click **`prototype/index.html`** to see the clickable design target.
When UPS gives the real file, put it in `data/` (it is **never** uploaded to Git) and run `python starter/run_all.py data/your_file.csv`.

**Using the REAL data:** it is already in this repo: **`team-data/cube.csv`** (private repo, history to 2026-06; the last 3 months are hidden for the blind bake-off). Read [CLAUDE.md](CLAUDE.md) and [docs/12-clean-data.md](docs/12-clean-data.md), then run `python teams/tN/run.py team-data/cube.csv outputs/tN`. Do not clean the raw file yourself. **Using Claude Code?** Open it in the repo folder: it reads `CLAUDE.md` and your team's `teams/tN/CLAUDE.md` by itself.

## 5. Find your group

| Group | Folder | What you build | Read |
|---|---|---|---|
| **A. Data & Forecast** | `models/` | the cube, forecast to Dec 2027, accuracy | [models/README.md](models/README.md) |
| **B. Signals & Insights** | `insights/` | movers, switching, revenue bridge, watchlist, briefings | [insights/README.md](insights/README.md) |
| **C. Dashboard** | `app/` | the Dash app | [app/README.md](app/README.md) |
| **D. Business & Pitch** | `pitch/` | questions, deck, script, Q&A | [pitch/README.md](pitch/README.md) |

Who is in which group: [TEAM.md](TEAM.md). Full plan and timeline: [docs/09-action-plan-4-groups.md](docs/09-action-plan-4-groups.md).

## 6. The daily loop (details in [GIT-CHEATSHEET.md](GIT-CHEATSHEET.md))
```bash
git fetch origin claude/gracious-cannon-6tw8np && git merge origin/claude/gracious-cannon-6tw8np   # leader's latest (once on your team branch: git switch -c team-tN)
# ... work ONLY in your folder ...
git add teams/tN && git commit -m "TN: short message"      # only YOUR folder, never git add -A
git push -u origin team-tN                                   # your team branch; full guide: docs/13-connect-claude-and-upload.md
```

## Team rules
1. **Only edit your own folder.** Need a change elsewhere? Tell your captain, who tells the leader.
2. **No raw material in the repo**: no transcripts, no customer files, no recordings, no screenshots, no raw Excel. The only data allowed in git is the shared `team-data/` pack (private repo). `data/` and `outputs/` are git-ignored. Only distilled docs, code and that pack go in.
3. **Customer names:** anonymise on screen unless UPS says otherwise.
4. **Freeze at 14:10.** No new features after that.
5. **Blocked more than 10 minutes?** Tell your captain.
6. **Scope changes go through the leader.**
