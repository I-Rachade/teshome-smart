import { z } from "zod";
import { requireHome } from "../lib/access";
import { requireUser } from "../lib/auth";
import { body, json, type Router } from "../lib/http";

export function historyRoutes(r: Router) {
  r.get("/api/homes/:homeId/alerts", async (c) => {
    const user = await requireUser(c);
    await requireHome(c.env, user.id, c.params.homeId!, "view");
    const { results } = await c.env.DB.prepare(
      "SELECT id, kind, message, created_at, read_at FROM alerts WHERE home_id = ? ORDER BY created_at DESC LIMIT 100",
    )
      .bind(c.params.homeId)
      .all();
    return json({ alerts: results });
  });

  r.post("/api/homes/:homeId/alerts/read", async (c) => {
    const user = await requireUser(c);
    await requireHome(c.env, user.id, c.params.homeId!, "view");
    await body(c, z.object({}).strict());
    await c.env.DB.prepare("UPDATE alerts SET read_at = ? WHERE home_id = ? AND read_at IS NULL").bind(Date.now(), c.params.homeId).run();
    return json({ ok: true });
  });

  /** Courbes batterie, PV, consommation : `hours` dernières heures (au plus 7 jours). */
  r.get("/api/homes/:homeId/telemetry", async (c) => {
    const user = await requireUser(c);
    await requireHome(c.env, user.id, c.params.homeId!, "view");
    const hours = Math.min(Math.max(Number(c.url.searchParams.get("hours") ?? "24") || 24, 1), 168);
    const { results } = await c.env.DB.prepare(
      "SELECT ts, soc, grid, pv_w, load_w, battery_w, battery_v FROM telemetry WHERE home_id = ? AND ts > ? ORDER BY ts LIMIT 10080",
    )
      .bind(c.params.homeId, Date.now() - hours * 3_600_000)
      .all();
    return json({ points: results });
  });

  /** Journal des commandes et changements de la maison (propriétaire et installateur). */
  r.get("/api/homes/:homeId/audit", async (c) => {
    const user = await requireUser(c);
    await requireHome(c.env, user.id, c.params.homeId!, "editRules");
    const { results } = await c.env.DB.prepare(
      `SELECT a.ts, a.action, a.detail, COALESCE(u.email, a.actor) AS actor FROM audit_log a LEFT JOIN users u ON u.id = a.actor
       WHERE a.home_id = ? ORDER BY a.ts DESC LIMIT 200`,
    )
      .bind(c.params.homeId)
      .all();
    return json({ entries: results });
  });
}
