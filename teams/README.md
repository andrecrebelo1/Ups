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
git pull --rebase
python starter/synth_customers.py                  # simulated cube -> data/cube.csv
python teams/tN/run.py data/cube.csv outputs/tN    # runs the baseline for your team (replace N)
```
Then improve **your** `teams/tN/` (copy modules from `starter/` into it; never edit `starter/`).

## The contract
`python teams/tN/run.py CUBE.csv OUT_DIR` must write `forecast.csv`, `accuracy.csv`, `signals.json` in OUT_DIR (columns and keys in the plan). Keep that command working at all times: the leader runs it for the merge.

## Rules
- No real data and no raw files in git. `data/` and `outputs/` are git-ignored.
- Commit small and often: `git add -A && git commit -m "T2: what I did"`, then `git pull --rebase && git push`.
- Blocked more than 10 minutes? Tell your captain.
