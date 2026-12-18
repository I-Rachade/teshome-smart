/*
 * Règles d'une maison : la règle standard TES-HOME (seuils par priorité, comme firmware/components/rules)
 * et les règles du client (QUAND + SI + ALORS). Validées ici, stockées dans D1, puis copiées dans le
 * boîtier qui les exécute seul, même sans internet.
 */
import { z } from "zod";

const hhmm = z.string().regex(/^([01]\d|2[0-3]):[0-5]\d$/, "heure HH:MM");
const deviceRef = z.number().int().min(1).max(65535);
const pct = z.number().int().min(0).max(100);

/** Tension de batterie : le boîtier accepte 10 à 60 V (batteries 12, 24, 36 et 48 V). */
const volts = z.number().min(10).max(60);

/** Point de la courbe tension -> pourcentage (tension au repos, à 0,01 V près). */
/** Batterie lithium LiFePO4 48 V (16 cellules) au repos : même courbe que rules_default_config() du firmware. */
export const LFP48 = [
  { v: 44, soc: 0 },
  { v: 48, soc: 10 },
  { v: 50.4, soc: 20 },
  { v: 51.2, soc: 30 },
  { v: 51.6, soc: 40 },
  { v: 52, soc: 60 },
  { v: 52.4, soc: 80 },
  { v: 53.2, soc: 95 },
  { v: 54.4, soc: 100 },
];

const vpoint = z.object({ v: volts.multipleOf(0.01), soc: pct }).strict();

/** Seuil de coupure sans réseau : 0 = jamais coupé, 101 = coupé dès la coupure. */
const shedSoc = z.number().int().min(0).max(101);

export const standardSchema = z
  .object({
    enabled: z.boolean(),
    /** Index = priorité 1 à 4 (1 Essentiel, 2 Confort, 3 Gros consommateurs, 4 Climatisation). */
    shed_soc: z.object({ "1": shedSoc, "2": shedSoc, "3": shedSoc, "4": shedSoc }),
    hysteresis: z.number().int().min(0).max(50),
    restore_stagger_s: z.number().int().min(0).max(600),
    surplus_soc: pct,
    surplus_w: z.number().int().min(0).max(100_000),
    low_battery_alert_soc: pct,
    /**
     * Pourcentage utilisé par les règles : « auto » = celui du convertisseur, sinon calculé avec la tension
     * de la batterie ; « inverter » = convertisseur seulement ; « voltage » = tension seulement.
     */
    soc_source: z.enum(["auto", "inverter", "voltage"]).default("auto"),
    /** Courbe de la batterie de la maison : 2 à 12 points, tensions et pourcentages croissants. */
    voltage_curve: z.array(vpoint).min(2).max(12).default(() => LFP48.map((p) => ({ ...p }))),
  })
  .strict()
  .superRefine((s, ctx) => {
    for (let i = 1; i < s.voltage_curve.length; i++) {
      const a = s.voltage_curve[i - 1]!;
      const b = s.voltage_curve[i]!;
      if (b.v <= a.v || b.soc < a.soc) {
        ctx.addIssue({ code: "custom", path: ["voltage_curve", i], message: "tensions et pourcentages doivent monter" });
      }
    }
  });

const trigger = z.discriminatedUnion("type", [
  z.object({ type: z.literal("grid_lost") }).strict(),
  z.object({ type: z.literal("grid_back") }).strict(),
  z.object({ type: z.literal("soc_below"), value: pct }).strict(),
  z.object({ type: z.literal("soc_above"), value: pct }).strict(),
  z.object({ type: z.literal("voltage_below"), volts }).strict(),
  z.object({ type: z.literal("voltage_above"), volts }).strict(),
  z.object({ type: z.literal("surplus"), watts: z.number().int().min(0).max(100_000) }).strict(),
  z.object({ type: z.literal("time"), at: hhmm }).strict(),
  z.object({ type: z.literal("device_state"), device: deviceRef, on: z.boolean() }).strict(),
]);

