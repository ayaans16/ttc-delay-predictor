"""Load the raw TTC files and turn them into one clean incident table."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
CLEAN_PATH = ROOT / "data" / "incidents.csv"

COLUMNS = {
    "date": "date",
    "time": "time",
    "day": "day",
    "station": "station",
    "code": "code",
    "min delay": "min_delay",
    "min gap": "min_gap",
    "bound": "bound",
    "line": "line",
    "vehicle": "vehicle",
}

# Spellings that refer to the same place
STATION_ALIASES = {
    "BLOOR": "BLOOR-YONGE",
    "YONGE": "BLOOR-YONGE",
    "YONGE-BLOOR": "BLOOR-YONGE",
    "BLOOR YONGE": "BLOOR-YONGE",
    "SHEPPARD-YONGE": "SHEPPARD-YONGE",
    "SHEPPARD YONGE": "SHEPPARD-YONGE",
    "SPADINA YUS": "SPADINA",
    "SPADINA BD": "SPADINA",
    "KENNEDY BD": "KENNEDY",
    "KENNEDY SRT": "KENNEDY",
    "VAUGHAN MC": "VAUGHAN METROPOLITAN CENTRE",
    "VMC": "VAUGHAN METROPOLITAN CENTRE",
    "NORTH YORK CTR": "NORTH YORK CENTRE",
    "NORTH YORK CENTER": "NORTH YORK CENTRE",
    "SHEPPARD": "SHEPPARD-YONGE",
    "QUEEN S PARK": "QUEEN'S PARK",
    "QUEENS PARK": "QUEEN'S PARK",
    "TMU": "DUNDAS (TMU)",
    "DUNDAS": "DUNDAS (TMU)",
    "EGLINTON WEST": "CEDARVALE",
    "SCARBOROUGH CTR": "SCARBOROUGH CENTRE",
}

# Line-wide entries, yards and other locations that aren't a station
NOT_A_STATION = re.compile(
    r"\bLINE\b|SUBWA|\bYARD\b|CARHOUSE|TORONTO TRANSIT|RAPID TRAN|"
    r"^YONGE[- ]UNIVERSITY|^BLOOR[- ]DANFORTH|^SRT\b|BUILD UP|\bWYE\b|HOSTLER"
)

# Line 3 Scarborough closed in July 2023
CLOSED = {"SCARBOROUGH CENTRE", "LAWRENCE EAST", "MIDLAND", "ELLESMERE", "MCCOWAN"}

LINE_MAP = {
    "YU": "YU", "YUS": "YU", "Y/U": "YU", "1": "YU", "LINE 1": "YU",
    "BD": "BD", "B/D": "BD", "BLOOR DANFORTH": "BD", "2": "BD", "LINE 2": "BD",
    "SHP": "SHP", "SHEP": "SHP", "4": "SHP", "LINE 4": "SHP",
    "SRT": "SRT", "3": "SRT", "LINE 3": "SRT",
}


def clean_station(name) -> str | None:
    if not isinstance(name, str):
        return None
    s = name.upper().strip()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"\b(STATION|STN|STATIO|STA)\b\.?", " ", s)
    s = re.sub(r"\b(TO|TOWARDS?|APPROA[A-Z]*|AND)\b.*$", " ", s)  # "X TO Y" segments -> first station
    s = re.sub(r"\bST\.\s*", "ST ", s)
    s = re.sub(r"[^A-Z0-9.\- ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" -.")
    s = re.sub(r"(\s*-\s*|\s+)(PLATFORM|PLATFOR|PLATFO|PLATF|PLAT|PLA|PL|P)$", "", s).strip(" -.")
    if not s or NOT_A_STATION.search(s):
        return None
    s = STATION_ALIASES.get(s, s)
    s = re.sub(r"\s+(YUS|YU|BD|SHP|SRT|LINE \d)$", "", s)
    s = STATION_ALIASES.get(s, s)
    return None if s in CLOSED else s


def clean_line(value) -> str:
    if not isinstance(value, str) and not (isinstance(value, (int, float)) and not pd.isna(value)):
        return "OTHER"
    v = str(value).upper().strip()
    v = re.sub(r"\.0$", "", v)
    if v in LINE_MAP:
        return LINE_MAP[v]
    if "/" in v or "&" in v:
        return "MULTI"
    return "OTHER"


def is_excel(path: Path) -> bool:
    # .xlsx files are zip archives; some "xlsx" downloads from the portal are really CSV
    with open(path, "rb") as f:
        return f.read(2) == b"PK"


def read_raw(path: Path) -> pd.DataFrame:
    if is_excel(path):
        # older yearly files keep each month on its own sheet
        sheets = pd.read_excel(path, dtype=object, engine="openpyxl", sheet_name=None)
        frames = [tidy(df, f"{path.name} [{name}]") for name, df in sheets.items() if len(df)]
    else:
        frames = [tidy(pd.read_csv(path, dtype=str), path.name)]
    return pd.concat(frames, ignore_index=True)


def tidy(df: pd.DataFrame, source: str) -> pd.DataFrame:
    df.columns = [str(c).strip().lower() for c in df.columns]
    df = df.rename(columns=COLUMNS)
    missing = {"date", "time", "station", "min_delay"} - set(df.columns)
    if missing:
        raise ValueError(f"{source}: missing columns {sorted(missing)}")
    return df[[c for c in COLUMNS.values() if c in df.columns]]


def parse_timestamp(df: pd.DataFrame) -> pd.Series:
    date = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    t = df["time"].astype(str).str.extract(r"(\d{1,2}):(\d{2})")
    hours = pd.to_numeric(t[0], errors="coerce")
    minutes = pd.to_numeric(t[1], errors="coerce")
    return date + pd.to_timedelta(hours, unit="h") + pd.to_timedelta(minutes, unit="m")


def build_incidents(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    files = sorted(p for p in raw_dir.iterdir() if p.suffix.lower() in (".csv", ".xlsx"))
    if not files:
        raise FileNotFoundError(f"No raw files in {raw_dir}. Run: python -m ttc.download")
    df = pd.concat([read_raw(p) for p in files], ignore_index=True)

    df["timestamp"] = parse_timestamp(df)
    df["station"] = df["station"].map(clean_station)
    df["line"] = df["line"].map(clean_line) if "line" in df.columns else "OTHER"
    df["min_delay"] = pd.to_numeric(df["min_delay"], errors="coerce").fillna(0).clip(lower=0)
    if "min_gap" in df.columns:
        df["min_gap"] = pd.to_numeric(df["min_gap"], errors="coerce")

    df = df.dropna(subset=["timestamp", "station"])
    df = df.drop_duplicates(subset=["timestamp", "station", "code", "min_delay"] if "code" in df.columns
                            else ["timestamp", "station", "min_delay"])
    df = df.sort_values("timestamp").reset_index(drop=True)
    return df[["timestamp", "station", "line", "code", "min_delay", "min_gap"]
              if "code" in df.columns else ["timestamp", "station", "line", "min_delay"]]


def main():
    df = build_incidents()
    CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CLEAN_PATH, index=False)
    span = f"{df['timestamp'].min():%Y-%m-%d} to {df['timestamp'].max():%Y-%m-%d}"
    print(f"{len(df):,} incidents, {df['station'].nunique()} stations, {span}")
    print(f"saved {CLEAN_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
