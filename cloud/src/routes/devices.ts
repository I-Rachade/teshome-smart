import { z } from "zod";
import { requireHome } from "../lib/access";
import { audit } from "../lib/audit";
import { requireUser } from "../lib/auth";
import { newId } from "../lib/crypto";
import { body, HttpError, json, type Router } from "../lib/http";
import { callHub, hubOfHome } from "../lib/hubs";
import { rateLimit } from "../lib/ratelimit";

export function deviceRoutes(r: Router) {
  r.get("/api/homes/:homeId/devices", async (c) => {
    const user = await requireUser(c);
    await requireHome(c.env, user.id, c.params.homeId!, "view");
    const { results } = await c.env.DB.prepare(
      `SELECT id, hub_device_id, name, kind, model, priority, surplus_load, is_on, reachable, updated_at
       FROM devices WHERE home_id = ? ORDER BY priority, name`,
    )
      .bind(c.params.homeId)
      .all();
    return json({ devices: results });
  });

  /** Nom, priorité (1 Essentiel à 4 Climatisation), charge autorisée en surplus solaire. */
  r.patch("/api/homes/:homeId/devices/:deviceId", async (c) => {
    const user = await requireUser(c);
    const homeId = c.params.homeId!;
    await requireHome(c.env, user.id, homeId, "editDevices");
    const b = await body(
      c,
      z
        .object({
          name: z.string().trim().min(1).max(80).optional(),
          priority: z.number().int().min(1).max(4).optional(),
          surplus_load: z.boolean().optional(),
        })
        .strict(),
    );
    const res = await c.env.DB.prepare(
      `UPDATE devices SET name = COALESCE(?, name), priority = COALESCE(?, priority), surplus_load = COALESCE(?, surplus_load),
       updated_at = ? WHERE id = ? AND home_id = ?`,
    )
      .bind(b.name ?? null, b.priority ?? null, b.surplus_load === undefined ? null : b.surplus_load ? 1 : 0, Date.now(), c.params.deviceId, homeId)
      .run();
    if (res.meta.changes !== 1) throw new HttpError(404, "not_found");
    await audit(c.env, user.id, homeId, "device_updated", { device: c.params.deviceId, ...b }, c.ip);
    // Les priorités font partie des règles du boîtier : on les lui renvoie.
    if (b.priority !== undefined || b.surplus_load !== undefined) {
      // Nouvelle version des règles : un boîtier hors ligne verra la différence à sa reconnexion.
      await c.env.DB.prepare("UPDATE rule_sets SET version = version + 1, updated_by = ?, updated_at = ? WHERE home_id = ?")
        .bind(user.id, Date.now(), homeId)
        .run();
      const serial = await hubOfHome(c.env, homeId);
      if (serial) await callHub(c.env, serial, "/rules", {});
    }
    return json({ ok: true });
  });

  /**
   * Allumer ou éteindre un appareil, à distance. La commande manuelle est respectée par les règles
   * pendant `hold_minutes` (par défaut 60 min) ; ensuite les règles reprennent la main.
   */
  r.post("/api/homes/:homeId/devices/:deviceId/command", async (c) => {
    const user = await requireUser(c);
    const homeId = c.params.homeId!;
    await requireHome(c.env, user.id, homeId, "command");
    await rateLimit(c.env, `cmd:user:${user.id}`, 60, 60);
    const b = await body(c, z.object({ on: z.boolean(), hold_minutes: z.number().int().min(0).max(24 * 60).default(60) }).strict());
    const dev = await c.env.DB.prepare("SELECT hub_device_id FROM devices WHERE id = ? AND home_id = ?")
      .bind(c.params.deviceId, homeId)
      .first<{ hub_device_id: number }>();
    if (!dev) throw new HttpError(404, "not_found");
    const serial = await hubOfHome(c.env, homeId);
    if (!serial) throw new HttpError(404, "no_hub");
    const res = await callHub<{ ok: boolean; err?: string }>(c.env, serial, "/command", {
      id: newId(),
      device: dev.hub_device_id,
      on: b.on,
      hold_s: b.hold_minutes * 60,
    });
    await audit(c.env, user.id, homeId, "device_command", { device: c.params.deviceId, on: b.on, ok: res.ok, err: res.err }, c.ip);
    if (!res.ok) throw new HttpError(res.err === "hub_offline" ? 503 : 504, res.err ?? "hub_error");
    await c.env.DB.prepare("UPDATE devices SET is_on = ?, updated_at = ? WHERE id = ?").bind(b.on ? 1 : 0, Date.now(), c.params.deviceId).run();
    return json({ ok: true });
  });
}
