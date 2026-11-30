import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ml.features import FEATURE_COLUMNS, build_training_frame  # noqa: E402
from app.ml.forecaster import _metrics, train, wape  # noqa: E402

SOURCE = "https://www.kaggle.com/competitions/store-sales-time-series-forecasting/data"
PERISHABLES = ["DAIRY", "BREAD/BAKERY", "PRODUCE", "EGGS", "MEATS", "POULTRY", "SEAFOOD", "DELI"]
HOLIDAY_TYPES = {"Holiday", "Transfer", "Additional", "Bridge"}
ROOT = Path(__file__).resolve().parents[2]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def holiday_dates(holidays: pd.DataFrame, city: str, state: str) -> set:
    h = holidays[holidays["type"].isin(HOLIDAY_TYPES)]
    h = h[~h["transferred"].astype(str).str.lower().eq("true")]
    local = (h["locale"] == "National") | (h["locale_name"] == city) | (h["locale_name"] == state)
    return set(pd.to_datetime(h.loc[local, "date"]).dt.normalize())


def build_dataset(train_csv: Path, holidays_csv: Path, stores_csv: Path, store: int,
                  families: list[str], start: str) -> pd.DataFrame:
    raw = pd.read_csv(train_csv, parse_dates=["date"])
    stores = pd.read_csv(stores_csv)
    row = stores.loc[stores["store_nbr"] == store]
    if row.empty:
        raise SystemExit(f"store {store} not found in {stores_csv}")
    city, state = row.iloc[0]["city"], row.iloc[0]["state"]

    sub = raw[(raw["store_nbr"] == store) & raw["family"].isin(families) & (raw["date"] >= start)]
    if sub.empty:
        raise SystemExit("no rows for that store, families and start date")

    days = pd.date_range(sub["date"].min(), sub["date"].max(), freq="D")
    grid = pd.MultiIndex.from_product([days, families], names=["date", "family"]).to_frame(index=False)
    df = grid.merge(sub[["date", "family", "sales", "onpromotion"]], on=["date", "family"], how="left")
    closed = df["sales"].isna()
    df = df.fillna({"sales": 0.0, "onpromotion": 0})

    hol = holiday_dates(pd.read_csv(holidays_csv), city, state)
    out = pd.DataFrame({
        "date": df["date"].dt.strftime("%Y-%m-%d"),
        "sku": df["family"],
        "quantity": df["sales"].round(3),
        "on_promo": (df["onpromotion"] > 0).astype(int),
        "is_holiday": (df["date"].isin(hol) | closed).astype(int),
    })
    out = out.sort_values(["date", "sku"]).reset_index(drop=True)
    out.attrs.update(city=city, state=state, closed_days=int(closed.sum() // len(families)))
    return out


def split_metrics(sales: pd.DataFrame, test_days: int) -> dict:
    model, metrics = train(sales, test_days=test_days)
    frame = build_training_frame(sales)
    cutoff = frame["date"].max() - pd.Timedelta(days=test_days)
    tr = frame[frame["date"] <= cutoff]
    te = frame[frame["date"] > cutoff]
    metrics["train_fit"] = _metrics(tr["quantity"], model.predict(tr[FEATURE_COLUMNS]))
    metrics["moving_avg_7"] = _metrics(te["quantity"], te["roll_mean_7"])
    metrics["test_period"] = [te["date"].min().date().isoformat(), te["date"].max().date().isoformat()]
    metrics["train_period"] = [tr["date"].min().date().isoformat(), tr["date"].max().date().isoformat()]
    return metrics


def backtest(sales: pd.DataFrame, folds: int, fold_days: int) -> list[dict]:
    dates = pd.to_datetime(sales["date"])
    end = dates.max()
    results = []
    for k in range(folds, 0, -1):
        stop = end - pd.Timedelta(days=(k - 1) * fold_days)
        part = sales[dates <= stop]
        _, m = train(part, test_days=fold_days)
        frame = build_training_frame(part)
        te = frame[frame["date"] > frame["date"].max() - pd.Timedelta(days=fold_days)]
        results.append({
            "test_from": te["date"].min().date().isoformat(),
            "test_to": te["date"].max().date().isoformat(),
            "model_wape": m["model"]["wape"],
            "naive_lag7_wape": m["naive_lag7"]["wape"],
            "moving_avg_7_wape": round(wape(te["quantity"], te["roll_mean_7"]), 2),
        })
    return results


def to_markdown(r: dict) -> str:
    m = r["holdout"]
    rows = [
        ("Naive: same day last week", m["naive_lag7"]),
        ("7-day moving average", m["moving_avg_7"]),
        ("FreshTrack model, promotions and holidays known", m["model"]),
        ("FreshTrack model as served (promotions and holidays unknown)", m["model_as_served"]),
    ]
    lines = [
        "# FreshTrack model on real data (Corporacion Favorita, Kaggle)",
        "",
        f"Run: {r['run_at']}",
        "",
        "## Data",
        "",
        f"- Source: {r['source']}",
        f"- File: `{r['input']['train_csv']}`, {r['input']['train_rows']:,} rows,"
        f" SHA-256 `{r['input']['train_sha256']}`",
        f"- Subset: store {r['subset']['store']} ({r['subset']['city']}),"
        f" families {', '.join(r['subset']['families'])}",
        f"- Period: {r['subset']['from']} to {r['subset']['to']}, {r['subset']['rows']:,} rows,"
        f" {r['subset']['zero_share_pct']}% zero-sales rows (store closed)",
        f"- Subset file: `{r['subset']['file']}`, SHA-256 `{r['subset']['sha256']}`",
        "",
        "## Hold-out test (data the model never saw during training)",
        "",
        f"Train {m['train_period'][0]} to {m['train_period'][1]} ({m['train_rows']:,} rows); "
        f"test {m['test_period'][0]} to {m['test_period'][1]} ({m['test_rows']:,} rows).",
        "",
        "| Forecast | MAE | RMSE | WAPE (%) |",
        "| --- | --- | --- | --- |",
    ]
    lines += [f"| {name} | {v['mae']} | {v['rmse']} | {v['wape']} |" for name, v in rows]
    lines += [
        "",
        f"Error on the training rows themselves: WAPE {m['train_fit']['wape']}% "
        f"(test WAPE {m['model']['wape']}%).",
        "",
        "## Per family (as served)",
        "",
        "| Family | WAPE (%) |",
        "| --- | --- |",
    ]
    lines += [f"| {k} | {v} |" for k, v in sorted(m["holdout_wape_by_sku"].items(), key=lambda kv: kv[1])]
    lines += [
        "",
        "## Rolling backtest (model retrained before each test window)",
        "",
        "| Test window | Model WAPE (%) | Naive WAPE (%) | 7-day MA WAPE (%) |",
        "| --- | --- | --- | --- |",
    ]
    lines += [f"| {b['test_from']} to {b['test_to']} | {b['model_wape']} | {b['naive_lag7_wape']} |"
              f" {b['moving_avg_7_wape']} |" for b in r["backtest"]]
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description="Evaluate the FreshTrack forecaster on Kaggle Favorita store sales")
    p.add_argument("--train", required=True, help="Kaggle train.csv")
    p.add_argument("--holidays", required=True, help="Kaggle holidays_events.csv")
    p.add_argument("--stores", required=True, help="Kaggle stores.csv")
    p.add_argument("--store", type=int, default=44)
    p.add_argument("--families", nargs="*", default=PERISHABLES)
    p.add_argument("--start", default="2014-01-01")
    p.add_argument("--test-days", type=int, default=60)
    p.add_argument("--folds", type=int, default=4)
    p.add_argument("--fold-days", type=int, default=28)
    p.add_argument("--subset-out", default=str(ROOT / "backend" / "data" / "real" / "favorita_store44_perishables.csv"))
    p.add_argument("--out", default=str(ROOT / "results" / "real_data_evaluation"))
    args = p.parse_args()

    train_csv = Path(args.train)
    print(f"hashing {train_csv} ...")
    train_sha = sha256(train_csv)
    train_rows = sum(1 for _ in open(train_csv, encoding="utf-8")) - 1

    sales = build_dataset(train_csv, Path(args.holidays), Path(args.stores), args.store, args.families, args.start)
    subset = Path(args.subset_out)
    subset.parent.mkdir(parents=True, exist_ok=True)
    sales.to_csv(subset, index=False, lineterminator="\n")

    print("training and testing on the hold-out period ...")
    holdout = split_metrics(sales, args.test_days)
    holdout.pop("reference_distribution", None)
    print(f"rolling backtest, {args.folds} windows of {args.fold_days} days ...")
    folds = backtest(sales, args.folds, args.fold_days)

    result = {
        "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": SOURCE,
        "input": {"train_csv": train_csv.name, "train_rows": train_rows, "train_sha256": train_sha},
        "subset": {
            "store": args.store, "city": sales.attrs["city"], "families": args.families,
            "from": sales["date"].min(), "to": sales["date"].max(), "rows": int(len(sales)),
            "zero_share_pct": round(float((sales["quantity"] == 0).mean() * 100), 2),
            "closed_days_filled": sales.attrs["closed_days"],
            "file": subset.relative_to(ROOT).as_posix() if subset.is_relative_to(ROOT) else str(subset),
            "sha256": sha256(subset),
        },
        "holdout": holdout,
        "backtest": folds,
        "backtest_mean_model_wape": round(float(np.mean([f["model_wape"] for f in folds])), 2),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps(result, indent=2))
    md = to_markdown(result)
    out.with_suffix(".md").write_text(md, encoding="utf-8")
    print()
    print(md)
    print(f"written: {out.with_suffix('.json')} and {out.with_suffix('.md')}")


if __name__ == "__main__":
    main()
