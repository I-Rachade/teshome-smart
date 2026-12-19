/*
 * Messages échangés entre le boîtier et le cloud sur la liaison WebSocket (TLS).
 * Voir docs/protocole-cloud.md. Tout message reçu du boîtier est validé ici ; le reste est ignoré.
 */
import { z } from "zod";
import type { RuleSet } from "./rules";

export const PROTOCOL_VERSION = 1;
export const MAX_HUB_MESSAGE = 16 * 1024;

const pct = z.number().int().min(0).max(100);
const watts = z.number().int().min(-1_000_000).max(1_000_000);

export const hubAuthMsg = z.object({ t: z.literal("auth"), sig: z.string().min(16).max(200) }).strict();

export const hubDevice = z
  .object({
    id: z.number().int().min(1).max(65535),
    kind: z.enum(["zigbee", "tuya_wifi"]),
    model: z.string().max(64).optional(),
    on: z.boolean().nullable(),
    reachable: z.boolean(),
  })
  .strict();

export const hubMsg = z.discriminatedUnion("t", [
  z
    .object({
      t: z.literal("hello"),
      v: z.number().int(),
      fw: z.string().max(32),
      rules_version: z.number().int().min(0),
    })
    .strict(),
  z
    .object({
      t: z.literal("tel"),
      valid: z.boolean(),
      /** Pourcentage utilisé par les règles, et d'où il vient (convertisseur ou tension de la batterie). */
      soc: pct.nullable(),
      soc_src: z.enum(["inverter", "voltage"]).nullable().optional(),
      /** Tension de la batterie mesurée par le boîtier (entrée 10 à 60 V). */
      battery_v: z.number().min(0).max(80).nullable().optional(),
      grid: z.boolean().nullable(),
      pv_w: watts.nullable(),
      load_w: watts.nullable(),
      battery_w: watts.nullable(),
    })
    .strict(),
  z.object({ t: z.literal("devices"), list: z.array(hubDevice).max(256) }).strict(),
  z.object({ t: z.literal("state"), id: z.number().int().min(1).max(65535), on: z.boolean(), by: z.enum(["rule", "manual", "local"]) }).strict(),
  z.object({ t: z.literal("ack"), id: z.string().max(64), ok: z.boolean(), err: z.string().max(100).optional() }).strict(),
  z.object({ t: z.literal("rules_applied"), version: z.number().int().min(0) }).strict(),
  z.object({ t: z.literal("notify"), rule: z.string().max(32), message: z.string().max(200) }).strict(),
  z.object({ t: z.literal("ping") }).strict(),
]);

export type HubMsg = z.infer<typeof hubMsg>;

/** Messages envoyés par le cloud au boîtier. */
export type CloudMsg =
  | { t: "challenge"; nonce: string; v: number }
  | { t: "welcome" }
  | { t: "cmd"; id: string; device: number; on: boolean; hold_s: number }
  | { t: "rules"; version: number; body: RuleSet; devices: { id: number; priority: number; surplus: boolean }[] }
  | { t: "permit_join"; id: string; seconds: number }
  | { t: "vbat_cal"; id: string; mv: number }
  | { t: "pong" }
  | { t: "error"; code: string };

/** Texte signé par le boîtier pour prouver son identité. */
export function authMessage(serial: string, nonce: string): string {
  return `teshome-hub-v1|${serial}|${nonce}`;
}
