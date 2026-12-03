# teams/: only the starting template remains

We are one team (no sub-teams). `_template/run.py` is a working entry point that calls the shared baseline.

Copy it to your own folder and improve your copy:
```bash
mkdir work/NAME && copy teams\_template\run.py work\NAME\run.py      # PowerShell:  Copy-Item teams\_template\run.py work\NAME\run.py
python work/NAME/run.py data/cube.csv outputs/NAME
```
Do not edit `starter/`: copy the module you want to change into `work/NAME/`. Guide: [../docs/13-connect-claude-and-upload.md](../docs/13-connect-claude-and-upload.md).
