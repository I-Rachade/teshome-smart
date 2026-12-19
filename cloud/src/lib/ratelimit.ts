import type { Env } from "../env";
import { HttpError } from "./http";

/**
 * Limite d'essais : au plus `max` appels par `windowSec` pour une clé (ex. "code:email:x@y.z").
 * Compteur dans D1, en une seule requête atomique.
 */
export async function rateLimit(env: Env, key: string, max: number, windowSec: number): Promise<void> {
  const now = Math.floor(Date.now() / 1000);
  const row = await env.DB.prepare(
    `INSERT INTO rate_limits (key, count, window_end) VALUES (?1, 1, ?2)
     ON CONFLICT(key) DO UPDATE SET
       count = CASE WHEN window_end <= ?3 THEN 1 ELSE count + 1 END,
       window_end = CASE WHEN window_end <= ?3 THEN ?2 ELSE window_end END
     RETURNING count`,
  )
    .bind(key, now + windowSec, now)
    .first<{ count: number }>();
  if (row && row.count > max) throw new HttpError(429, "too_many_requests");
}
