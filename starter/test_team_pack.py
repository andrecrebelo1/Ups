import pandas as pd

from make_team_pack import make_pack


def _clean(tmp_path):
    c = tmp_path / "clean"
    c.mkdir()
    months = pd.date_range("2025-01-01", periods=6, freq="MS")
    rows = [(m, cu, 1, 10.0, 100.0) for m in months for cu in ("C-0001", "OTHER")]
    pd.DataFrame(rows, columns=["month", "customer", "service_level", "pieces", "revenue"]).to_csv(c / "cube.csv", index=False)
    pd.DataFrame([(m, cu, "SL01", 10.0, 100.0) for m in months for cu in ("C-0001", "OTHER")],
                 columns=["month", "customer", "service_code", "pieces", "revenue"]).to_csv(c / "cube_codes.csv", index=False)
    pd.DataFrame({"month": months, "pieces": 20.0, "revenue": 200.0}).to_csv(c / "totals_monthly.csv", index=False)
    pd.DataFrame({"month": months.strftime("%Y-%m"), "days_observed": 20}).to_csv(c / "calendar.csv", index=False)
    (c / "cleaning_report.txt").write_text("report", encoding="utf-8")
    (c / "customer_map.csv").write_text("customer,account\nC-0001,SECRET NAME\n", encoding="utf-8")
    return c


def test_pack_cuts_hidden_months_and_never_ships_the_key(tmp_path):
    c = _clean(tmp_path)
    info = make_pack(c, tmp_path / "pack", holdout_months=2, leader_dir=tmp_path / "leader")
    assert info["history_through"] == "2025-04" and info["full_data_through"] == "2025-06"
    for n in ("cube.csv", "cube_codes.csv", "totals_monthly.csv"):
        d = pd.read_csv(tmp_path / "pack" / n)
        assert d["month"].max() == "2025-04-01", n
    names = {p.name for p in (tmp_path / "pack").iterdir()}
    assert "customer_map.csv" not in names and "holdout_secret.csv" not in names
    assert "SECRET NAME" not in "".join(p.read_text() for p in (tmp_path / "pack").iterdir())
    assert len(pd.read_csv(tmp_path / "pack" / "calendar.csv")) == 6          # calendar keeps all months
    hold = pd.read_csv(tmp_path / "leader" / "holdout_secret.csv")
    assert sorted(hold["month"].unique()) == ["2025-05-01", "2025-06-01"]      # the leader keeps the hidden months
