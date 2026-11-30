import json
import sys

import pandas as pd
import pytest

from scripts import evaluate_real_data as ev

CLOSED_DAY = "2026-03-15"


@pytest.fixture()
def kaggle_files(tmp_path, sales_df):
    names = {sku: fam for sku, fam in zip(sorted(sales_df["sku"].unique()), ev.PERISHABLES, strict=True)}
    df = sales_df.assign(family=sales_df["sku"].map(names), store_nbr=44)
    df = df[df["date"] != CLOSED_DAY]
    raw = pd.DataFrame({
        "id": range(len(df)),
        "date": df["date"],
        "store_nbr": df["store_nbr"],
        "family": df["family"],
        "sales": df["quantity"].astype(float),
        "onpromotion": df["on_promo"] * 3,
    })
    other = raw.head(5).assign(store_nbr=1)
    train = tmp_path / "train.csv"
    pd.concat([raw, other]).to_csv(train, index=False)
    holidays = tmp_path / "holidays_events.csv"
    pd.DataFrame([
        {"date": "2026-01-01", "type": "Holiday", "locale": "National", "locale_name": "Ecuador",
         "description": "Primer dia del ano", "transferred": False},
        {"date": "2026-02-10", "type": "Holiday", "locale": "Local", "locale_name": "Quito",
         "description": "Fundacion", "transferred": False},
        {"date": "2026-03-10", "type": "Holiday", "locale": "Local", "locale_name": "Guayaquil",
         "description": "Other city", "transferred": False},
        {"date": "2026-04-10", "type": "Holiday", "locale": "National", "locale_name": "Ecuador",
         "description": "Moved away", "transferred": True},
        {"date": "2026-05-10", "type": "Work Day", "locale": "National", "locale_name": "Ecuador",
         "description": "Recovery", "transferred": False},
    ]).to_csv(holidays, index=False)
    stores = tmp_path / "stores.csv"
    pd.DataFrame([{"store_nbr": 44, "city": "Quito", "state": "Pichincha", "type": "A", "cluster": 5},
                  {"store_nbr": 1, "city": "Quito", "state": "Pichincha", "type": "D", "cluster": 13}]
                 ).to_csv(stores, index=False)
    return train, holidays, stores, df


def test_holiday_dates_keep_national_and_local_only(kaggle_files):
    _, holidays, _, _ = kaggle_files
    days = ev.holiday_dates(pd.read_csv(holidays), "Quito", "Pichincha")
    assert {d.strftime("%Y-%m-%d") for d in days} == {"2026-01-01", "2026-02-10"}


def test_build_dataset_fills_closed_days_and_maps_columns(kaggle_files):
    train, holidays, stores, df = kaggle_files
    out = ev.build_dataset(train, holidays, stores, 44, ev.PERISHABLES, "2000-01-01")
    assert list(out.columns) == ["date", "sku", "quantity", "on_promo", "is_holiday"]
    assert len(out) == out["date"].nunique() * len(ev.PERISHABLES)
    assert out.attrs["closed_days"] == 1
    closed = out[out["date"] == CLOSED_DAY]
    assert closed["quantity"].eq(0).all() and closed["is_holiday"].eq(1).all()
    assert out.loc[out["date"] == "2026-02-10", "is_holiday"].eq(1).all()
    assert out.loc[out["date"] == "2026-03-10", "is_holiday"].eq(0).all()
    assert set(out["on_promo"].unique()) <= {0, 1}


def test_build_dataset_rejects_unknown_store(kaggle_files):
    train, holidays, stores, _ = kaggle_files
    with pytest.raises(SystemExit):
        ev.build_dataset(train, holidays, stores, 99, ev.PERISHABLES, "2000-01-01")


def test_build_dataset_rejects_empty_selection(kaggle_files):
    train, holidays, stores, _ = kaggle_files
    with pytest.raises(SystemExit):
        ev.build_dataset(train, holidays, stores, 44, ["BOOKS"], "2000-01-01")


def test_main_writes_results_and_subset(kaggle_files, tmp_path, monkeypatch, capsys):
    train, holidays, stores, _ = kaggle_files
    subset, out = tmp_path / "subset.csv", tmp_path / "res" / "real"
    monkeypatch.setattr(sys, "argv", [
        "evaluate_real_data.py", "--train", str(train), "--holidays", str(holidays), "--stores", str(stores),
        "--start", "2000-01-01", "--test-days", "30", "--folds", "2", "--fold-days", "14",
        "--subset-out", str(subset), "--out", str(out)])
    ev.main()
    result = json.loads(out.with_suffix(".json").read_text())
    assert result["input"]["train_sha256"] == ev.sha256(train)
    assert result["subset"]["sha256"] == ev.sha256(subset)
    assert len(result["backtest"]) == 2
    assert {"model", "naive_lag7", "moving_avg_7", "train_fit"} <= set(result["holdout"])
    md = out.with_suffix(".md").read_text(encoding="utf-8")
    assert "Hold-out test" in md and "Rolling backtest" in md
    assert "written:" in capsys.readouterr().out
