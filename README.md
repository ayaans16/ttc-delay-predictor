# TTC delay predictor

Predicts the chance of a subway delay at a TTC station in a given hour, trained on the TTC's public delay records from the City of Toronto open data portal.

The TTC data is an incident log: it only lists delays that happened. To turn that into a prediction problem, every station-hour in service becomes a row, labelled 1 if that hour had a delay of 5+ minutes. The model is trained on older years and tested on the most recent year, and it has to beat a simple baseline: the historical delay rate for that station, hour and weekday/weekend.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
python -m ttc.download --since 2019   # fetch the yearly files into data/raw/
python -m ttc.clean                   # one clean incident table -> data/incidents.csv
python -m ttc.train                   # train, evaluate on the last 365 days, save models/
uvicorn ttc.api:app --reload          # open http://localhost:8000
```

`ttc.train` options: `--threshold 10` (what counts as a delay, in minutes), `--test-days 180`, `--min-incidents 50`, `--since 2021-01-01`.

The evaluation is saved to `models/report.json` and shown on the page.

## How it works

| Step | File | What happens |
| --- | --- | --- |
| Download | `ttc/download.py` | Lists the dataset's files through the CKAN API and downloads each year |
| Clean | `ttc/clean.py` | Normalizes column names, parses date and time, merges station spellings (`BLOOR STATION`, `YONGE BD STATION` → `BLOOR-YONGE`), maps line codes, drops duplicates |
| Features | `ttc/features.py` | Builds the station × date × hour table, labels it, adds hour, weekday, month and historical rates |
| Train | `ttc/train.py` | Time-based split, baseline vs `HistGradientBoostingClassifier`, metrics |
| Serve | `ttc/api.py`, `web/index.html` | FastAPI endpoints and a small page |

Historical rates are computed from the training period only, so nothing from the test year leaks into the features.

### Metrics

Delays are rare (a few percent of station-hours), so accuracy is meaningless: predicting "no delay" every time would score above 95%. The report uses:

- **PR AUC**: how well the model ranks delayed hours above quiet ones, focused on the rare positive class
- **ROC AUC**: overall ranking quality
- **Brier score / log loss**: whether the probabilities are well calibrated
- **Top 5% hit rate**: of the 5% of station-hours flagged as riskiest, how many actually had a delay

## API

```
GET /api/stations
GET /api/predict?station=UNION&when=2027-01-15T08:30
GET /api/report
```

## Tests

```bash
pytest
```

The tests generate fake data in the real file format (`tests/make_sample.py`) and run the whole pipeline end to end, so they work offline.

## Ideas to try next

- Weather (Environment Canada hourly data): snow and extreme cold should matter a lot
- Holidays, Leafs/Raptors/Jays home games, school terms
- Recent history: delays in the previous hour at the same station or on the same line
- Predict delay length for an incident, not only whether one happens
- Bus and streetcar data, which use the same format
