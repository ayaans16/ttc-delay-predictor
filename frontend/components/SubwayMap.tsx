// A stylized, not-to-scale sketch of the subway lines, with trains moving along them.
const LINE1 =
  "M 230 60 L 230 300 Q 230 360 290 360 L 330 360 Q 390 360 390 300 L 390 90 Q 390 40 440 40 L 470 40";
const LINE2 = "M 40 230 L 620 230";
const LINE4 = "M 390 110 L 520 110";

const trains = [
  { path: LINE1, dur: "18s", begin: "0s", color: "var(--color-line1)" },
  { path: LINE1, dur: "18s", begin: "-9s", color: "var(--color-line1)" },
  { path: LINE2, dur: "14s", begin: "0s", color: "var(--color-line2)" },
  { path: LINE2, dur: "14s", begin: "-7s", color: "var(--color-line2)" },
  { path: LINE4, dur: "7s", begin: "-2s", color: "var(--color-line4)" },
];

const stops: [number, number][] = [
  [230, 90], [230, 150], [230, 230], [230, 300], [310, 360], [390, 300], [390, 230], [390, 160], [390, 110],
  [100, 230], [160, 230], [300, 230], [470, 230], [540, 230], [600, 230], [450, 110], [520, 110],
];

export default function SubwayMap() {
  return (
    <svg viewBox="0 0 660 400" className="h-full w-full" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <defs>
        <pattern id="grid" width="22" height="22" patternUnits="userSpaceOnUse">
          <path d="M 22 0 L 0 0 0 22" fill="none" stroke="#ffffff0d" strokeWidth="1" />
        </pattern>
      </defs>
      <rect width="660" height="400" fill="url(#grid)" />
      <g fill="none" strokeLinecap="round" strokeLinejoin="round" strokeWidth="7" opacity="0.9">
        <path d={LINE2} stroke="var(--color-line2)" />
        <path d={LINE4} stroke="var(--color-line4)" />
        <path d={LINE1} stroke="var(--color-line1)" />
      </g>
      <g fill="#0e0e0e" stroke="#fff" strokeWidth="2">
        {stops.map(([x, y]) => (
          <circle key={`${x}-${y}`} cx={x} cy={y} r="4" />
        ))}
      </g>
      <g className="motion-safe-only">
        {trains.map((t, i) => (
          <circle key={i} r="5.5" fill="#fff" stroke={t.color} strokeWidth="3">
            <animateMotion dur={t.dur} begin={t.begin} repeatCount="indefinite" path={t.path} keyPoints="0;1;0" keyTimes="0;0.5;1" calcMode="linear" />
          </circle>
        ))}
      </g>
    </svg>
  );
}
