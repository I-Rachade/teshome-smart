/* Types des règles, identiques au schéma validé par l'API (cloud/src/lib/rules.ts). */

export interface Standard {
  enabled: boolean;
  shed_soc: Record<"1" | "2" | "3" | "4", number>;
  hysteresis: number;
  restore_stagger_s: number;
  surplus_soc: number;
  surplus_w: number;
  low_battery_alert_soc: number;
}

export type Trigger =
  | { type: "grid_lost" }
  | { type: "grid_back" }
  | { type: "soc_below"; value: number }
  | { type: "soc_above"; value: number }
  | { type: "surplus"; watts: number }
  | { type: "time"; at: string }
  | { type: "device_state"; device: number; on: boolean };

export type Condition =
  | { type: "time_between"; from: string; to: string }
  | { type: "days"; days: number[] }
  | { type: "soc_between"; min: number; max: number }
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
