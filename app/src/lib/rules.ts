/* Types des règles, identiques au schéma validé par l'API (cloud/src/lib/rules.ts). */

export interface Standard {
  enabled: boolean;
  shed_soc: Record<"1" | "2" | "3" | "4", number>;
  hysteresis: number;
  restore_stagger_s: number;
  surplus_soc: number;
  surplus_w: number;
  low_battery_alert_soc: number;
  soc_source: SocSource;
  voltage_curve: VPoint[];
}

export type SocSource = "auto" | "inverter" | "voltage";
export interface VPoint {
  v: number;
  soc: number;
}

export const SOC_SOURCES: { value: SocSource; label: string; text: string }[] = [
  { value: "auto", label: "Auto", text: "Pourcentage du convertisseur, ou calculé avec la tension s'il ne le donne pas." },
  { value: "inverter", label: "Convertisseur", text: "Toujours le pourcentage donné par le convertisseur Felicity." },
  { value: "voltage", label: "Tension", text: "Toujours calculé avec la tension de la batterie et la courbe ci-dessous." },
];

const r2 = (x: number) => Math.round(x * 100) / 100;
/** Tension au repos d'une cellule LiFePO4 (3,2 V) et d'un élément plomb (2 V), par pourcentage. */
const LFP_CELL: VPoint[] = [
  { v: 2.75, soc: 0 }, { v: 3.0, soc: 10 }, { v: 3.15, soc: 20 }, { v: 3.2, soc: 30 }, { v: 3.225, soc: 40 },
  { v: 3.25, soc: 60 }, { v: 3.275, soc: 80 }, { v: 3.325, soc: 95 }, { v: 3.4, soc: 100 },
];
const LEAD_CELL: VPoint[] = [
  { v: 1.967, soc: 0 }, { v: 2.0, soc: 25 }, { v: 2.033, soc: 50 }, { v: 2.067, soc: 75 }, { v: 2.117, soc: 100 },
];
const scale = (cell: VPoint[], n: number) => cell.map((p) => ({ v: r2(p.v * n), soc: p.soc }));

/** Courbes toutes prêtes (batterie au repos). À ajuster si la batterie de la maison est différente. */
export const BATTERY_PRESETS: { id: string; label: string; curve: VPoint[] }[] = [
  { id: "lfp48", label: "Lithium 48 V", curve: scale(LFP_CELL, 16) },
  { id: "lfp24", label: "Lithium 24 V", curve: scale(LFP_CELL, 8) },
  { id: "lfp12", label: "Lithium 12 V", curve: scale(LFP_CELL, 4) },
  { id: "pb48", label: "Plomb / gel 48 V", curve: scale(LEAD_CELL, 24) },
  { id: "pb24", label: "Plomb / gel 24 V", curve: scale(LEAD_CELL, 12) },
  { id: "pb12", label: "Plomb / gel 12 V", curve: scale(LEAD_CELL, 6) },
];

export function presetOf(curve: VPoint[]): string | null {
  const k = JSON.stringify(curve);
  return BATTERY_PRESETS.find((p) => JSON.stringify(p.curve) === k)?.id ?? null;
}

/** Même calcul que rules_soc_from_voltage() du firmware. Renvoie null si la courbe est inutilisable. */
export function socFromVoltage(curve: VPoint[], v: number | null | undefined): number | null {
  if (!v || curve.length < 2) return null;
  for (let i = 1; i < curve.length; i++) if (curve[i]!.v <= curve[i - 1]!.v || curve[i]!.soc < curve[i - 1]!.soc) return null;
  if (v <= curve[0]!.v) return curve[0]!.soc;
  const last = curve[curve.length - 1]!;
  if (v >= last.v) return last.soc;
  for (let i = 1; i < curve.length; i++) {
    const a = curve[i - 1]!;
    const b = curve[i]!;
    if (v <= b.v) return Math.round(a.soc + ((b.soc - a.soc) * (v - a.v)) / (b.v - a.v));
  }
  return last.soc;
}

export const fmtV = (v: number) => `${v.toLocaleString("fr-FR", { maximumFractionDigits: 2 })} V`;

export type Trigger =
  | { type: "grid_lost" }
  | { type: "grid_back" }
  | { type: "soc_below"; value: number }
  | { type: "soc_above"; value: number }
  | { type: "voltage_below"; volts: number }
  | { type: "voltage_above"; volts: number }
  | { type: "surplus"; watts: number }
  | { type: "time"; at: string }
  | { type: "device_state"; device: number; on: boolean };

export type Condition =
  | { type: "time_between"; from: string; to: string }
  | { type: "days"; days: number[] }
  | { type: "soc_between"; min: number; max: number }
  | { type: "voltage_between"; min: number; max: number }
  | { type: "grid"; present: boolean };

export type Action =
  | { type: "off"; devices: number[] }
  | { type: "on"; devices: number[] }
  | { type: "notify"; message: string }
  | { type: "wait"; seconds: number };

export interface CustomRule {
  id: string;
  name: string;
  enabled: boolean;
  when: Trigger;
  if: Condition[];
  then: Action[];
}

export interface RuleSet {
  standard: Standard;
  custom: CustomRule[];
}

export function describeTrigger(t: Trigger, name: (id: number) => string): string {
  switch (t.type) {
    case "grid_lost": return "Coupure du réseau";
    case "grid_back": return "Retour du réseau";
    case "soc_below": return `Batterie sous ${t.value} %`;
    case "soc_above": return `Batterie au-dessus de ${t.value} %`;
    case "voltage_below": return `Batterie sous ${fmtV(t.volts)}`;
    case "voltage_above": return `Batterie au-dessus de ${fmtV(t.volts)}`;
    case "surplus": return `Surplus solaire de ${t.watts} W`;
    case "time": return `À ${t.at}`;
    case "device_state": return `${name(t.device)} ${t.on ? "allumé" : "éteint"}`;
  }
}

export function describeCondition(c: Condition): string {
  switch (c.type) {
    case "time_between": return `entre ${c.from} et ${c.to}`;
    case "days": return `les jours ${c.days.map((d) => ["dim", "lun", "mar", "mer", "jeu", "ven", "sam"][d]).join(", ")}`;
    case "soc_between": return `batterie entre ${c.min} et ${c.max} %`;
    case "voltage_between": return `batterie entre ${fmtV(c.min)} et ${fmtV(c.max)}`;
    case "grid": return c.present ? "réseau présent" : "réseau coupé";
  }
}

export function describeAction(a: Action, name: (id: number) => string): string {
  switch (a.type) {
    case "off": return `éteindre ${a.devices.map(name).join(", ")}`;
    case "on": return `allumer ${a.devices.map(name).join(", ")}`;
    case "notify": return `me prévenir : « ${a.message} »`;
    case "wait": return `attendre ${a.seconds} s`;
  }
}
