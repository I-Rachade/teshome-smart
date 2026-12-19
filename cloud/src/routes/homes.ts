import { z } from "zod";
import { requireHome, roleIn } from "../lib/access";
import { audit } from "../lib/audit";
import { normalizeEmail, requireUser } from "../lib/auth";
import { newId } from "../lib/crypto";
import { body, HttpError, json, type Router } from "../lib/http";
import { callHub, hubOfHome } from "../lib/hubs";
import { defaultRuleSet } from "../lib/rules";

const homeBody = z
  .object({
    name: z.string().trim().min(1).max(80),
    timezone: z.string().regex(/^[A-Za-z_]+\/[A-Za-z_]+$/).max(64).optional(),
    battery_wh: z.number().int().min(0).max(1_000_000).nullable().optional(),
  })
  .strict();

const MAX_INSTALLER_DAYS = 30;

export function homeRoutes(r: Router) {
  r.get("/api/homes", async (c) => {
    const user = await requireUser(c);
    const { results } = await c.env.DB.prepare(
      `SELECT h.id, h.name, m.role, hb.serial AS hub_serial, hb.online AS hub_online
       FROM home_members m JOIN homes h ON h.id = m.home_id
       LEFT JOIN hubs hb ON hb.home_id = h.id AND hb.revoked_at IS NULL
       WHERE m.user_id = ? AND (m.expires_at IS NULL OR m.expires_at > ?) ORDER BY h.name`,
    )
      .bind(user.id, Date.now())
      .all();
    return json({ homes: results });
  });

  r.post("/api/homes", async (c) => {
    const user = await requireUser(c);
    const b = await body(c, homeBody);
    const id = newId();
    const now = Date.now();
    await c.env.DB.batch([
      c.env.DB.prepare("INSERT INTO homes (id, name, timezone, battery_wh, created_at) VALUES (?, ?, ?, ?, ?)").bind(
        id,
        b.name,
        b.timezone ?? "Africa/Lome",
        b.battery_wh ?? null,
        now,
      ),
      c.env.DB.prepare("INSERT INTO home_members (home_id, user_id, role, created_at) VALUES (?, ?, 'owner', ?)").bind(id, user.id, now),
      c.env.DB.prepare("INSERT INTO rule_sets (home_id, version, body, updated_by, updated_at) VALUES (?, 1, ?, ?, ?)").bind(
        id,
        JSON.stringify(defaultRuleSet()),
        user.id,
        now,
      ),
    ]);
    await audit(c.env, user.id, id, "home_created", { name: b.name }, c.ip);
    return json({ id }, 201);
  });

  /** Tableau de bord : maison, rôle, boîtier, dernière mesure, autonomie estimée. */
  r.get("/api/homes/:homeId", async (c) => {
    const user = await requireUser(c);
    const role = await requireHome(c.env, user.id, c.params.homeId!, "view");
    const home = await c.env.DB.prepare("SELECT id, name, timezone, battery_wh FROM homes WHERE id = ?")
      .bind(c.params.homeId)
      .first<{ id: string; name: string; timezone: string; battery_wh: number | null }>();
    if (!home) throw new HttpError(404, "not_found");
    const serial = await hubOfHome(c.env, home.id);
    let hub = null;
    if (serial) {
      const row = await c.env.DB.prepare("SELECT serial, firmware, last_seen_at FROM hubs WHERE serial = ?").bind(serial).first();
      const st = await callHub<{ online: boolean; latest: unknown; rules_applied: number | null }>(c.env, serial, "/status");
      hub = { ...row, ...st };
    }
    const avg = await c.env.DB.prepare("SELECT AVG(load_w) AS w FROM telemetry WHERE home_id = ? AND ts > ?")
      .bind(home.id, Date.now() - 10 * 60_000)
      .first<{ w: number | null }>();
    return json({ home, role, hub, avg_load_w: avg?.w ?? null });
  });

  r.patch("/api/homes/:homeId", async (c) => {
    const user = await requireUser(c);
    await requireHome(c.env, user.id, c.params.homeId!, "manageMembers");
    const b = await body(c, homeBody.partial());
    await c.env.DB.prepare(
      "UPDATE homes SET name = COALESCE(?, name), timezone = COALESCE(?, timezone), battery_wh = COALESCE(?, battery_wh) WHERE id = ?",
    )
      .bind(b.name ?? null, b.timezone ?? null, b.battery_wh ?? null, c.params.homeId)
      .run();
    await audit(c.env, user.id, c.params.homeId!, "home_updated", b, c.ip);
    return json({ ok: true });
  });

  r.delete("/api/homes/:homeId", async (c) => {
    const user = await requireUser(c);
    await requireHome(c.env, user.id, c.params.homeId!, "deleteHome");
    const serial = await hubOfHome(c.env, c.params.homeId!);
    if (serial) await callHub(c.env, serial, "/disconnect", {});
    await c.env.DB.prepare("DELETE FROM homes WHERE id = ?").bind(c.params.homeId).run();
    await audit(c.env, user.id, c.params.homeId!, "home_deleted", undefined, c.ip);
    return json({ ok: true });
  });

  // --- Membres ---

  r.get("/api/homes/:homeId/members", async (c) => {
    const user = await requireUser(c);
    await requireHome(c.env, user.id, c.params.homeId!, "view");
    const { results } = await c.env.DB.prepare(
      `SELECT u.id, u.email, u.name, m.role, m.expires_at, m.notify FROM home_members m JOIN users u ON u.id = m.user_id
       WHERE m.home_id = ? ORDER BY m.role, u.email`,
    )
      .bind(c.params.homeId)
      .all();
    return json({ members: results });
  });

  r.post("/api/homes/:homeId/members", async (c) => {
    const user = await requireUser(c);
    await requireHome(c.env, user.id, c.params.homeId!, "manageMembers");
    const b = await body(
      c,
      z
        .object({
          email: z.string().trim().max(254).pipe(z.email()),
          role: z.enum(["owner", "member", "installer"]),
          days: z.number().int().min(1).max(MAX_INSTALLER_DAYS).optional(),
        })
        .strict(),
    );
    // L'accès installateur est toujours limité dans le temps.
    const expires = b.role === "installer" ? Date.now() + (b.days ?? 7) * 86_400_000 : null;
    const email = normalizeEmail(b.email);
    let target = await c.env.DB.prepare("SELECT id FROM users WHERE email = ? AND deleted_at IS NULL").bind(email).first<{ id: string }>();
    if (!target) {
      target = { id: newId() };
      await c.env.DB.prepare("INSERT INTO users (id, email, created_at) VALUES (?, ?, ?)").bind(target.id, email, Date.now()).run();
    }
    await c.env.DB.prepare(
      `INSERT INTO home_members (home_id, user_id, role, expires_at, created_at) VALUES (?1, ?2, ?3, ?4, ?5)
       ON CONFLICT(home_id, user_id) DO UPDATE SET role = ?3, expires_at = ?4`,
    )
      .bind(c.params.homeId, target.id, b.role, expires, Date.now())
      .run();
    await audit(c.env, user.id, c.params.homeId!, "member_added", { email, role: b.role, expires }, c.ip);
    return json({ ok: true, user_id: target.id, expires_at: expires }, 201);
  });

  r.delete("/api/homes/:homeId/members/:userId", async (c) => {
    const user = await requireUser(c);
    const self = c.params.userId === user.id;
    // Chacun peut quitter une maison ; seul le propriétaire retire les autres.
    if (!self) await requireHome(c.env, user.id, c.params.homeId!, "manageMembers");
    else if (!(await roleIn(c.env, user.id, c.params.homeId!))) throw new HttpError(404, "not_found");
    const owners = await c.env.DB.prepare(
      "SELECT COUNT(*) AS n FROM home_members WHERE home_id = ? AND role = 'owner' AND user_id != ?",
    )
      .bind(c.params.homeId, c.params.userId)
      .first<{ n: number }>();
    const targetRole = await roleIn(c.env, c.params.userId!, c.params.homeId!);
    if (targetRole === "owner" && (owners?.n ?? 0) === 0) throw new HttpError(409, "last_owner");
    await c.env.DB.prepare("DELETE FROM home_members WHERE home_id = ? AND user_id = ?").bind(c.params.homeId, c.params.userId).run();
    await audit(c.env, user.id, c.params.homeId!, "member_removed", { user: c.params.userId }, c.ip);
    return json({ ok: true });
  });

  /** Chacun choisit s'il reçoit les alertes de cette maison. */
  r.put("/api/homes/:homeId/notify", async (c) => {
    const user = await requireUser(c);
    await requireHome(c.env, user.id, c.params.homeId!, "view");
    const b = await body(c, z.object({ notify: z.boolean() }).strict());
    await c.env.DB.prepare("UPDATE home_members SET notify = ? WHERE home_id = ? AND user_id = ?")
      .bind(b.notify ? 1 : 0, c.params.homeId, user.id)
      .run();
    return json({ ok: true });
  });
}
