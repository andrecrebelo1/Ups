# teams/: your workspace

Three teams, three folders. **Only edit your own folder.** Plan and rules: [docs/11-three-teams-bakeoff.md](../docs/11-three-teams-bakeoff.md).

| Folder | Team | Main bet |
|---|---|---|
| `t1/` | T1 Statistics | The best classical forecast |
| `t2/` | T2 ML | A global ML model across customers and levels |
| `t3/` | T3 Signals & product | The best signals and the clearest demo |
| `_template/` | (read-only) | The working starting point |

## Quick start (everyone)
```bash
git switch -c team-tN          # once: your team branch (team-t1, team-t2 or team-t3)
python teams/tN/run.py team-data/cube.csv outputs/tN    # REAL cleaned data (history to 2026-06); replace N with 1, 2 or 3
# no data? python starter/synth_customers.py  -> SIMULATED cube in data/cube.csv
```
Then improve **your** `teams/tN/` (copy modules from `starter/` into it; never edit `starter/`).

## The contract
`python teams/tN/run.py CUBE.csv OUT_DIR` must write `forecast.csv`, `accuracy.csv`, `signals.json` in OUT_DIR (columns and keys in the plan). Keep that command working at all times: the leader runs it for the merge.

## Rules
- No raw files and no other real data in git: the ONLY data in git is `team-data/` (private repo). `data/` and `outputs/` are git-ignored. Read your `teams/tN/CLAUDE.md`.
- Commit small and often: `git add teams/tN && git commit -m "T2: what I did"`, then `git push -u origin team-tN` (your team branch). Guide: [docs/13](../docs/13-connect-claude-and-upload.md).
- Blocked more than 10 minutes? Tell your captain.
