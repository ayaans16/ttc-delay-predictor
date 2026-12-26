"""Turn the incident log into a station x hour table with a yes/no delay label.

The TTC data only lists delays that happened. To learn "how likely is a delay",
every station-hour in service gets a row, and the label says whether that
hour had a delay of at least `threshold` minutes.
"""

import numpy as np
import pandas as pd

SERVICE_HOURS = [h for h in range(24) if h not in (2, 3, 4)]  # subway is closed ~2am-5am
SERVICE_HOURS_ORDERED = list(range(5, 24)) + [0, 1]  # a service day runs 5am to 2am
FEATURES = ["station_id", "line_id", "hour", "weekday", "month", "is_weekend", "rate_station_hour", "rate_station"]
CATEGORICAL = ["station_id", "line_id"]


def busy_stations(incidents: pd.DataFrame, min_incidents: int) -> list[str]:
    counts = incidents["station"].value_counts()
    return sorted(counts[counts >= min_incidents].index)


def station_lines(incidents: pd.DataFrame) -> dict[str, str]:
    known = incidents[incidents["line"].isin(["YU", "BD", "SHP", "SRT"])]
    return known.groupby("station")["line"].agg(lambda s: s.mode().iat[0]).to_dict()


def build_panel(incidents: pd.DataFrame, stations: list[str], threshold: int) -> pd.DataFrame:
    inc = incidents[incidents["station"].isin(stations)].copy()
    inc["date"] = inc["timestamp"].dt.normalize()
    inc["hour"] = inc["timestamp"].dt.hour
    delayed = inc[inc["min_delay"] >= threshold]
    hits = delayed.groupby(["station", "date", "hour"]).size().rename("n").reset_index()

    dates = pd.date_range(inc["date"].min(), inc["date"].max(), freq="D")
    grid = pd.MultiIndex.from_product([stations, dates, SERVICE_HOURS], names=["station", "date", "hour"])
    panel = pd.DataFrame(index=grid).reset_index()
    panel = panel.merge(hits, on=["station", "date", "hour"], how="left")
    panel["delayed"] = (panel["n"].fillna(0) > 0).astype(np.int8)
    panel = panel.drop(columns="n")

    panel["weekday"] = panel["date"].dt.weekday.astype(np.int8)
    panel["month"] = panel["date"].dt.month.astype(np.int8)
    panel["is_weekend"] = (panel["weekday"] >= 5).astype(np.int8)
    panel["hour"] = panel["hour"].astype(np.int8)
    return panel


def fit_rates(train: pd.DataFrame) -> dict:
    """Historical delay rates, learned from the training period only."""
    global_rate = float(train["delayed"].mean())
    by_station = train.groupby("station")["delayed"].mean()
    by_station_hour = train.groupby(["station", "hour"])["delayed"].mean()
    by_cell = train.groupby(["station", "hour", "is_weekend"])["delayed"].mean()
    return {
        "global": global_rate,
        "station": by_station.to_dict(),
        "station_hour": {f"{s}|{h}": v for (s, h), v in by_station_hour.items()},
        "cell": {f"{s}|{h}|{w}": v for (s, h, w), v in by_cell.items()},
    }


def add_rate_features(panel: pd.DataFrame, rates: dict) -> pd.DataFrame:
    out = panel.copy()
    g = rates["global"]
    out["rate_station"] = out["station"].map(rates["station"]).fillna(g)
    key = out["station"] + "|" + out["hour"].astype(str)
    out["rate_station_hour"] = key.map(rates["station_hour"]).fillna(out["rate_station"])
    return out


def baseline_predict(panel: pd.DataFrame, rates: dict) -> np.ndarray:
    """The number to beat: average delay rate for that station, hour and weekday/weekend."""
    key = panel["station"] + "|" + panel["hour"].astype(str) + "|" + panel["is_weekend"].astype(str)
    fallback = add_rate_features(panel, rates)["rate_station_hour"]
    return key.map(rates["cell"]).fillna(fallback).to_numpy()


def encode(panel: pd.DataFrame, stations: list[str], lines: dict[str, str]) -> pd.DataFrame:
    out = panel.copy()
    station_index = {s: i for i, s in enumerate(stations)}
    line_index = {"YU": 0, "BD": 1, "SHP": 2, "SRT": 3}
    out["station_id"] = out["station"].map(station_index).astype(np.int16)
    out["line_id"] = out["station"].map(lines).map(line_index).fillna(4).astype(np.int8)
    return out
