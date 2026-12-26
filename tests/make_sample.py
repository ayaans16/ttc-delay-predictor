"""Write fake TTC delay files in the same format as the real ones, for testing the pipeline offline."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

STATIONS = {
    "UNION STATION": ("YU", 3.0), "BLOOR STATION": ("YU", 2.6), "YONGE BD STATION": ("BD", 2.2),
    "ST GEORGE YUS STATION": ("YU", 1.8), "KENNEDY BD STATION": ("BD", 2.0), "FINCH STATION": ("YU", 1.9),
    "KIPLING STATION": ("BD", 1.5), "SPADINA YUS STATION": ("YU", 1.0), "DUNDAS STATION": ("YU", 1.4),
    "EGLINTON STATION": ("YU", 1.6), "SHEPPARD-YONGE STATION": ("YU", 1.2), "DON MILLS STATION": ("SHP", 0.6),
    "LAWRENCE WEST STATION": ("YU", 0.8), "VAUGHAN MC STATION": ("YU", 0.9), "DUFFERIN STATION": ("BD", 0.9),
    "BROADVIEW STATION": ("BD", 0.8), "OSGOODE STATION": ("YU", 0.7), "MAIN STREET STATION": ("BD", 0.7),
}
CODES = ["MUPAA", "SUDP", "MUIS", "PUOPO", "MUSC", "EUDO", "MUATC", "TUSC"]
HOUR_SHAPE = np.array([0.4, 0.2, 0, 0, 0, 0.5, 1.2, 2.2, 2.6, 1.6, 1.0, 1.0, 1.1, 1.1, 1.2, 1.6,
                       2.3, 2.6, 1.8, 1.2, 1.0, 0.9, 0.7, 0.5])


def make_year(year: int, rng: np.random.Generator) -> pd.DataFrame:
    days = pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="D")
    names = list(STATIONS)
    weights = np.array([STATIONS[n][1] for n in names])
    rows = []
    for d in days:
        weekend = d.weekday() >= 5
        winter = d.month in (12, 1, 2)
        n = rng.poisson(48 * (0.6 if weekend else 1.0) * (1.25 if winter else 1.0))
        hour_p = HOUR_SHAPE * (np.where(np.arange(24) < 10, 0.7, 1.0) if weekend else 1.0)
        hours = rng.choice(24, size=n, p=hour_p / hour_p.sum())
        stations = rng.choice(len(names), size=n, p=weights / weights.sum())
        for h, s in zip(hours, stations):
            name = names[s]
            line, _ = STATIONS[name]
            rush = h in (7, 8, 16, 17)
            delay = 0 if rng.random() < 0.35 else int(rng.gamma(2.0, 3.5 if rush else 2.5))
            rows.append({
                "Date": d,
                "Time": f"{h:02d}:{rng.integers(0, 60):02d}",
                "Day": d.strftime("%A"),
                "Station": name.title() if rng.random() < 0.1 else name,
                "Code": rng.choice(CODES),
                "Min Delay": delay,
                "Min Gap": delay + int(rng.integers(0, 6)) if delay else 0,
                "Bound": rng.choice(["N", "S", "E", "W"]),
                "Line": line,
                "Vehicle": int(rng.integers(5000, 6200)),
            })
    return pd.DataFrame(rows)


def main(out_dir: Path, years=(2022, 2023, 2024)):
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    for y in years:
        df = make_year(y, rng)
        df.to_excel(out_dir / f"ttc-subway-delay-data-{y}.xlsx", index=False)
        print(f"wrote {y}: {len(df):,} rows")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/raw"))
