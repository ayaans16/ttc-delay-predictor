"""Turn the incident log into a station x hour table with a yes/no delay label.

The TTC data only lists delays that happened. To learn "how likely is a delay",
every station-hour in service gets a row, and the label says whether that
hour had a delay of at least `threshold` minutes.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SERVICE_HOURS = [h for h in range(24) if h not in (2, 3, 4)]  # subway is closed ~2am-5am
SERVICE_HOURS_ORDERED = list(range(5, 24)) + [0, 1]  # a service day runs 5am to 2am
CALENDAR_FEATURES = ["station_id", "line_id", "hour", "weekday", "month", "is_weekend",
                     "rate_station_hour", "rate_station"]
HISTORY_FEATURES = ["station_prev3", "station_prev24", "line_prev1", "line_prev3", "system_prev1"]
FEATURES = CALENDAR_FEATURES + HISTORY_FEATURES
CATEGORICAL = ["station_id", "line_id"]


def busy_stations(incidents: pd.DataFrame, min_incidents: int, active_since=None) -> list[str]:
    """Stations with enough history. With active_since, also drop stations that have
    gone quiet since then (e.g. Line 3 Scarborough, closed in 2023)."""
    counts = incidents["station"].value_counts()
    keep = set(counts[counts >= min_incidents].index)
    if active_since is not None:
        keep &= set(incidents.loc[incidents["timestamp"] >= active_since, "station"])
    return sorted(keep)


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


# --- Recent history -----------------------------------------------------------
# Delays cluster: a signal fault or a busy rush hour causes several in a row.
# These features count delays in the hours just before each station-hour,
# using only the past, so nothing leaks from the hour being predicted.

def hourly_delays(incidents: pd.DataFrame, stations: list[str], threshold: int) -> pd.DataFrame:
    """Hours x stations table: number of delays of `threshold`+ minutes starting in each hour."""
    inc = incidents[incidents["station"].isin(stations) & (incidents["min_delay"] >= threshold)]
    start = incidents["timestamp"].min().normalize()
    end = incidents["timestamp"].max().normalize() + pd.Timedelta(hours=23)
    hours = pd.date_range(start, end, freq="h")
    table = (inc.groupby([inc["timestamp"].dt.floor("h"), "station"]).size()
             .unstack(fill_value=0)
             .reindex(index=hours, columns=stations, fill_value=0))
    return table.astype(np.int16)


def line_totals(table: pd.DataFrame, lines: dict[str, str]) -> pd.DataFrame:
    return table.T.groupby(lambda s: lines.get(s, "OTHER")).sum().T


def previous(table, hours: int):
    """Sum over the `hours` hours before each hour (the hour itself is excluded)."""
    return table.rolling(hours, min_periods=1).sum().shift(1).fillna(0)


def add_history_features(panel: pd.DataFrame, table: pd.DataFrame, lines: dict[str, str]) -> pd.DataFrame:
    out = panel.copy()
    out["ts"] = out["date"] + pd.to_timedelta(out["hour"].astype(int), unit="h")
    out["line"] = out["station"].map(lines).fillna("OTHER")

    by_line = line_totals(table, lines)
    station_level = pd.DataFrame({
        "station_prev3": previous(table, 3).stack(),
        "station_prev24": previous(table, 24).stack(),
    })
    station_level.index.names = ["ts", "station"]
    line_level = pd.DataFrame({
        "line_prev1": previous(by_line, 1).stack(),
        "line_prev3": previous(by_line, 3).stack(),
    })
    line_level.index.names = ["ts", "line"]
    system = previous(table.sum(axis=1), 1).rename("system_prev1")
    system.index.name = "ts"

    out = out.merge(station_level.reset_index(), on=["ts", "station"], how="left")
    out = out.merge(line_level.reset_index(), on=["ts", "line"], how="left")
    out = out.merge(system.reset_index(), on="ts", how="left")
    out[HISTORY_FEATURES] = out[HISTORY_FEATURES].fillna(0).astype(np.float32)
    return out.drop(columns=["ts", "line"])


def history_at(table: pd.DataFrame, lines: dict[str, str], station: str, ts: pd.Timestamp) -> dict | None:
    """The same history features for a single station and hour, or None if outside the records."""
    ts = pd.Timestamp(ts).floor("h")
    if ts - pd.Timedelta(hours=24) < table.index[0] or ts - pd.Timedelta(hours=1) > table.index[-1]:
        return None
    line = lines.get(station, "OTHER")
    line_cols = [s for s in table.columns if lines.get(s, "OTHER") == line]

    def window(cols, hours):
        return float(table.loc[ts - pd.Timedelta(hours=hours): ts - pd.Timedelta(hours=1), cols].to_numpy().sum())

    return {
        "station_prev3": window([station], 3),
        "station_prev24": window([station], 24),
        "line_prev1": window(line_cols, 1),
        "line_prev3": window(line_cols, 3),
        "system_prev1": window(list(table.columns), 1),
    }
