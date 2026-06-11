export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-surface-muted p-4">
      <div className="mb-8 text-center">
        <h1 className="text-2xl font-bold text-brand-500">AI ONE</h1>
        <p className="mt-1 text-sm text-gray-500">Jouw AI werkplek</p>
      </div>
      <div className="w-full max-w-sm">{children}</div>
    </div>
  );
}
