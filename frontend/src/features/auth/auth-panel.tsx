"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

import { fetchCurrentUser, signIn, signOut, type Mode } from "./api";

const userKey = ["current-user"];

export function AuthPanel({ children }: { children?: ReactNode }) {
  const client = useQueryClient();
  const [mode, setMode] = useState<Mode>("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  const session = useQuery({ queryKey: userKey, queryFn: fetchCurrentUser, retry: false });
  // Otra cuenta en el mismo navegador no debe ver datos en caché
  const clearChat = () => client.removeQueries({ queryKey: ["chat"] });
  const enter = useMutation({
    mutationFn: () => signIn(mode, { username, password }),
    onSuccess: (user) => {
      setPassword("");
      clearChat();
      client.setQueryData(userKey, user);
    },
  });
  const leave = useMutation({
    mutationFn: signOut,
    onSuccess: () => {
      clearChat();
      client.setQueryData(userKey, null);
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    enter.mutate();
  }

  function switchMode() {
    enter.reset();
    setMode(mode === "login" ? "register" : "login");
  }

  if (session.isPending) return <p className="mt-8 text-muted">Comprobando tu sesión</p>;
  if (session.isError) {
    return (
      <p role="alert" className="mt-8 text-danger">
        No se pudo comprobar tu sesión. Recarga la página.
      </p>
    );
  }

  if (session.data) {
    return (
      <section aria-label="Sesión" className="mt-8">
        <p>
          Ingresaste como <strong>{session.data.username}</strong>.
        </p>
        <Button
          variant="outline"
          className="mt-4"
          disabled={leave.isPending}
          onClick={() => leave.mutate()}
        >
          Cerrar sesión
        </Button>
        {leave.isError && (
          <p role="alert" className="mt-3 text-danger">
            {leave.error.message}
          </p>
        )}
        {children}
      </section>
    );
  }

  const action = mode === "login" ? "Ingresar" : "Crear cuenta";

  return (
    <form aria-label={action} className="mt-8 space-y-4" onSubmit={submit}>
      <label className="block text-sm font-medium">
        Usuario
        <Input
          className="mt-1"
          autoComplete="username"
          required
          value={username}
          onChange={(event) => setUsername(event.target.value)}
        />
      </label>
      <label className="block text-sm font-medium">
        Contraseña
        <Input
          className="mt-1"
          type="password"
          autoComplete={mode === "login" ? "current-password" : "new-password"}
          required
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
      </label>
      {enter.isError && (
        <p role="alert" className="text-sm text-danger">
          {enter.error.message}
        </p>
      )}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" disabled={enter.isPending}>
          {action}
        </Button>
        <Button variant="outline" onClick={switchMode}>
          {mode === "login" ? "No tengo cuenta" : "Ya tengo cuenta"}
        </Button>
      </div>
    </form>
  );
}
