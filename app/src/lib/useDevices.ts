"use client";
import { useState } from "react";
import { api, errorText, type Device } from "./api";
import { haptic, setCached, useApi } from "./store";
import { toast } from "@/components/ui";

/** Liste des appareils et commande à distance avec mise à jour immédiate de l'écran (annulée si le boîtier refuse). */
export function useDevices(homeId: string, every = 5000) {
  const path = `/homes/${homeId}/devices`;
  const q = useApi<{ devices: Device[] }>(path, every);
  const [busy, setBusy] = useState<string | null>(null);

  async function toggle(d: Device) {
    if (busy) return;
    haptic();
    const on = d.is_on !== 1;
    const before = q.data;
    setCached(path, { devices: (before?.devices ?? []).map((x) => (x.id === d.id ? { ...x, is_on: on ? 1 : 0 } : x)) });
    setBusy(d.id);
    try {
      await api(`/homes/${homeId}/devices/${d.id}/command`, { body: { on } });
    } catch (e) {
      setCached(path, before);
      toast(`${d.name} : ${errorText(e)}`, "err");
    } finally {
      setBusy(null);
    }
  }
  return { ...q, busy, toggle };
}
