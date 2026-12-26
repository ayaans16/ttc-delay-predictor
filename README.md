# TTC delay predictor

Predicts the chance of a subway delay at a TTC station in a given hour, trained on the TTC's public delay records from the City of Toronto open data portal.

The TTC data is an incident log: it only lists delays that happened. To turn that into a prediction problem, every station-hour in service becomes a row, labelled 1 if that hour had a delay of 5+ minutes. The model is trained on older years and tested on the most recent year, and it has to beat a simple baseline: the historical delay rate for that station, hour and weekday/weekend. Delays cluster, so the model also sees how many delays happened at the station, on the line and across the system in the hours just before.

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
uvicorn ttc.api:app --port 8010       # the API
```

Frontend (Next.js + Tailwind), in a second terminal:

```bash
cd frontend
npm install
npm run dev                           # open http://localhost:3000; API calls go to :8010
```

`npm run build` exports the site to `frontend/out/`, which FastAPI serves at `/`, so in production everything runs from one server on one port.

`ttc.train` options: `--threshold 10` (what counts as a delay, in minutes), `--test-days 180`, `--min-incidents 50`, `--since 2021-01-01`.

The evaluation is saved to `models/report.json` and shown on the page.

## How it works

| Step | File | What happens |
| --- | --- | --- |
| Download | `ttc/download.py` | Lists the dataset's files through the CKAN API and downloads each year |
| Clean | `ttc/clean.py` | Normalizes column names, parses date and time, merges station spellings (`BLOOR STATION`, `YONGE BD STATION` → `BLOOR-YONGE`), maps line codes, drops duplicates |
| Features | `ttc/features.py` | Builds the station × date × hour table, labels it, adds hour, weekday, month and historical rates |
| Train | `ttc/train.py` | Time-based split, baseline vs `HistGradientBoostingClassifier`, metrics |
| Serve | `ttc/api.py` | FastAPI endpoints, plus the built frontend |
| Frontend | `frontend/` | Next.js (App Router) and Tailwind CSS, exported as static files |

Historical rates are computed from the training period only, so nothing from the test year leaks into the features.

### Metrics

Delays are rare (a few percent of station-hours), so accuracy is meaningless: predicting "no delay" every time would score above 95%. The report uses:

- **PR AUC**: how well the model ranks delayed hours above quiet ones, focused on the rare positive class
- **ROC AUC**: overall ranking quality
- **Brier score / log loss**: whether the probabilities are well calibrated
- **Top 5% hit rate**: of the 5% of station-hours flagged as riskiest, how many actually had a delay

## Results

Trained on Jan 2019 – Nov 2025, tested on Dec 2025 – Nov 2026 (70 stations, 536,550 station-hours). A delay of 5+ minutes happened in 0.83% of station-hours.

| Method | ROC AUC | PR AUC | Top 5% hits |
| --- | --- | --- | --- |
| Baseline (historical rate) | 0.644 | 0.017 | 2.6% |
| Gradient boosting, calendar features | 0.652 | 0.018 | 2.6% |
| Gradient boosting, + recent history | 0.658 | 0.018 | 2.7% |

Recent history carries real signal: a station with a delay in the previous 3 hours is about twice as likely to have another. But 5+ minute delays at a single station are rare and mostly unpredictable from the calendar and recent activity alone, so the gain over the baseline is modest (+6.6% PR AUC). Weather and event data are the next things to try.

Two data issues worth knowing:

- The 2019–2021 files keep each month on a separate sheet. Reading only the first sheet silently drops 11 months a year; `clean.py` reads every sheet.
- Some files the portal labels `.xlsx` are really CSV, so the cleaner checks the file's contents, not its extension.

## API

```
GET /api/stations
GET /api/predict?station=UNION&when=2027-01-15T08:30
GET /api/predict?station=UNION&when=2027-01-15T08:30&station_recent=2&line_recent=5
GET /api/profile?station=UNION&day=2027-01-15
GET /api/report
```

For times covered by the records, recent history comes from the data. For later times there is no live feed, so it's assumed quiet unless `station_recent` / `line_recent` (delays in the last 3 hours) are passed in.

## Deploy (VPS with Docker and GNU screen)

Training happens on your machine; the server only runs the trained model. The server needs Docker and `screen`.

### Behind an existing Caddy container (current setup)

The VPS already runs Caddy in Docker (the shhecrets stack), holding ports 80 and 443. The ttc container joins that Docker network instead of publishing a port.

1. Train locally so `models/model.joblib` exists, then deploy:
   ```bash
   DEPLOY_HOST=user@your-vps NETWORK=infra_default ./scripts/deploy.sh
   ```
   This rsyncs the project (without the raw data), builds the image (including the Next.js site) and runs it in a detached screen session called `ttc`, reachable as `ttc:8010` on that network.
2. Once: add the site block from `deploy/caddy/ttc.Caddyfile` to the Caddyfile, put a Cloudflare Origin Certificate for `*.ayaanshaikh.ca` where Caddy can read it, add a proxied DNS record `ttc`, and restart the proxy container.

### Behind nginx on the host

Leave out `NETWORK`: the container publishes on `127.0.0.1:8010`, and `deploy/nginx/ttc.conf` proxies to it (`sudo certbot --nginx -d ttc.ayaanshaikh.ca` adds HTTPS).

### Day to day

On the server: `screen -r ttc` to watch the logs (Ctrl-a d to detach), `screen -ls` to list sessions. To refresh the data, download, clean and train locally, then run `deploy.sh` again.

## Tests

```bash
pytest
```

The tests generate fake data in the real file format (`tests/make_sample.py`) and run the whole pipeline end to end, so they work offline.

## Ideas to try next

- Weather (Environment Canada hourly data): snow and extreme cold should matter a lot
- Holidays, Leafs/Raptors/Jays home games, school terms
- Predict at the line level ("a delay anywhere on Line 1 in the next hour"), which is less noisy than a single station
- A live feed (TTC service alerts) so recent history works for real-time predictions
- Predict delay length for an incident, not only whether one happens
- Bus and streetcar data, which use the same format
