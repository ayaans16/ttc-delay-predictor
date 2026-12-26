export default function Card({
  label,
  corner,
  footer,
  children,
}: {
  label: string;
  corner?: React.ReactNode;
  footer?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="relative flex min-h-[320px] flex-col overflow-hidden rounded-2xl bg-night p-5 text-white">
      <div className="flex items-start justify-between gap-4">
        <span className="text-sm text-white/80">{label}</span>
        {corner && <span className="font-mono text-[11px] text-white/50">{corner}</span>}
      </div>
      <div className="flex flex-1 flex-col justify-center">{children}</div>
      {footer && <div className="font-mono text-[11px] text-white/60">{footer}</div>}
    </div>
  );
}
