export default function Header() {
  return (
    <header className="sticky top-0 z-20 bg-white/85 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-[880px] items-center justify-between px-5">
        <a href="https://open.toronto.ca/dataset/ttc-subway-delay-data/" target="_blank" rel="noreferrer"
           className="text-muted transition-colors hover:text-ink" aria-label="Data source: Toronto Open Data">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <ellipse cx="12" cy="5" rx="8" ry="3" /><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5" /><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3" />
          </svg>
        </a>
        <a href="#" className="text-sm font-medium">TTC Delay Predictor <span className="text-line1">●</span></a>
        <a href="/docs" className="text-muted transition-colors hover:text-ink" aria-label="API documentation">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <path d="M8 6l-6 6 6 6M16 6l6 6-6 6" />
          </svg>
        </a>
      </div>
    </header>
  );
}
