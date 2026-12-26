export type Station = { name: string; line: string };

export type Scores = {
  roc_auc: number;
  pr_auc: number;
  brier: number;
  log_loss: number;
  top5pct_hit_rate: number;
};

export type Report = {
  threshold_minutes: number;
  stations: number;
  train_period: [string, string];
  test_period: [string, string];
  test_delay_rate: number;
  baseline: Scores;
  calendar_model?: Scores;
  model: Scores;
};

export type Prediction = {
  station: string;
  when: string;
  threshold_minutes: number;
  probability: number;
  station_average: number;
  relative: number | null;
  recent: { station_last_3h: number; line_last_3h: number; source: "records" | "entered" | "assumed" };
};

export type HourPoint = { hour: number; probability: number };

async function get<T>(path: string, params?: Record<string, string>): Promise<T> {
  const url = params ? `${path}?${new URLSearchParams(params)}` : path;
  const res = await fetch(url);
  const body = await res.json();
  if (!res.ok) throw new Error(body?.detail ?? `Request failed (${res.status})`);
  return body as T;
}

export const api = {
  stations: () => get<Station[]>("/api/stations"),
  report: () => get<Report>("/api/report"),
  predict: (params: Record<string, string>) => get<Prediction>("/api/predict", params),
  profile: (station: string, day: string) => get<HourPoint[]>("/api/profile", { station, day }),
};

export const pct = (x: number) => `${(x * 100).toFixed(1)}%`;

export const titleCase = (s: string) =>
  s.toLowerCase().replace(/(^|[\s\-.(])\w/g, (c) => c.toUpperCase()).replace("(Tmu)", "(TMU)");

export const hourLabel = (h: number) => `${h % 12 || 12}${h < 12 ? "a" : "p"}`;

export const LINE_NAMES: Record<string, string> = {
  YU: "Line 1",
  BD: "Line 2",
  SHP: "Line 4",
  SRT: "Line 3",
};
