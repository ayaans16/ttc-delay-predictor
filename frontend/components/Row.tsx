export default function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <section className="grid gap-2 py-10 sm:grid-cols-[180px_1fr] sm:gap-8">
      <h2 className="text-sm text-muted">{label}</h2>
      <div>{children}</div>
    </section>
  );
}
