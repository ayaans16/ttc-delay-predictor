import type { Report } from "@/lib/api";

export default function Footer({ report }: { report: Report | null }) {
  return (
    <footer className="mt-24 bg-night text-white">
      <div className="mx-auto grid max-w-[880px] gap-10 px-5 py-14 sm:grid-cols-[1.2fr_0.8fr_1fr]">
        <div>
          <p className="font-medium">TTC Delay Predictor</p>
          <p className="mt-1 text-sm text-white/50">
            {report ? `Tested on ${report.test_period[0]} to ${report.test_period[1]}` : "Loading model…"}
          </p>
        </div>
        <div>
          <p className="text-sm text-white/50">Links</p>
          <ul className="mt-3 space-y-1.5 text-sm">
            <li><a className="hover:text-white/70" href="/docs">API docs</a></li>
            <li><a className="hover:text-white/70" href="https://open.toronto.ca/dataset/ttc-subway-delay-data/" target="_blank" rel="noreferrer">Data source</a></li>
            <li><a className="hover:text-white/70" href="https://github.com/ayaans16/ttc-delay-predictor" target="_blank" rel="noreferrer">GitHub</a></li>
          </ul>
        </div>
        <div>
          <p className="text-sm text-white/50">Built with</p>
          <ul className="mt-3 space-y-1.5 text-sm">
            <li>Python, pandas, scikit-learn</li>
            <li>FastAPI, Uvicorn</li>
            <li>Next.js, Tailwind CSS</li>
            <li>Docker, nginx</li>
          </ul>
        </div>
      </div>
    </footer>
  );
}
