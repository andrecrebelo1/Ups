"""Team entry point. THE CONTRACT: the leader runs   python teams/tN/run.py CUBE.csv OUT_DIR   on identical input for every team.

It must write to OUT_DIR:
  forecast.csv   month, customer, service_level, pieces, revenue          (future months only)
  accuracy.csv   level, model_wape, naive_wape
  signals.json   keys: periods, movers{growers,decliners,pct_trap}, switchers, watchlist, bridge_totals,
                 forecast_accuracy, correction_loop, facts, briefs, brief_check      (add keys freely, never rename these)

This template just calls the shared baseline. Copy this folder to teams/tN/ and replace the parts your team improves.
Do NOT edit starter/: copy the module you want to change into your own folder and change it there.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "starter"))
from run_all import main  # noqa: E402

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
