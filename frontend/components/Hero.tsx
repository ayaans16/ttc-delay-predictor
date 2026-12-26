import Clock from "./Clock";
import Scramble from "./Scramble";
import SubwayMap from "./SubwayMap";

export default function Hero({ stations, years }: { stations?: number; years?: string }) {
  return (
    <div className="relative aspect-[4/5] overflow-hidden rounded-2xl bg-night sm:aspect-[16/10]">
      <div className="absolute inset-0 opacity-70">
        <SubwayMap />
      </div>
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_45%_35%_at_center,_#0e0e0ef2_0%,_#0e0e0eb3_55%,_transparent_100%)]" />
      <div className="absolute inset-0 bg-gradient-to-b from-night/50 via-transparent to-night/80" />

      <div className="absolute inset-0 flex flex-col items-center justify-center px-6 text-center">
        <h1 className="max-w-[22ch] text-3xl font-medium leading-tight text-white sm:text-4xl">
          <Scramble text="Will your train be late?" />
        </h1>
        <a href="#predict" className="mt-4 text-white/70 transition-colors hover:text-white" aria-label="Go to the predictor">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6 9l6 6 6-6z" /></svg>
        </a>
      </div>

      <div className="absolute left-5 top-5 flex gap-3 text-xs text-white/80">
        <span><span className="text-line1">●</span> Line 1</span>
        <span><span className="text-line2">●</span> Line 2</span>
        <span><span className="text-line4">●</span> Line 4</span>
      </div>
      <p className="absolute bottom-5 left-5 max-w-[26ch] text-xs leading-snug text-white/85">
        Trained on the TTC&apos;s public delay records{years ? `, ${years}` : ""}
      </p>
      <p className="absolute bottom-5 right-5 text-right font-mono text-[11px] leading-snug text-white/70">
        {stations ? `${stations} stations` : "\u00a0"}
        <br />
        <Clock />
      </p>
    </div>
  );
}
