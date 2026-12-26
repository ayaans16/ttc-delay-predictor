"""Download TTC subway delay data from the City of Toronto open data portal (CKAN API)."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import requests

CKAN = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/package_show"
PACKAGE = "ttc-subway-delay-data"
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def list_resources():
    r = requests.get(CKAN, params={"id": PACKAGE}, timeout=30)
    r.raise_for_status()
    resources = r.json()["result"]["resources"]
    keep = []
    for res in resources:
        fmt = (res.get("format") or "").lower()
        name = res.get("name") or ""
        if fmt not in ("xlsx", "csv"):
            continue
        # skip the delay-code lookup and readme files
        if re.search(r"code|readme", name, re.I):
            continue
        keep.append(res)
    return keep


def glob_escape(text: str) -> str:
    return re.sub(r"([*?\[])", r"[\1]", text)


def download(since: int | None = None):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for res in list_resources():
        name = res["name"]
        year = re.search(r"(20\d\d)", name)
        if since and year and int(year.group(1)) < since:
            continue
        ext = (res.get("format") or "xlsx").lower()
        stem = re.sub(r"\.(csv|xlsx)$", "", name, flags=re.I)
        if any(RAW_DIR.glob(f"{glob_escape(stem)}.*")):
            print(f"skip   {stem}")
            continue
        dest = RAW_DIR / f"{stem}.{ext}"
        print(f"fetch  {dest.name}")
        with requests.get(res["url"], timeout=120, stream=True) as resp:
            resp.raise_for_status()
            with open(dest, "wb") as f:
                for chunk in resp.iter_content(1 << 16):
                    f.write(chunk)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--since", type=int, default=2019, help="first year to download")
    args = p.parse_args()
    download(args.since)
