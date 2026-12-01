"use client";

import { useCallback, useEffect, useState } from "react";
import { API_BASE } from "@/app/lib/constants";

export class ApiError extends Error {
  constructor(public status: number) {
    super(`HTTP ${status}`);
  }
}

/** Appel GET à l'API Chrysus. Lève une ApiError si la réponse n'est pas 2xx. */
export async function fetchApi<T>(path: string): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`);
  if (!r.ok) throw new ApiError(r.status);
  return r.json();
}

// Réponses gardées pour la durée de la session (ex. explications d'événements, qui ne changent pas)
const sessionCache = new Map<string, Promise<unknown>>();

function load<T>(path: string, cached: boolean): Promise<T> {
  if (!cached) return fetchApi<T>(path);
  if (!sessionCache.has(path)) {
    const p = fetchApi<T>(path);
    p.catch(() => sessionCache.delete(path));  // un échec ne reste pas en cache
    sessionCache.set(path, p);
  }
  return sessionCache.get(path) as Promise<T>;
}

type ApiState<T> = { data: T | null; error: boolean; loading: boolean; reload: () => void };

/**
 * Charge `path` au montage et à chaque changement de `path` (`null` = ne rien charger).
 * `reload()` relance la requête (en ignorant le cache de session).
 */
export function useApi<T>(path: string | null, { sessionCache: cached = false } = {}): ApiState<T> {
  const [data, setData]       = useState<T | null>(null);
  const [error, setError]     = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!path) return;
    let cancelled = false;  // ignore une réponse arrivée après démontage ou changement de path
    setData(null);
    setError(false);
    load<T>(path, cached)
      .then((d) => { if (!cancelled) setData(d); })
      .catch(() => { if (!cancelled) setError(true); });
    return () => { cancelled = true; };
  }, [path, cached, attempt]);

  const reload = useCallback(() => {
    if (path) sessionCache.delete(path);
    setAttempt((n) => n + 1);
  }, [path]);

  return { data, error, loading: path !== null && data === null && !error, reload };
}
