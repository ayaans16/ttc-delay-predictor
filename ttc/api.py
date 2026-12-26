"""Serve predictions: GET /api/predict?station=UNION&when=2027-01-15T08:30"""

from datetime import date, datetime, time
from functools import lru_cache

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from ttc import features as F
from ttc.clean import ROOT
from ttc.train import MODEL_PATH

app = FastAPI(title="TTC delay predictor")


@lru_cache
def bundle():
    if not MODEL_PATH.exists():
        raise RuntimeError("No trained model. Run: python -m ttc.train")
    return joblib.load(MODEL_PATH)


def predict_one(station: str, when: datetime) -> dict:
    b = bundle()
    row = pd.DataFrame([{
        "station": station,
        "hour": when.hour,
        "weekday": when.weekday(),
        "month": when.month,
        "is_weekend": int(when.weekday() >= 5),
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
    }


@app.get("/api/stations")
def stations():
    b = bundle()
    return [{"name": s, "line": b["lines"].get(s, "OTHER")} for s in b["stations"]]


@app.get("/api/predict")
def predict(station: str = Query(...), when: datetime = Query(...)):
    station = station.upper().strip()
    if station not in bundle()["stations"]:
        raise HTTPException(404, f"Unknown station: {station}")
    if when.hour in (2, 3, 4):
        raise HTTPException(422, "The subway doesn't run between 2am and 5am")
    return predict_one(station, when)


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


@app.get("/")
def index():
    return FileResponse(ROOT / "web" / "index.html")
