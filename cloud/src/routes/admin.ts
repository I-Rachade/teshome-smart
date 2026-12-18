/*
 * Back-office TES-HOME (derrière Cloudflare Access) : tableau de bord, clients et maisons pour le support,
 * enregistrement des boîtiers en atelier, révocation, accès installateurs, profils Felicity.
 * Toutes les lectures sont limitées en nombre ; toutes les modifications vont dans le journal.
 */
import { z } from "zod";
import { audit } from "../lib/audit";
import { requireAdmin } from "../lib/cfaccess";
import { importHubKey, newId, sha256 } from "../lib/crypto";
import { normalizeEmail } from "../lib/auth";
import { body, HttpError, json, type Router } from "../lib/http";
import { callHub, SERIAL_RE } from "../lib/hubs";

const DAY = 86_400_000;
const MAX_INSTALLER_DAYS = 30;
/** Une coupure est « en cours » si la dernière mesure, récente, dit que le réseau est absent. */
const LIVE_MS = 15 * 60_000;

/** Échappe % et _ pour une recherche LIKE. */
function like(q: string): string {
  return `%${q.replace(/[\\%_]/g, (m) => `\\${m}`)}%`;
}

export function adminRoutes(r: Router) {
  r.get("/api/admin/me", async (c) => {
    const admin = await requireAdmin(c.req, c.env);
    return json({ email: admin.replace(/^admin:/, "") });
  });

  /** Tableau de bord : chiffres du parc, coupures en cours, boîtiers muets, dernières alertes. */
  r.get("/api/admin/stats", async (c) => {
    await requireAdmin(c.req, c.env);
    const now = Date.now();
    const db = c.env.DB;
    const [users, homes, hubs, outages, silent, alerts] = await db.batch([
      db.prepare("SELECT COUNT(*) AS total, SUM(created_at > ?) AS week FROM users WHERE deleted_at IS NULL").bind(now - 7 * DAY),
      db.prepare("SELECT COUNT(*) AS total FROM homes"),
      db.prepare(
        `SELECT COUNT(*) AS total, SUM(home_id IS NOT NULL AND revoked_at IS NULL) AS claimed,
                SUM(online = 1) AS online, SUM(revoked_at IS NOT NULL) AS revoked FROM hubs`,
      ),
      db.prepare(
        `SELECT h.id, h.name, t.soc, t.ts FROM homes h
         JOIN telemetry t ON t.home_id = h.id AND t.ts = (SELECT MAX(ts) FROM telemetry WHERE home_id = h.id)
         WHERE t.grid = 0 AND t.ts > ? ORDER BY t.soc ASC LIMIT 50`,
      ).bind(now - LIVE_MS),
      db.prepare(
        `SELECT b.serial, b.last_seen_at, h.id AS home_id, h.name FROM hubs b JOIN homes h ON h.id = b.home_id
         WHERE b.online = 0 AND b.revoked_at IS NULL ORDER BY b.last_seen_at DESC LIMIT 50`,
      ),
      db.prepare(
        `SELECT a.id, a.kind, a.message, a.created_at, h.id AS home_id, h.name FROM alerts a JOIN homes h ON h.id = a.home_id
         ORDER BY a.created_at DESC LIMIT 20`,
      ),
    ]);
    return json({
      users: users!.results[0],
      homes: homes!.results[0],
      hubs: hubs!.results[0],
      outages: outages!.results,
      silent_hubs: silent!.results,
      alerts: alerts!.results,
    });
  });

  /** Recherche de clients par e-mail ou nom. */
  r.get("/api/admin/users", async (c) => {
    await requireAdmin(c.req, c.env);
    const q = (new URL(c.req.url).searchParams.get("q") ?? "").trim().slice(0, 100);
    const { results } = await c.env.DB.prepare(
      `SELECT u.id, u.email, u.name, u.created_at, COUNT(m.home_id) AS homes FROM users u
       LEFT JOIN home_members m ON m.user_id = u.id
       WHERE u.deleted_at IS NULL AND (?1 = '' OR u.email LIKE ?2 ESCAPE '\\' OR u.name LIKE ?2 ESCAPE '\\')
       GROUP BY u.id ORDER BY u.created_at DESC LIMIT 50`,
    )
      .bind(q, like(q))
      .all();
    return json({ users: results });
  });

  r.get("/api/admin/users/:userId", async (c) => {
    await requireAdmin(c.req, c.env);
    const user = await c.env.DB.prepare("SELECT id, email, name, created_at FROM users WHERE id = ? AND deleted_at IS NULL")
      .bind(c.params.userId)
      .first();
    if (!user) throw new HttpError(404, "not_found");
    const { results } = await c.env.DB.prepare(
      `SELECT h.id, h.name, m.role, m.expires_at, b.serial, b.online FROM home_members m JOIN homes h ON h.id = m.home_id
       LEFT JOIN hubs b ON b.home_id = h.id WHERE m.user_id = ? ORDER BY h.name`,
    )
      .bind(c.params.userId)
      .all();
    return json({ user, homes: results });
  });

  /** Recherche de maisons par nom, numéro de boîtier ou e-mail d'un membre. */
  r.get("/api/admin/homes", async (c) => {
    await requireAdmin(c.req, c.env);
    const q = (new URL(c.req.url).searchParams.get("q") ?? "").trim().slice(0, 100);
    const { results } = await c.env.DB.prepare(
      `SELECT h.id, h.name, h.created_at, b.serial, b.online,
              (SELECT u.email FROM home_members m JOIN users u ON u.id = m.user_id
               WHERE m.home_id = h.id AND m.role = 'owner' ORDER BY m.created_at LIMIT 1) AS owner
       FROM homes h LEFT JOIN hubs b ON b.home_id = h.id
       WHERE ?1 = '' OR h.name LIKE ?2 ESCAPE '\\' OR b.serial LIKE ?2 ESCAPE '\\'
          OR h.id IN (SELECT m.home_id FROM home_members m JOIN users u ON u.id = m.user_id WHERE u.email LIKE ?2 ESCAPE '\\')
       ORDER BY h.created_at DESC LIMIT 50`,
    )
      .bind(q, like(q))
      .all();
    return json({ homes: results });
  });

  /** Fiche d'une maison pour le support : membres, boîtier, appareils, dernières mesures, alertes et journal. */
  r.get("/api/admin/homes/:homeId", async (c) => {
    await requireAdmin(c.req, c.env);
    const id = c.params.homeId!;
    const db = c.env.DB;
    const home = await db.prepare("SELECT id, name, timezone, battery_wh, created_at FROM homes WHERE id = ?").bind(id).first();
    if (!home) throw new HttpError(404, "not_found");
    const [members, hub, devices, latest, alerts, log, rules] = await db.batch([
      db.prepare(
        `SELECT u.id, u.email, u.name, m.role, m.expires_at FROM home_members m JOIN users u ON u.id = m.user_id
         WHERE m.home_id = ? ORDER BY m.role, u.email`,
      ).bind(id),
      db.prepare("SELECT serial, firmware, online, last_seen_at, revoked_at FROM hubs WHERE home_id = ?").bind(id),
      db.prepare("SELECT id, name, kind, model, priority, surplus_load, is_on, reachable FROM devices WHERE home_id = ? ORDER BY priority, name").bind(id),
      db.prepare("SELECT ts, soc, grid, pv_w, load_w, battery_w, battery_v FROM telemetry WHERE home_id = ? ORDER BY ts DESC LIMIT 1").bind(id),
      db.prepare("SELECT id, kind, message, created_at, read_at FROM alerts WHERE home_id = ? ORDER BY created_at DESC LIMIT 30").bind(id),
      db.prepare(
        `SELECT a.ts, a.action, a.detail, COALESCE(u.email, a.actor) AS actor FROM audit_log a LEFT JOIN users u ON u.id = a.actor
         WHERE a.home_id = ? ORDER BY a.ts DESC LIMIT 50`,
      ).bind(id),
      db.prepare("SELECT version, updated_at FROM rule_sets WHERE home_id = ?").bind(id),
    ]);
    return json({
      home,
      members: members!.results,
      hub: hub!.results[0] ?? null,
      devices: devices!.results,
      latest: latest!.results[0] ?? null,
      alerts: alerts!.results,
      audit: log!.results,
      rules: rules!.results[0] ?? null,
    });
  });

  /** Donne à un technicien un accès installateur, toujours limité dans le temps. */
  r.post("/api/admin/homes/:homeId/installers", async (c) => {
    const admin = await requireAdmin(c.req, c.env);
    const id = c.params.homeId!;
    const b = await body(
      c,
      z.object({ email: z.string().trim().max(254).pipe(z.email()), days: z.number().int().min(1).max(MAX_INSTALLER_DAYS) }).strict(),
    );
    const home = await c.env.DB.prepare("SELECT id FROM homes WHERE id = ?").bind(id).first();
    if (!home) throw new HttpError(404, "not_found");
    const email = normalizeEmail(b.email);
    let target = await c.env.DB.prepare("SELECT id FROM users WHERE email = ? AND deleted_at IS NULL").bind(email).first<{ id: string }>();
    if (!target) {
      target = { id: newId() };
      await c.env.DB.prepare("INSERT INTO users (id, email, created_at) VALUES (?, ?, ?)").bind(target.id, email, Date.now()).run();
    }
    const role = await c.env.DB.prepare("SELECT role FROM home_members WHERE home_id = ? AND user_id = ?")
      .bind(id, target.id)
      .first<{ role: string }>();
    // On ne transforme jamais le propriétaire ou un membre de la famille en installateur.
    if (role && role.role !== "installer") throw new HttpError(409, "already_member");
    const expires = Date.now() + b.days * DAY;
    await c.env.DB.prepare(
      `INSERT INTO home_members (home_id, user_id, role, expires_at, created_at) VALUES (?1, ?2, 'installer', ?3, ?4)
       ON CONFLICT(home_id, user_id) DO UPDATE SET expires_at = ?3`,
    )
      .bind(id, target.id, expires, Date.now())
      .run();
    await audit(c.env, admin, id, "installer_added", { email, expires }, c.ip);
    return json({ ok: true, user_id: target.id, expires_at: expires }, 201);
  });

  r.delete("/api/admin/homes/:homeId/installers/:userId", async (c) => {
    const admin = await requireAdmin(c.req, c.env);
    const res = await c.env.DB.prepare("DELETE FROM home_members WHERE home_id = ? AND user_id = ? AND role = 'installer'")
      .bind(c.params.homeId, c.params.userId)
      .run();
    if (res.meta.changes !== 1) throw new HttpError(404, "not_found");
    await audit(c.env, admin, c.params.homeId!, "installer_removed", { user: c.params.userId }, c.ip);
    return json({ ok: true });
  });

  /** Journal global : qui a fait quoi, y compris l'équipe TES-HOME. */
  r.get("/api/admin/audit", async (c) => {
    await requireAdmin(c.req, c.env);
    const { results } = await c.env.DB.prepare(
      `SELECT a.ts, a.action, a.detail, a.home_id, h.name AS home, COALESCE(u.email, a.actor) AS actor FROM audit_log a
       LEFT JOIN users u ON u.id = a.actor LEFT JOIN homes h ON h.id = a.home_id ORDER BY a.ts DESC LIMIT 200`,
    ).all();
    return json({ audit: results });
  });
  /**
   * Enregistre un boîtier fabriqué : sa clé publique (créée dans le boîtier, la clé privée n'en sort jamais)
   * et l'empreinte du code de réclamation imprimé dans son QR code.
   */
  r.post("/api/admin/hubs", async (c) => {
    const admin = await requireAdmin(c.req, c.env);
    const b = await body(
      c,
      z
        .object({
          serial: z.string().trim().toUpperCase().regex(SERIAL_RE),
          public_key: z.string().trim().min(80).max(400),
          claim_code: z.string().trim().toUpperCase().regex(/^[A-Z2-7]{16,64}$/, "base32, 16 caractères au moins"),
        })
        .strict(),
    );
    try {
      await importHubKey(b.public_key);
    } catch {
      throw new HttpError(400, "invalid_public_key");
    }
    const res = await c.env.DB.prepare(
      "INSERT OR IGNORE INTO hubs (serial, public_key, claim_code_hash, created_at) VALUES (?, ?, ?, ?)",
    )
      .bind(b.serial, b.public_key, await sha256(b.claim_code), Date.now())
      .run();
    if (res.meta.changes !== 1) throw new HttpError(409, "serial_exists");
    await audit(c.env, admin, null, "hub_registered", { serial: b.serial }, c.ip);
    return json({ ok: true }, 201);
  });

  r.get("/api/admin/hubs", async (c) => {
    await requireAdmin(c.req, c.env);
    const { results } = await c.env.DB.prepare(
      `SELECT b.serial, b.home_id, h.name AS home, b.firmware, b.online, b.last_seen_at, b.revoked_at, b.created_at
       FROM hubs b LEFT JOIN homes h ON h.id = b.home_id ORDER BY b.created_at DESC LIMIT 500`,
    ).all();
    return json({ hubs: results });
  });

  /** Boîtier volé ou compromis : il ne peut plus se connecter. */
  r.post("/api/admin/hubs/:serial/revoke", async (c) => {
    const admin = await requireAdmin(c.req, c.env);
    const serial = c.params.serial!;
    await c.env.DB.prepare("UPDATE hubs SET revoked_at = ?, online = 0 WHERE serial = ?").bind(Date.now(), serial).run();
    await callHub(c.env, serial, "/disconnect", {});
    await audit(c.env, admin, null, "hub_revoked", { serial }, c.ip);
    return json({ ok: true });
  });

  r.get("/api/admin/profiles", async (c) => {
    await requireAdmin(c.req, c.env);
    const { results } = await c.env.DB.prepare("SELECT name, body, updated_at FROM felicity_profiles ORDER BY name").all();
    return json({ profiles: results });
  });

  r.put("/api/admin/profiles/:name", async (c) => {
    const admin = await requireAdmin(c.req, c.env);
    const reg = z
      .object({
        field: z.enum(["soc", "grid_v", "grid_flag", "pv_w", "load_w", "battery_w"]),
        function: z.union([z.literal(3), z.literal(4)]),
        address: z.number().int().min(0).max(65535),
        type: z.enum(["u16", "s16", "u32", "s32"]),
        scale: z.number(),
        grid_mask: z.number().int().min(0).max(65535).optional(),
      })
      .strict();
    const b = await body(
      c,
      z
        .object({
          baud: z.union([z.literal(2400), z.literal(9600), z.literal(19200)]),
          slave: z.number().int().min(1).max(247),
          grid_min_v: z.number().min(0).max(300),
          regs: z.array(reg).max(16),
        })
        .strict(),
    );
    await c.env.DB.prepare(
      "INSERT INTO felicity_profiles (name, body, updated_at) VALUES (?1, ?2, ?3) ON CONFLICT(name) DO UPDATE SET body = ?2, updated_at = ?3",
    )
      .bind(c.params.name, JSON.stringify(b), Date.now())
      .run();
    await audit(c.env, admin, null, "profile_saved", { name: c.params.name }, c.ip);
    return json({ ok: true });
  });
}
