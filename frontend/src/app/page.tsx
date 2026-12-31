import { AuthPanel } from "@/features/auth/auth-panel";
import { ConnectionStatus } from "@/features/health/connection-status";

export default function HomePage() {
  return (
    <main className="mx-auto max-w-xl px-6 py-16">
      <h1 className="text-3xl font-semibold tracking-tight">Chat con tu base de datos</h1>
      <p className="mt-3 text-muted">
        Pronto podrás preguntar en español sobre datos de ventas. Por ahora, crea tu cuenta e
        ingresa.
      </p>
      <AuthPanel />
      <ConnectionStatus />
    </main>
  );
}