const condition = z.discriminatedUnion("type", [
  z.object({ type: z.literal("time_between"), from: hhmm, to: hhmm }).strict(),
  z.object({ type: z.literal("days"), days: z.array(z.number().int().min(0).max(6)).min(1).max(7) }).strict(),
  z.object({ type: z.literal("soc_between"), min: pct, max: pct }).strict(),
  z.object({ type: z.literal("voltage_between"), min: volts, max: volts }).strict(),
  z.object({ type: z.literal("grid"), present: z.boolean() }).strict(),
]);

const action = z.discriminatedUnion("type", [
  z.object({ type: z.literal("off"), devices: z.array(deviceRef).min(1).max(32) }).strict(),
  z.object({ type: z.literal("on"), devices: z.array(deviceRef).min(1).max(32) }).strict(),
  z.object({ type: z.literal("notify"), message: z.string().trim().min(1).max(200) }).strict(),
  z.object({ type: z.literal("wait"), seconds: z.number().int().min(1).max(3600) }).strict(),
]);

export const customRuleSchema = z
  .object({
    id: z.string().regex(/^[A-Za-z0-9_-]{1,32}$/),
    name: z.string().trim().min(1).max(80),
    enabled: z.boolean(),
    when: trigger,
    if: z.array(condition).max(5),
    then: z.array(action).min(1).max(10),
  })
  .strict();

export const ruleSetSchema = z
  .object({
    standard: standardSchema,
    custom: z.array(customRuleSchema).max(50),
  })
  .strict()
  .superRefine((rs, ctx) => {
    const ids = new Set<string>();
    rs.custom.forEach((r, i) => {
      if (ids.has(r.id)) ctx.addIssue({ code: "custom", path: ["custom", i, "id"], message: "identifiant en double" });
      ids.add(r.id);
      r.if.forEach((cond, j) => {
        if ((cond.type === "soc_between" || cond.type === "voltage_between") && cond.min > cond.max) {
          ctx.addIssue({ code: "custom", path: ["custom", i, "if", j], message: "min > max" });
        }
      });
    });
  });

export type RuleSet = z.infer<typeof ruleSetSchema>;
export type CustomRule = z.infer<typeof customRuleSchema>;

/**
 * Règle standard TES-HOME (identique à rules_default_config() du firmware) :
 * clim coupée dès la coupure, gros consommateurs sous 60 %, confort sous 30 %, essentiel jamais ;
 * retour 10 points au-dessus du seuil ; rallumage d'un appareil toutes les 30 s ;
 * surplus solaire au-dessus de 95 % ; alerte batterie faible sous 20 %.
 */
export function defaultRuleSet(): RuleSet {
  return {
    standard: {
      enabled: true,
      shed_soc: { "1": 0, "2": 30, "3": 60, "4": 101 },
      hysteresis: 10,
      restore_stagger_s: 30,
      surplus_soc: 95,
      surplus_w: 800,
      low_battery_alert_soc: 20,
      soc_source: "auto",
      voltage_curve: LFP48.map((p) => ({ ...p })),
    },
    custom: [],
  };
}

/** Relit des règles enregistrées (les anciennes reçoivent les réglages ajoutés depuis, avec leur valeur par défaut). */
export function loadRuleSet(body: string): RuleSet {
  const r = ruleSetSchema.safeParse(JSON.parse(body));
  return r.success ? r.data : defaultRuleSet();
}

/** Numéros d'appareils (côté boîtier) utilisés par les règles du client. */
export function referencedDevices(rs: RuleSet): Set<number> {
  const out = new Set<number>();
  for (const r of rs.custom) {
    if (r.when.type === "device_state") out.add(r.when.device);
    for (const a of r.then) if (a.type === "on" || a.type === "off") a.devices.forEach((d) => out.add(d));
  }
  return out;
}
