"""Serve predictions: GET /api/predict?station=UNION&when=2027-01-15T08:30"""

from __future__ import annotations

from datetime import date, datetime, time
from functools import lru_cache

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from ttc import features as F
from ttc.clean import ROOT
from ttc.train import MODEL_PATH

app = FastAPI(title="TTC delay predictor")


@lru_cache
def bundle():
    if not MODEL_PATH.exists():
        raise RuntimeError("No trained model. Run: python -m ttc.train")
    return joblib.load(MODEL_PATH)


def recent_history(station: str, when: datetime, station_recent: int | None, line_recent: int | None) -> tuple[dict, str]:
    """History features for the hour before `when`: from the delay records when they cover it,
    otherwise assumed quiet. Values passed in by the caller override both."""
    b = bundle()
    hist = F.history_at(b["history"], b["lines"], station, pd.Timestamp(when))
    source = "records"
    if hist is None:
        hist = {k: 0.0 for k in F.HISTORY_FEATURES}
        source = "assumed"
    if station_recent is not None:
        hist["station_prev3"] = float(station_recent)
        hist["station_prev24"] = max(hist["station_prev24"], float(station_recent))
        source = "entered"
    if line_recent is not None:
        # the user gives a 3-hour count; assume it's spread evenly for the 1-hour features
        hist["line_prev3"] = float(line_recent)
        hist["line_prev1"] = float(line_recent) / 3
        hist["system_prev1"] = max(hist["system_prev1"], hist["line_prev1"])
        source = "entered"
    return hist, source


def predict_one(station: str, when: datetime, station_recent: int | None = None,
                line_recent: int | None = None) -> dict:
    b = bundle()
    hist, source = recent_history(station, when, station_recent, line_recent)
    row = pd.DataFrame([{
        "station": station,
        "hour": when.hour,
        "weekday": when.weekday(),
        "month": when.month,
        "is_weekend": int(when.weekday() >= 5),
        **hist,
    }])
    row = F.encode(F.add_rate_features(row, b["rates"]), b["stations"], b["lines"])
    p = float(b["model"].predict_proba(row[F.FEATURES])[:, 1][0])
    typical = float(b["rates"]["station"].get(station, b["rates"]["global"]))
    return {
        "station": station,
        "when": when.isoformat(timespec="minutes"),
        "threshold_minutes": b["threshold"],
        "probability": round(p, 4),
        "station_average": round(typical, 4),
        "relative": round(p / typical, 2) if typical else None,
        "recent": {"station_last_3h": hist["station_prev3"], "line_last_3h": hist["line_prev3"], "source": source},
    }


@app.get("/api/stations")
def stations():
    b = bundle()
    return [{"name": s, "line": b["lines"].get(s, "OTHER")} for s in b["stations"]]


@app.get("/api/predict")
def predict(
    station: str = Query(...),
    when: datetime = Query(...),
    station_recent: int | None = Query(None, ge=0, description="delays at this station in the last 3 hours"),
    line_recent: int | None = Query(None, ge=0, description="delays on this line in the last 3 hours"),
):
    station = station.upper().strip()
    if station not in bundle()["stations"]:
        raise HTTPException(404, f"Unknown station: {station}")
    if when.hour in (2, 3, 4):
        raise HTTPException(422, "The subway doesn't run between 2am and 5am")
    return predict_one(station, when, station_recent, line_recent)


@app.get("/api/profile")
def profile(station: str = Query(...), day: date = Query(...)):
    """Delay chance for every service hour of one day at one station."""
    station = station.upper().strip()
    if station not in bundle()["stations"]:
        raise HTTPException(404, f"Unknown station: {station}")
    return [
        {"hour": h, "probability": predict_one(station, datetime.combine(day, time(h)))["probability"]}
        for h in F.SERVICE_HOURS_ORDERED
    ]


@app.get("/api/report")
def report():
    return bundle()["report"]


@app.get("/healthz")
def healthz():
    bundle()
    return {"ok": True}


FRONTEND = ROOT / "frontend" / "out"

if FRONTEND.is_dir():
    # the static Next.js export; registered last so the /api routes above take priority
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
else:
    @app.get("/", response_class=HTMLResponse)
    def index():
        return "<p>Frontend not built. Run <code>npm run build</code> in <code>frontend/</code>, or use <code>npm run dev</code>.</p>"
