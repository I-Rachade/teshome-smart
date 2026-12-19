"use client";
/*
 * Petit cache des réponses de l'API, partagé entre les onglets : en changeant d'onglet, l'écran s'affiche tout
 * de suite avec les dernières données, puis se met à jour (comme une app). Rien n'est écrit sur le disque :
 * seul l'identifiant de la maison choisie est gardé dans le navigateur.
 */
import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { api } from "./api";

const cache = new Map<string, unknown>();
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());
const subscribe = (l: () => void) => {
  listeners.add(l);
  return () => listeners.delete(l);
};

export function setCached(path: string, value: unknown) {
  cache.set(path, value);
  emit();
}

export async function refresh<T>(path: string): Promise<T> {
  const v = await api<T>(path);
  setCached(path, v);
  return v;
}

/** Données de l'API avec rechargement : `every` en ms pour un suivi en direct. */
export function useApi<T>(path: string | null, every?: number) {
  const data = useSyncExternalStore(
    subscribe,
    () => (path ? (cache.get(path) as T | undefined) : undefined),
    () => undefined,
  );
  const [error, setError] = useState<unknown>(null);
  const reload = useCallback(async () => {
    if (!path) return;
    try {
      await refresh<T>(path);
      setError(null);
    } catch (e) {
      setError(e);
    }
  }, [path]);
  useEffect(() => {
    void reload();
    if (!every) return;
    const t = setInterval(() => {
      if (document.visibilityState === "visible") void reload();
    }, every);
    return () => clearInterval(t);
  }, [reload, every]);
  return { data, error, reload };
}

// --- Maison choisie ---

const HOME_KEY = "teshome.home";
let currentHome: string | null = null;

export function getHomeId(): string | null {
  if (currentHome === null && typeof window !== "undefined") currentHome = localStorage.getItem(HOME_KEY);
  return currentHome;
}

export function setHomeId(id: string | null) {
  currentHome = id;
  if (id) localStorage.setItem(HOME_KEY, id);
  else localStorage.removeItem(HOME_KEY);
  emit();
}

export function useHomeId(): string | null {
  return useSyncExternalStore(subscribe, getHomeId, () => null);
}

/** Retour tactile léger (Android) quand on touche un interrupteur. */
export function haptic(ms = 10) {
  try {
    navigator.vibrate?.(ms);
  } catch {
    /* non disponible */
  }
}
