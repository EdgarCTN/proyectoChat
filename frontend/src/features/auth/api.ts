export type User = { username: string };
export type Mode = "login" | "register";
export type Credentials = { username: string; password: string };

async function errorMessage(response: Response): Promise<string> {
  if (response.status === 422) {
    return "Usa de 3 a 30 letras, números o guion bajo y una contraseña de 8 o más caracteres.";
  }
  const body: unknown = await response.json().catch(() => null);
  const detail = (body as { detail?: unknown } | null)?.detail;
  return typeof detail === "string" ? detail : "No se pudo completar la solicitud.";
}

export async function fetchCurrentUser(): Promise<User | null> {
  const response = await fetch("/api/auth/me");
  // Sin sesión no es un error, solo significa que hay que ingresar
  if (response.status === 401) return null;
  if (!response.ok) throw new Error(await errorMessage(response));
  return (await response.json()) as User;
}

export async function signIn(mode: Mode, credentials: Credentials): Promise<User> {
  const response = await fetch(`/api/auth/${mode}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(credentials),
  });
  if (!response.ok) throw new Error(await errorMessage(response));
  return (await response.json()) as User;
}

export async function signOut(): Promise<void> {
  const response = await fetch("/api/auth/logout", { method: "POST" });
  if (!response.ok && response.status !== 401) throw new Error(await errorMessage(response));
}
