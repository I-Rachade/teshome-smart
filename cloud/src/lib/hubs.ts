import type { Env } from "../env";

export const SERIAL_RE = /^[A-Z0-9-]{6,32}$/;

export function hubStub(env: Env, serial: string): DurableObjectStub {
  return env.HUBS.get(env.HUBS.idFromName(serial));
}

/** Appel interne au Durable Object du boîtier. */
export async function callHub<T>(env: Env, serial: string, path: string, payload?: unknown): Promise<T> {
  const res = await hubStub(env, serial).fetch(`https://hub${path}`, {
    method: payload === undefined ? "GET" : "POST",
    headers: { "x-hub-serial": serial, "content-type": "application/json" },
    body: payload === undefined ? undefined : JSON.stringify(payload),
  });
  return (await res.json()) as T;
}

export async function hubOfHome(env: Env, homeId: string): Promise<string | null> {
  const row = await env.DB.prepare("SELECT serial FROM hubs WHERE home_id = ? AND revoked_at IS NULL LIMIT 1")
    .bind(homeId)
    .first<{ serial: string }>();
  return row?.serial ?? null;
}
