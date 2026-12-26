"""End to end on fake data: clean -> train -> API."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from tests.make_sample import main as make_sample
from ttc import api, clean, train


@pytest.fixture(scope="module")
def trained(tmp_path_factory, monkeypatch_module):
    root = tmp_path_factory.mktemp("ttc")
    raw = root / "raw"
    make_sample(raw, years=(2023, 2024))
    monkeypatch_module.setattr(clean, "CLEAN_PATH", root / "incidents.csv")
    monkeypatch_module.setattr(train, "CLEAN_PATH", root / "incidents.csv")
    monkeypatch_module.setattr(train, "MODEL_PATH", root / "model.joblib")
    monkeypatch_module.setattr(train, "REPORT_PATH", root / "report.json")
    monkeypatch_module.setattr(api, "MODEL_PATH", root / "model.joblib")

    df = clean.build_incidents(raw)
    df.to_csv(root / "incidents.csv", index=False)
    report = train.run(threshold=5, min_incidents=50, test_days=120, since=None)
    api.bundle.cache_clear()
    return df, report


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


def test_clean_output(trained):
    df, _ = trained
    assert len(df) > 10_000
    assert "BLOOR-YONGE" in set(df["station"])
    assert df["timestamp"].is_monotonic_increasing
    assert (df["min_delay"] >= 0).all()


def test_model_beats_baseline(trained):
    _, report = trained
    assert 0 < report["test_delay_rate"] < 1
    assert report["model"]["roc_auc"] > 0.6
    assert report["model"]["pr_auc"] >= report["baseline"]["pr_auc"] * 0.95


def test_api(trained):
    client = TestClient(api.app)
    stations = client.get("/api/stations").json()
    assert any(s["name"] == "UNION" for s in stations)

    r = client.get("/api/predict", params={"station": "union", "when": "2025-03-04T08:15"})
    assert r.status_code == 200
    body = r.json()
    assert 0 <= body["probability"] <= 1

    assert client.get("/api/predict", params={"station": "NOWHERE", "when": "2025-03-04T08:15"}).status_code == 404
    assert client.get("/api/predict", params={"station": "UNION", "when": "2025-03-04T03:00"}).status_code == 422
    prof = client.get("/api/profile", params={"station": "UNION", "day": "2025-03-04"}).json()
    assert [d["hour"] for d in prof][:3] == [5, 6, 7] and len(prof) == 21
    assert client.get("/").status_code == 200
