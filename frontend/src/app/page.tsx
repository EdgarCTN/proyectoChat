import { AuthPanel } from "@/features/auth/auth-panel";
import { Workspace } from "@/features/connections/workspace";
import { EvaluationPanel } from "@/features/evaluation/evaluation-panel";
import { ConnectionStatus } from "@/features/health/connection-status";

export default function HomePage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-8 sm:px-6 sm:py-16">
      <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight">Chat con tu base de datos</h1>
      <p className="mt-3 text-muted">
        Pregunta en español sobre datos de ventas ficticios o sobre tu propia base PostgreSQL, MySQL o SQLite.
        Crea tu cuenta o ingresa para empezar.
      </p>
      <AuthPanel>
        <Workspace />
        <EvaluationPanel />
      </AuthPanel>
      <ConnectionStatus />
    </main>
  );
}
