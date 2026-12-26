"use client";

import { useEffect, useMemo, useState } from "react";
import Card from "@/components/Card";
import Footer from "@/components/Footer";
import Header from "@/components/Header";
import Hero from "@/components/Hero";
import Row from "@/components/Row";
import {
  api,
  hourLabel,
  LINE_NAMES,
  pct,
  titleCase,
  type HourPoint,
  type Prediction,
  type Report,
  type Station,
} from "@/lib/api";

const STEPS: [string, string, string][] = [
  ["Download", "every yearly file from the City of Toronto's open data API", "requests"],
  ["Clean", "merge messy station spellings, read every monthly sheet, drop line-wide and yard entries", "pandas"],
  ["Station-hour table", "the data only logs delays, so every hour of service at every station becomes a row", "features"],
  ["Train", "gradient boosting on older years, with delays in the previous hours as features", "scikit-learn"],
  ["Test", "score the most recent year against a historical-rate baseline", "PR AUC"],
  ["Serve", "a FastAPI backend behind this page", "FastAPI"],
];

const SOURCE_TEXT = {
  records: "from the delay records",
  entered: "as entered",
  assumed: "assumed quiet; no records for this time",
};

function nextHour(): string {
  const d = new Date();
  d.setMinutes(0, 0, 0);
  d.setHours(d.getHours() + 1);
  if ([2, 3, 4].includes(d.getHours())) d.setHours(8);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

const field =
  "w-full rounded-lg border border-hairline bg-white px-3 py-2 text-sm text-ink outline-none transition-colors focus:border-ink";

export default function Home() {
  const [stations, setStations] = useState<Station[]>([]);
  const [report, setReport] = useState<Report | null>(null);
  const [station, setStation] = useState("");
  const [when, setWhen] = useState("");
  const [stationRecent, setStationRecent] = useState("");
  const [lineRecent, setLineRecent] = useState("");
  const [prediction, setPrediction] = useState<Prediction | null>(null);
  const [profile, setProfile] = useState<HourPoint[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setWhen(nextHour());
    api.stations().then((list) => {
      setStations(list);
      setStation((s) => s || (list.find((x) => x.name === "BLOOR-YONGE") ?? list[0])?.name || "");
    }).catch((e) => setError(e.message));
    api.report().then(setReport).catch(() => {});
  }, []);

  const years = report ? `${report.train_period[0].slice(0, 4)}–${report.test_period[1].slice(0, 4)}` : undefined;

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const params: Record<string, string> = { station, when };
      if (stationRecent !== "") params.station_recent = stationRecent;
      if (lineRecent !== "") params.line_recent = lineRecent;
      const [p, prof] = await Promise.all([api.predict(params), api.profile(station, when.slice(0, 10))]);
      setPrediction(p);
      setProfile(prof);
    } catch (err) {
      setPrediction(null);
      setProfile([]);
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  const peak = useMemo(() => Math.max(0.0001, ...profile.map((d) => d.probability)), [profile]);
  const selectedHour = prediction ? Number(prediction.when.slice(11, 13)) : -1;
  const dayName = prediction
    ? new Date(prediction.when.slice(0, 10) + "T12:00").toLocaleDateString("en-CA", { weekday: "short", month: "short", day: "numeric" })
    : "";

  const results: [string, keyof Report][] = [
    ["Baseline, the historical rate for that station, hour and weekday or weekend", "baseline"],
    ["Gradient boosting on calendar features", "calendar_model"],
    ["Gradient boosting with recent history", "model"],
  ];

  return (
    <>
      <Header />
      <main className="mx-auto max-w-[880px] px-5 pt-2">
        <Hero stations={report?.stations} years={years} />

        <Row label="About">
          <div className="max-w-[60ch] space-y-4 font-serif text-[17px] leading-relaxed">
            <p>
              How likely is a subway delay at a given station and hour? This model learns from every delay the TTC has
              published since 2019, then gets tested on a year it never saw.
            </p>
            <p className="text-muted">
              A delay here means {report?.threshold_minutes ?? 5}+ minutes. They&apos;re rare, under 1% of station-hours, so the
              model is judged on how well it ranks risky hours, not on accuracy.
            </p>
          </div>
        </Row>

        <div id="predict" className="scroll-mt-16">
          <Row label="Predict">
            <form onSubmit={onSubmit} className="grid gap-3 sm:grid-cols-2">
              <label className="grid gap-1.5 text-xs text-muted">
                Station
                <select className={field} value={station} onChange={(e) => setStation(e.target.value)} required>
                  {stations.map((s) => (
                    <option key={s.name} value={s.name}>
                      {titleCase(s.name)} · {LINE_NAMES[s.line] ?? s.line}
                    </option>
                  ))}
                </select>
              </label>
              <label className="grid gap-1.5 text-xs text-muted">
                When
                <input className={field} type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} required />
              </label>
              <label className="grid gap-1.5 text-xs text-muted">
                Delays at this station, last 3h
                <input className={field} type="number" min={0} step={1} placeholder="from records"
                       value={stationRecent} onChange={(e) => setStationRecent(e.target.value)} />
              </label>
              <label className="grid gap-1.5 text-xs text-muted">
                Delays on this line, last 3h
                <input className={field} type="number" min={0} step={1} placeholder="from records"
                       value={lineRecent} onChange={(e) => setLineRecent(e.target.value)} />
              </label>
              <div className="flex items-center gap-4 sm:col-span-2">
                <button type="submit" disabled={loading || !station}
                        className="rounded-full bg-ink px-5 py-2 text-sm text-white transition-opacity hover:opacity-85 disabled:opacity-40">
                  {loading ? "Predicting…" : "Predict"}
                </button>
                {error && <p className="text-sm text-red-600" role="alert">{error}</p>}
              </div>
            </form>
          </Row>
        </div>

        <div className="grid gap-4 sm:grid-cols-2" aria-live="polite">
          <Card
            label="Chance of delay"
            corner={prediction ? `${prediction.threshold_minutes}+ min` : undefined}
            footer={prediction ? `${titleCase(prediction.station)} · ${dayName} ${hourLabel(selectedHour)}` : "Pick a station and a time"}
          >
            {prediction ? (
              <div>
                <p className="text-6xl font-light tracking-tight">{pct(prediction.probability)}</p>
                {prediction.relative !== null && (
                  <p className="mt-3 text-sm text-white/70">
                    <span className="text-line1">{prediction.relative.toFixed(1)}×</span> this station&apos;s average
                  </p>
                )}
                <p className="mt-1 text-sm text-white/50">
                  Last 3h: {prediction.recent.station_last_3h} at the station, {prediction.recent.line_last_3h} on the line,{" "}
                  {SOURCE_TEXT[prediction.recent.source]}
                </p>
              </div>
            ) : (
              <p className="text-6xl font-light tracking-tight text-white/20">—</p>
            )}
          </Card>

          <Card label="Through the day" corner={prediction ? dayName : undefined}
                footer={profile.length ? `peak ${pct(peak)}` : "\u00a0"}>
            {profile.length ? (
              <div>
                <div className="flex h-40 items-end gap-[3px]" role="img" aria-label="Chance of delay for each hour of the day">
                  {profile.map((d) => (
                    <div key={d.hour} title={`${hourLabel(d.hour)}: ${pct(d.probability)}`}
                         className={`flex-1 rounded-t-sm ${d.hour === selectedHour ? "bg-line1" : "bg-white/25 hover:bg-white/50"}`}
                         style={{ height: `${Math.max(2, (d.probability / peak) * 100)}%` }} />
                  ))}
                </div>
                <div className="mt-2 flex gap-[3px] font-mono text-[10px] text-white/50" aria-hidden="true">
                  {profile.map((d) => (
                    <span key={d.hour} className="flex-1 whitespace-nowrap text-center">
                      {[5, 11, 17, 23].includes(d.hour) ? hourLabel(d.hour) : ""}
                    </span>
                  ))}
                </div>
              </div>
            ) : (
              <div className="flex h-40 items-end gap-[3px] opacity-20" aria-hidden="true">
                {Array.from({ length: 21 }, (_, i) => (
                  <div key={i} className="flex-1 rounded-t-sm bg-white" style={{ height: `${20 + 40 * Math.abs(Math.sin(i / 3))}%` }} />
                ))}
              </div>
            )}
          </Card>
        </div>

        <Row label="Results">
          {report ? (
            <>
              <ul className="space-y-2 font-serif text-[17px]">
                {results.map(([name, key]) => {
                  const s = report[key] as Report["model"] | undefined;
                  if (!s) return null;
                  return (
                    <li key={key}>
                      {name}{" "}
                      <span className="text-muted">
                        ROC {s.roc_auc.toFixed(3)} · PR {s.pr_auc.toFixed(3)} · top 5% {pct(s.top5pct_hit_rate)}
                      </span>
                    </li>
                  );
                })}
              </ul>
              <p className="mt-5 max-w-[60ch] text-sm leading-relaxed text-muted">
                Tested on {report.test_period[0]} to {report.test_period[1]} across {report.stations} stations.{" "}
                {pct(report.test_delay_rate)} of station-hours had a delay. PR AUC vs baseline:{" "}
                {((report.model.pr_auc / report.baseline.pr_auc - 1) * 100).toFixed(1)}%.
              </p>
            </>
          ) : (
            <p className="font-serif text-muted">Loading…</p>
          )}
        </Row>

        <Row label="How it works">
          <ol className="space-y-2 font-serif text-[17px]">
            {STEPS.map(([title, desc, tag], i) => (
              <li key={title}>
                {title}, {desc} <span className="text-muted">{tag} · {String(i + 1).padStart(2, "0")}</span>
              </li>
            ))}
          </ol>
        </Row>
      </main>
      <Footer report={report} />
    </>
  );
}
