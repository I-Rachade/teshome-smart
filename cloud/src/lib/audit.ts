import type { Env } from "../env";

/** Journal des commandes et changements : qui, quoi, quand, d'où. */
export async function audit(
  env: Env,
  actor: string,
  homeId: string | null,
  action: string,
  detail: unknown,
  ip: string,
): Promise<void> {
  await env.DB.prepare("INSERT INTO audit_log (ts, actor, home_id, action, detail, ip) VALUES (?, ?, ?, ?, ?, ?)")
    .bind(Date.now(), actor, homeId, action, detail === undefined ? null : JSON.stringify(detail), ip)
    .run();
}
