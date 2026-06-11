export default function HomePage() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-8">
      <div className="card max-w-md w-full text-center space-y-4">
        <h1 className="text-3xl font-bold text-brand-500">AI ONE</h1>
        <p className="text-gray-500">
          Platform is in opbouw. Authentication en dashboard worden gebouwd in
          WBS 0.3.1 — 0.3.3.
        </p>
        <div className="text-xs text-gray-400 pt-2 border-t border-surface-border">
          Fase 0 — SaaS Fundament · 13% voltooid
        </div>
      </div>
    </main>
  );
}
