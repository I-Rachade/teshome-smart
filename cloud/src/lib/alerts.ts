/*
 * Alertes : coupure et retour du réseau, batterie faible, boîtier hors ligne, messages des règles.
 * Enregistrées dans D1 (visibles dans l'app) et envoyées par e-mail aux membres qui les veulent.
 * Les notifications push (FCM / APNs) arrivent avec les apps Android et iPhone (étape 4).
 */
import type { Env } from "../env";
import { newId } from "./crypto";

export type AlertKind = "grid_lost" | "grid_back" | "low_battery" | "hub_offline" | "hub_online" | "rule";

export async function createAlert(env: Env, homeId: string, kind: AlertKind, message: string): Promise<void> {
  await env.DB.prepare("INSERT INTO alerts (id, home_id, kind, message, created_at) VALUES (?, ?, ?, ?, ?)")
    .bind(newId(), homeId, kind, message, Date.now())
    .run();
  await emailMembers(env, homeId, message);
}

async function emailMembers(env: Env, homeId: string, message: string): Promise<void> {
  if (!env.EMAIL) return;
  const home = await env.DB.prepare("SELECT name FROM homes WHERE id = ?").bind(homeId).first<{ name: string }>();
  const { results } = await env.DB.prepare(
    `SELECT u.email FROM home_members m JOIN users u ON u.id = m.user_id
     WHERE m.home_id = ? AND m.notify = 1 AND u.deleted_at IS NULL AND (m.expires_at IS NULL OR m.expires_at > ?)`,
  )
    .bind(homeId, Date.now())
    .all<{ email: string }>();
  const subject = `TES-HOME SMART · ${home?.name ?? "Maison"} : ${message}`.slice(0, 150);
  for (const r of results) {
    try {
      await env.EMAIL.send({
        from: env.MAIL_FROM,
        to: r.email,
        subject,
        text: `${message}\n\nOuvrez l'application TES-HOME SMART pour voir l'état de la maison : ${env.APP_ORIGIN}`,
      });
    } catch (e) {
      // Une adresse en échec ne doit pas empêcher les autres alertes.
      console.error("alerte e-mail non envoyée", (e as Error).message);
    }
  }
}
