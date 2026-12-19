import type { Latest } from "./api";

export interface Dashboard {
  home: { id: string; name: string; timezone: string; battery_wh: number | null };
  role: "owner" | "member" | "installer";
  hub: { serial: string; online: boolean; latest: Latest | null; firmware: string | null; last_seen_at: number | null } | null;
  avg_load_w: number | null;
}

export const watts = (v: number | null | undefined) =>
  v == null ? "–" : Math.abs(v) >= 1000 ? `${(v / 1000).toFixed(1).replace(".", ",")} kW` : `${Math.round(v)} W`;

/** Autonomie : énergie restante (capacité × SOC) ÷ consommation moyenne des 10 dernières minutes. */
export function autonomy(d: Dashboard): string | null {
  const l = d.hub?.latest;
  if (!l?.valid || l.soc == null || !d.home.battery_wh) return null;
  const load = d.avg_load_w ?? l.load_w;
  if (!load || load <= 0) return null;
  const h = (d.home.battery_wh * l.soc) / 100 / load;
  if (h > 72) return "plus de 3 jours";
  return h >= 1 ? `${Math.floor(h)} h ${String(Math.round((h % 1) * 60)).padStart(2, "0")}` : `${Math.round(h * 60)} min`;
}

export type Status = "nohub" | "offline" | "noread" | "outage" | "grid";

export function status(d: Dashboard): Status {
  if (!d.hub) return "nohub";
  if (!d.hub.online) return "offline";
  const l = d.hub.latest;
  if (!l || !l.valid) return "noread";
  return l.grid === false ? "outage" : "grid";
}

export function ago(ts: number): string {
  const s = Math.round((Date.now() - ts) / 1000);
  if (s < 60) return "à l'instant";
  if (s < 3600) return `il y a ${Math.round(s / 60)} min`;
  if (s < 86400) return `il y a ${Math.round(s / 3600)} h`;
  return new Date(ts).toLocaleDateString("fr-FR", { day: "numeric", month: "short" });
}
