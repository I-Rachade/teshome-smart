import { z } from "zod";
import { clearSessionCookie, logout, requestCode, requireUser, sessionCookie, verifyCode } from "../lib/auth";
import { audit } from "../lib/audit";
import { body, json, type Router } from "../lib/http";

const email = z.string().trim().max(254).pipe(z.email());

export function authRoutes(r: Router) {
  r.post("/api/auth/code", async (c) => {
    const b = await body(c, z.object({ email }).strict());
    await requestCode(c, b.email);
    return json({ ok: true });
  });

  r.post("/api/auth/verify", async (c) => {
    const b = await body(c, z.object({ email, code: z.string().regex(/^\d{6}$/) }).strict());
    const { token, user } = await verifyCode(c, b.email, b.code);
    await audit(c.env, user.id, null, "login", undefined, c.ip);
    // Le jeton est aussi renvoyé dans le corps pour les apps Android / iPhone (Authorization: Bearer).
    return json({ user, token }, 200, { "set-cookie": sessionCookie(token) });
  });

  r.post("/api/auth/logout", async (c) => {
    await logout(c);
    return json({ ok: true }, 200, { "set-cookie": clearSessionCookie() });
  });

  r.get("/api/me", async (c) => json({ user: await requireUser(c) }));

  r.patch("/api/me", async (c) => {
    const user = await requireUser(c);
    const b = await body(c, z.object({ name: z.string().trim().min(1).max(80) }).strict());
    await c.env.DB.prepare("UPDATE users SET name = ? WHERE id = ?").bind(b.name, user.id).run();
    return json({ ok: true });
  });

  /**
   * Suppression du compte (données personnelles) : sessions supprimées, accès retirés,
   * maisons dont l'utilisateur est le seul propriétaire supprimées avec leur historique.
   */
  r.delete("/api/me", async (c) => {
    const user = await requireUser(c);
    const { results } = await c.env.DB.prepare(
      `SELECT home_id FROM home_members m WHERE user_id = ?1 AND role = 'owner'
       AND NOT EXISTS (SELECT 1 FROM home_members o WHERE o.home_id = m.home_id AND o.role = 'owner' AND o.user_id != ?1)`,
    )
      .bind(user.id)
      .all<{ home_id: string }>();
    const stmts = [
      ...results.map((h) => c.env.DB.prepare("DELETE FROM homes WHERE id = ?").bind(h.home_id)),
      c.env.DB.prepare("DELETE FROM sessions WHERE user_id = ?").bind(user.id),
      c.env.DB.prepare("DELETE FROM home_members WHERE user_id = ?").bind(user.id),
      c.env.DB.prepare("UPDATE users SET deleted_at = ?, email = ?, name = NULL WHERE id = ?").bind(Date.now(), `deleted-${user.id}`, user.id),
    ];
    await c.env.DB.batch(stmts);
    await audit(c.env, user.id, null, "account_deleted", { homes: results.length }, c.ip);
    return json({ ok: true }, 200, { "set-cookie": clearSessionCookie() });
  });
}
