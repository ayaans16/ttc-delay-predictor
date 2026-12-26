<h1 align="center">TTC Delay Predictor</h1>

<p align="center">
  Pick a subway station and a time. See how likely a delay is, and how the risk moves through the day.
</p>

<p align="center">
  <a href="https://ttc.ayaanshaikh.ca"><b>Try it</b></a>
  &nbsp;·&nbsp;
  <a href="#results">Results</a>
  &nbsp;·&nbsp;
  <a href="#api">API</a>
  &nbsp;·&nbsp;
  <a href="#run-it-locally">Run it locally</a>
  &nbsp;·&nbsp;
  <a href="#deployment">Deployment</a>
</p>

<p align="center">
  <img src="assets/result.png" alt="A 2.6% chance of a 5+ minute delay at Bloor-Yonge at 5pm, next to a bar chart of the chance for each hour of the day" width="820">
</p>

TTC Delay Predictor estimates the chance of a subway delay of 5 or more minutes at a station in a given hour. It learns from every delay the TTC has published since 2019, then gets tested on the most recent year, which it never saw during training. The model is gradient boosting in scikit-learn, a FastAPI backend serves it, and the site is built with Next.js and Tailwind CSS.

> [!CAUTION]
> This is a student project, not official TTC service information. Check [TTC service alerts](https://www.ttc.ca/service-advisories) before you travel.

## How it works

1. **Download.** Every yearly delay file comes from the [City of Toronto's open data portal](https://open.toronto.ca/dataset/ttc-subway-delay-data/) through its API ([`download.py`](ttc/download.py)).
2. **Clean.** Station spellings are merged (`BLOOR STATION` and `YONGE BD STATION` both become Bloor-Yonge), renamed stations are joined (Dundas and TMU, Eglinton West and Cedarvale), and line-wide, yard and closed Line 3 entries are dropped ([`clean.py`](ttc/clean.py)).
3. **Build the table.** The data only lists delays that happened. To learn how likely a delay is, every station and every hour of service becomes a row, labelled 1 if that hour had a delay of 5+ minutes ([`features.py`](ttc/features.py)).
4. **Train.** Gradient boosting learns from the station, line, hour, day, month, each station's historical rate, and how many delays happened at the station, on its line and across the system in the hours just before ([`train.py`](ttc/train.py)).
5. **Test.** The last 365 days are held out and scored against a baseline: the historical delay rate for that station, hour and weekday or weekend.

Recent history only uses hours before the one being predicted, so nothing leaks from the future.

> [!NOTE]
> There's no live feed. For times covered by the records, recent delays come from the data. For later times they're assumed quiet, unless you enter them on the page or pass them to the API.

## Results

| | Baseline | Calendar only | With recent history |
|---|---|---|---|
| ROC AUC | 0.644 | 0.652 | **0.658** |
| PR AUC | 0.017 | 0.018 | **0.018** |
| Riskiest 5% of hours that had a delay | 2.5% | 2.6% | **2.7%** |

Trained on January 2019 to November 2025 and tested on December 2025 to November 2026, across 70 stations and 536,550 station-hours. A delay of 5+ minutes happened in 0.83% of them, so accuracy means nothing here: predicting "no delay" every time would score over 99%. PR AUC is the main measure, since it focuses on the rare delayed hours.

Recent history carries real signal. A station with a delay in the previous 3 hours is about twice as likely to have another. But single-station delays are mostly unpredictable from the calendar and recent activity alone, so the gain over the baseline is modest: +6.6% PR AUC.

> [!WARNING]
> Read the numbers as rough risk, not a forecast.
>
> - The scores are close to the baseline. The model ranks risky hours a little better than history alone does.
> - Without live data, predictions for upcoming times assume nothing has gone wrong recently.
> - Weather, events and planned closures aren't in the model yet.

Two problems in the source data were worth catching:

- The 2019–2021 files keep each month on its own sheet. Reading only the first one silently drops 11 months a year.
- Some files labelled `.xlsx` are really CSV, so the cleaner checks what a file contains, not its name.

## API

```sh
curl "https://ttc.ayaanshaikh.ca/api/predict?station=UNION&when=2027-01-12T08:00"
```

```json
{
  "station": "UNION",
  "when": "2027-01-12T08:00",
  "threshold_minutes": 5,
  "probability": 0.0109,
  "station_average": 0.0103,
  "relative": 1.05,
  "recent": { "station_last_3h": 0.0, "line_last_3h": 0.0, "source": "assumed" }
}
```

| Field | What it is |
|---|---|
| `probability` | Chance of a 5+ minute delay starting at that station in that hour |
| `station_average` | The station's average chance per hour, for comparison |
| `relative` | `probability` divided by `station_average` |
| `recent` | Delays in the 3 hours before, and whether they came from the `records`, were `entered`, or were `assumed` quiet |

Add `station_recent` and `line_recent` (delays in the last 3 hours) to see how recent trouble changes the odds.

| Endpoint | What it returns |
|---|---|
| `GET /api/stations` | Every station with its line |
| `GET /api/predict?station=&when=` | One prediction |
| `GET /api/profile?station=&day=` | The chance for every hour of service that day |
| `GET /api/report` | The test results above |
| `GET /docs` | Interactive API docs |

Errors come back with a status code: `404` for an unknown station and `422` for a missing or invalid value, or a time between 2am and 5am, when the subway is closed.

## Run it locally

You need Python 3.10 or later and Node 20.9 or later.

```sh
git clone https://github.com/ayaans16/ttc-delay-predictor.git
cd ttc-delay-predictor
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Get the data and train the model:

```sh
python -m ttc.download --since 2019
python -m ttc.clean
python -m ttc.train
```

Start the API on `http://127.0.0.1:8010`:

```sh
uvicorn ttc.api:app --port 8010
```

In a second terminal, start the site on `http://localhost:3000`. It forwards `/api` to the local API:

```sh
cd frontend
npm ci
npm run dev
```

> [!TIP]
> If the page loads but predictions fail, the model is probably missing or older than the code. Run `python -m ttc.clean && python -m ttc.train` again.

### Test

With the virtual environment active, from the top folder:

```sh
pytest
```

The tests build fake data in the real file format, so they run offline.

### Train

`python -m ttc.train` takes a few options:

| Option | Default | What it does |
|---|---|---|
| `--threshold` | 5 | Minutes of delay that count as a delay |
| `--test-days` | 365 | How many recent days to hold out for testing |
| `--min-incidents` | 50 | Drop stations with fewer delays than this |
| `--since` | all | Only use data from this date on |

It saves the model to `models/model.joblib` and the test results to `models/report.json`.

## Deployment

| Part | Where it runs |
|---|---|
| Site and API | One Docker container on a VPS. The image builds the Next.js site to static files and FastAPI serves them alongside the API |
| HTTPS | Caddy, which already runs on the server, proxies `ttc.ayaanshaikh.ca` to the container. Cloudflare sits in front |

Training happens locally. The server only runs the trained model. To deploy or update:

```sh
DEPLOY_HOST=user@server NETWORK=infra_default ./scripts/deploy.sh
```

This copies the code and model to the server, builds the image and runs it in a GNU screen session called `ttc`, on the same Docker network as Caddy. The site block for Caddy is in [`deploy/caddy/ttc.Caddyfile`](deploy/caddy/ttc.Caddyfile), and a host nginx version is in [`deploy/nginx/ttc.conf`](deploy/nginx/ttc.conf).

## Layout

| Path | What's in it |
|---|---|
| [`ttc/`](ttc) | Download, cleaning, features, training and the FastAPI app |
| [`frontend/`](frontend) | The Next.js site |
| [`tests/`](tests) | Tests for cleaning, history features and the whole pipeline |
| [`scripts/`](scripts) | Deploy and run scripts |
| [`deploy/`](deploy) | Caddy and nginx configs |
