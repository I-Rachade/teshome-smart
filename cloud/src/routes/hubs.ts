import { z } from "zod";
import { requireHome } from "../lib/access";
import { audit } from "../lib/audit";
import { requireUser } from "../lib/auth";
import { newId, safeEqual, sha256 } from "../lib/crypto";
import { body, HttpError, json, type Router } from "../lib/http";
import { callHub, hubOfHome, hubStub, SERIAL_RE } from "../lib/hubs";
import { rateLimit } from "../lib/ratelimit";

export function hubRoutes(r: Router) {
  /**
   * Liaison du boîtier : WebSocket TLS ouverte par le boîtier lui-même.
   * On vérifie ici que le numéro de série existe et n'est pas révoqué, pour ne pas créer de Durable Object
   * pour n'importe quel nom ; l'authentification forte (signature) se fait ensuite dans le Durable Object.
   */
  r.get("/hub/connect", async (c) => {
    if (c.req.headers.get("upgrade")?.toLowerCase() !== "websocket") throw new HttpError(426, "websocket_required");
    const serial = c.url.searchParams.get("serial") ?? "";
    if (!SERIAL_RE.test(serial)) throw new HttpError(400, "bad_serial");
    await rateLimit(c.env, `hubconn:ip:${c.ip}`, 30, 300);
    const hub = await c.env.DB.prepare("SELECT 1 FROM hubs WHERE serial = ? AND revoked_at IS NULL").bind(serial).first();
    if (!hub) throw new HttpError(404, "not_found");
    const headers = new Headers(c.req.headers);
    headers.set("x-hub-serial", serial);
    return hubStub(c.env, serial).fetch("https://hub/connect", { headers });
  });

  /** Le client relie un boîtier à sa maison avec le numéro de série et le code du QR code collé dessus. */
  r.post("/api/homes/:homeId/hub", async (c) => {
    const user = await requireUser(c);
    const homeId = c.params.homeId!;
    await requireHome(c.env, user.id, homeId, "manageHub");
    await rateLimit(c.env, `claim:user:${user.id}`, 10, 3600);
    const b = await body(
      c,
      z.object({ serial: z.string().trim().toUpperCase().regex(SERIAL_RE), claim_code: z.string().trim().min(8).max(64) }).strict(),
    );
    if (await hubOfHome(c.env, homeId)) throw new HttpError(409, "home_has_hub");
    const hub = await c.env.DB.prepare("SELECT claim_code_hash, home_id, revoked_at FROM hubs WHERE serial = ?")
      .bind(b.serial)
      .first<{ claim_code_hash: string; home_id: string | null; revoked_at: number | null }>();
    // Même réponse si le boîtier n'existe pas ou si le code est faux.
    const codeOk = hub !== null && safeEqual(hub.claim_code_hash, await sha256(b.claim_code.toUpperCase()));
    if (!hub || !codeOk || hub.revoked_at !== null) {
      await audit(c.env, user.id, homeId, "hub_claim_failed", { serial: b.serial }, c.ip);
      throw new HttpError(400, "invalid_serial_or_code");
    }
    if (hub.home_id) throw new HttpError(409, "hub_already_claimed");
    const res = await c.env.DB.prepare("UPDATE hubs SET home_id = ? WHERE serial = ? AND home_id IS NULL").bind(homeId, b.serial).run();
    if (res.meta.changes !== 1) throw new HttpError(409, "hub_already_claimed");
    await audit(c.env, user.id, homeId, "hub_claimed", { serial: b.serial }, c.ip);
    await callHub(c.env, b.serial, "/rules", {});
    return json({ ok: true, serial: b.serial }, 201);
  });

  /** Détacher le boîtier (déménagement, revente). Le QR code permet ensuite de le relier ailleurs. */
  r.delete("/api/homes/:homeId/hub", async (c) => {
    const user = await requireUser(c);
    const homeId = c.params.homeId!;
    await requireHome(c.env, user.id, homeId, "deleteHome");
    const serial = await hubOfHome(c.env, homeId);
    if (!serial) throw new HttpError(404, "not_found");
    await c.env.DB.batch([
      c.env.DB.prepare("UPDATE hubs SET home_id = NULL WHERE serial = ?").bind(serial),
      c.env.DB.prepare("DELETE FROM devices WHERE home_id = ?").bind(homeId),
    ]);
    await callHub(c.env, serial, "/disconnect", {});
    await audit(c.env, user.id, homeId, "hub_released", { serial }, c.ip);
    return json({ ok: true });
  });

  /** Ouvre l'appairage Zigbee du boîtier pour ajouter un appareil. */
  /**
   * Étalonnage de la mesure de tension : le technicien ou le client lit la tension de la batterie au
   * multimètre et la saisit ; le boîtier corrige sa mesure (vbat_calibrate) et la garde.
   */
  r.post("/api/homes/:homeId/hub/vbat-calibration", async (c) => {
    const user = await requireUser(c);
    const homeId = c.params.homeId!;
    await requireHome(c.env, user.id, homeId, "editRules");
    const b = await body(c, z.object({ volts: z.number().min(10).max(60) }).strict());
    const serial = await hubOfHome(c.env, homeId);
    if (!serial) throw new HttpError(404, "no_hub");
    const mv = Math.round(b.volts * 1000);
    const res = await callHub<{ ok: boolean; err?: string }>(c.env, serial, "/vbat_cal", { id: newId(), mv });
    await audit(c.env, user.id, homeId, "vbat_calibrated", { mv, ok: res.ok }, c.ip);
    if (!res.ok) throw new HttpError(503, res.err ?? "hub_error");
    return json({ ok: true });
  });

  r.post("/api/homes/:homeId/hub/pairing", async (c) => {
    const user = await requireUser(c);
    const homeId = c.params.homeId!;
    await requireHome(c.env, user.id, homeId, "editDevices");
    const b = await body(c, z.object({ seconds: z.number().int().min(10).max(254).default(120) }).strict());
    const serial = await hubOfHome(c.env, homeId);
    if (!serial) throw new HttpError(404, "no_hub");
    const res = await callHub<{ ok: boolean; err?: string }>(c.env, serial, "/permit_join", { id: newId(), seconds: b.seconds });
    await audit(c.env, user.id, homeId, "pairing_opened", { seconds: b.seconds, ok: res.ok }, c.ip);
    if (!res.ok) throw new HttpError(503, res.err ?? "hub_error");
    return json({ ok: true });
  });
}
