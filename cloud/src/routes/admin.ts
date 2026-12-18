/*
 * Admin TES-HOME (derrière Cloudflare Access) : enregistrement des boîtiers en usine, révocation,
 * profils Felicity.
 */
import { z } from "zod";
import { audit } from "../lib/audit";
import { requireAdmin } from "../lib/cfaccess";
import { importHubKey, sha256 } from "../lib/crypto";
import { body, HttpError, json, type Router } from "../lib/http";
import { callHub, SERIAL_RE } from "../lib/hubs";

export function adminRoutes(r: Router) {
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
      "SELECT serial, home_id, firmware, online, last_seen_at, revoked_at, created_at FROM hubs ORDER BY created_at DESC LIMIT 500",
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
