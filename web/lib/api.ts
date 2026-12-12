"use client";
import { useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${API}${path}`, init);
  if (!r.ok) {
    const body = await r.json().catch(() => ({ detail: r.statusText }));
    throw new Error(body.detail ?? r.statusText);
  }
  return r.json();
}

export const post = <T,>(path: string) => request<T>(path, { method: "POST" });

/** Charge une route de l'API ; `refreshMs` > 0 -> rafraîchissement périodique ; `reloadKey` change -> rechargement. */
export function useApi<T>(path: string, refreshMs = 0, reloadKey = 0) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    const load = () =>
      request<T>(path)
        .then((d) => alive && (setData(d), setError(null)))
        .catch((e) => alive && setError(e.message));
    load();
    const id = refreshMs ? setInterval(load, refreshMs) : undefined;
    return () => { alive = false; if (id) clearInterval(id); };
  }, [path, refreshMs, reloadKey]);
  return { data, error };
}
