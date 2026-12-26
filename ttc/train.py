"""Train the delay model, compare it with the baseline on the most recent year, and save both."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

from ttc import features as F
from ttc.clean import CLEAN_PATH, ROOT

MODEL_PATH = ROOT / "models" / "model.joblib"
REPORT_PATH = ROOT / "models" / "report.json"


def metrics(y, p) -> dict:
    p = p.clip(1e-6, 1 - 1e-6)
    return {
        "roc_auc": round(float(roc_auc_score(y, p)), 4),
        "pr_auc": round(float(average_precision_score(y, p)), 4),
        "brier": round(float(brier_score_loss(y, p)), 5),
        "log_loss": round(float(log_loss(y, p)), 5),
    }


def top_k_hit_rate(y, p, frac=0.05) -> float:
    """Of the 5% of station-hours flagged as riskiest, how many actually had a delay?"""
    k = max(1, int(len(p) * frac))
    idx = p.argsort()[::-1][:k]
    return round(float(y[idx].mean()), 4)


def make_model(columns: list[str]) -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(
        categorical_features=[columns.index(c) for c in F.CATEGORICAL if c in columns],
        learning_rate=0.06,
        max_iter=400,
        max_leaf_nodes=31,
        l2_regularization=1.0,
        early_stopping=True,
        validation_fraction=0.1,
        random_state=0,
    )


def scores(y, p) -> dict:
    return {**metrics(y, p), "top5pct_hit_rate": top_k_hit_rate(y, p)}


def run(threshold: int, min_incidents: int, test_days: int, since: str | None):
    incidents = pd.read_csv(CLEAN_PATH, parse_dates=["timestamp"])
    if since:
        incidents = incidents[incidents["timestamp"] >= since]

    recent = incidents["timestamp"].max() - pd.Timedelta(days=test_days)
    stations = F.busy_stations(incidents, min_incidents, active_since=recent)
    lines = F.station_lines(incidents)
    table = F.hourly_delays(incidents, stations, threshold)
    panel = F.build_panel(incidents, stations, threshold)
    panel = F.add_history_features(panel, table, lines)

    cutoff = panel["date"].max() - pd.Timedelta(days=test_days)
    train = panel[panel["date"] <= cutoff]
    test = panel[panel["date"] > cutoff]

    rates = F.fit_rates(train)
    train_x = F.encode(F.add_rate_features(train, rates), stations, lines)
    test_x = F.encode(F.add_rate_features(test, rates), stations, lines)
    y_train = train_x["delayed"]
    y = test_x["delayed"].to_numpy()

    calendar = make_model(F.CALENDAR_FEATURES).fit(train_x[F.CALENDAR_FEATURES], y_train)
    model = make_model(F.FEATURES).fit(train_x[F.FEATURES], y_train)

    p_base = F.baseline_predict(test, rates)
    p_cal = calendar.predict_proba(test_x[F.CALENDAR_FEATURES])[:, 1]
    p_model = model.predict_proba(test_x[F.FEATURES])[:, 1]

    report = {
        "threshold_minutes": threshold,
        "stations": len(stations),
        "train_period": [f"{train['date'].min():%Y-%m-%d}", f"{train['date'].max():%Y-%m-%d}"],
        "test_period": [f"{test['date'].min():%Y-%m-%d}", f"{test['date'].max():%Y-%m-%d}"],
        "train_rows": int(len(train)),
        "test_rows": int(len(test)),
        "test_delay_rate": round(float(y.mean()), 4),
        "baseline": scores(y, p_base),
        "calendar_model": scores(y, p_cal),
        "model": scores(y, p_model),
    }

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "stations": stations, "lines": lines, "rates": rates,
                 "history": table, "threshold": threshold, "report": report}, MODEL_PATH)
    REPORT_PATH.write_text(json.dumps(report, indent=2))
    return report


def print_report(r: dict):
    print(f"\nDelay of {r['threshold_minutes']}+ min | {r['stations']} stations")
    print(f"train {r['train_period'][0]} to {r['train_period'][1]} ({r['train_rows']:,} station-hours)")
    print(f"test  {r['test_period'][0]} to {r['test_period'][1]} ({r['test_rows']:,} station-hours)")
    print(f"delays in test period: {r['test_delay_rate']:.2%} of station-hours\n")
    print(f"{'':10}{'ROC AUC':>9}{'PR AUC':>9}{'Brier':>10}{'Log loss':>10}{'Top 5% hits':>13}")
    names = {"baseline": "baseline", "calendar_model": "calendar", "model": "+history"}
    for key, name in names.items():
        m = r[key]
        print(f"{name:10}{m['roc_auc']:>9.3f}{m['pr_auc']:>9.3f}{m['brier']:>10.5f}"
              f"{m['log_loss']:>10.5f}{m['top5pct_hit_rate']:>13.1%}")
    gain = r["model"]["pr_auc"] / r["baseline"]["pr_auc"] - 1
    print(f"\nPR AUC vs baseline: {gain:+.1%}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--threshold", type=int, default=5, help="minutes of delay that count as 'delayed'")
    ap.add_argument("--min-incidents", type=int, default=50, help="drop stations with fewer incidents")
    ap.add_argument("--test-days", type=int, default=365)
    ap.add_argument("--since", default=None, help="only use data from this date on, e.g. 2019-01-01")
    a = ap.parse_args()
    print_report(run(a.threshold, a.min_incidents, a.test_days, a.since))
