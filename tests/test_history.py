"""The API computes history features one row at a time; training computes them for the whole table.
Both must give the same numbers."""

import numpy as np
import pandas as pd

from ttc import features as F


def make_incidents(seed=1):
    rng = np.random.default_rng(seed)
    stations = ["UNION", "KING", "KIPLING", "JANE"]
    lines = {"UNION": "YU", "KING": "YU", "KIPLING": "BD", "JANE": "BD"}
    ts = pd.Timestamp("2024-03-01") + pd.to_timedelta(rng.integers(0, 14 * 24 * 60, 600), unit="m")
    df = pd.DataFrame({
        "timestamp": ts,
        "station": rng.choice(stations, 600),
        "min_delay": rng.choice([0, 3, 5, 8, 12], 600),
    })
    df["line"] = df["station"].map(lines)
    return df.sort_values("timestamp").reset_index(drop=True), stations, lines


def test_history_matches_between_training_and_api():
    inc, stations, lines = make_incidents()
    table = F.hourly_delays(inc, stations, threshold=5)
    panel = F.add_history_features(F.build_panel(inc, stations, threshold=5), table, lines)

    sample = panel.sample(200, random_state=0)
    sample = sample[sample["date"] >= pd.Timestamp("2024-03-02")]  # needs a full day of history
    for _, row in sample.iterrows():
        ts = row["date"] + pd.Timedelta(hours=int(row["hour"]))
        single = F.history_at(table, lines, row["station"], ts)
        for k in F.HISTORY_FEATURES:
            assert single[k] == row[k], (k, row["station"], ts)


def test_history_uses_only_the_past():
    inc, stations, lines = make_incidents()
    table = F.hourly_delays(inc, stations, threshold=5)
    ts = pd.Timestamp("2024-03-05 12:00")
    before = F.history_at(table, lines, "UNION", ts)
    table.loc[ts, "UNION"] += 50  # a burst in the hour being predicted
    assert F.history_at(table, lines, "UNION", ts) == before
