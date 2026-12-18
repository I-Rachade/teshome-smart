/*
 * Worker teshome-smart-api : API REST (/api), liaison des boîtiers (/hub/connect) et site web statique.
 */
import type { Env } from "./env";
import { HttpError, json, Router, withSecurityHeaders, type Ctx } from "./lib/http";
import { requireAdmin } from "./lib/cfaccess";
import { adminRoutes } from "./routes/admin";
import { authRoutes } from "./routes/auth";
import { deviceRoutes } from "./routes/devices";
import { historyRoutes } from "./routes/history";
import { homeRoutes } from "./routes/homes";
import { hubRoutes } from "./routes/hubs";
import { ruleRoutes } from "./routes/rules";

export { HubConnection } from "./hub/connection";

const router = new Router();
authRoutes(router);
homeRoutes(router);
hubRoutes(router);
deviceRoutes(router);
ruleRoutes(router);
historyRoutes(router);
adminRoutes(router);

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

/**
 * Protection CSRF : une requête qui modifie quelque chose doit venir du site TES-HOME lui-même
 * (en plus du cookie SameSite=Strict et du Content-Type JSON obligatoire).
 * Les apps Android / iPhone envoient un jeton Bearer, que le navigateur n'ajoute jamais tout seul.
 */
function checkOrigin(req: Request, env: Env, url: URL): void {
  if (SAFE_METHODS.has(req.method)) return;
  if (req.headers.get("authorization")?.startsWith("Bearer ")) return;
  const origin = req.headers.get("origin");
  // Admin : protégé par Cloudflare Access. Les scripts (jeton de service Access) n'envoient pas d'Origin ;
  // un navigateur en envoie toujours un, qui doit alors être celui du site.
  if (url.pathname.startsWith("/api/admin/") && origin === null) return;
  if (origin !== env.APP_ORIGIN && origin !== url.origin) throw new HttpError(403, "bad_origin");
}

async function handle(req: Request, env: Env, exec: ExecutionContext): Promise<Response> {
  const url = new URL(req.url);
  if (url.pathname === "/admin" || url.pathname.startsWith("/admin/")) {
    // Pages du back-office : Cloudflare Access les protège déjà ; on revérifie le jeton ici.
    try {
      await requireAdmin(req, env);
    } catch {
      return withSecurityHeaders(new Response("Accès réservé à l'équipe TES-HOME.", { status: 403, headers: { "content-type": "text/plain; charset=utf-8" } }));
    }
    return env.ASSETS.fetch(req);
  }
  if (!url.pathname.startsWith("/api/") && !url.pathname.startsWith("/hub/")) return env.ASSETS.fetch(req);
  try {
    checkOrigin(req, env, url);
    const m = router.match(req.method, url.pathname);
    if (!m) throw new HttpError(404, "not_found");
    const c: Ctx = { req, env, exec, url, params: m.params, ip: req.headers.get("cf-connecting-ip") ?? "unknown" };
    return await m.handler(c);
  } catch (e) {
    if (e instanceof HttpError) return json({ error: e.code, detail: e.message !== e.code ? e.message : undefined }, e.status);
    console.error("erreur interne", e);
    return json({ error: "internal" }, 500);
  }
}

export default {
  async fetch(req, env, exec) {
    const res = await handle(req, env, exec);
    return res.status === 101 ? res : withSecurityHeaders(res);
  },

  /** Nettoyage quotidien. */
  async scheduled(_event, env) {
    const now = Date.now();
    const days = Number(env.TELEMETRY_RETENTION_DAYS) || 90;
    await env.DB.batch([
      env.DB.prepare("DELETE FROM sessions WHERE expires_at < ?").bind(now),
      env.DB.prepare("DELETE FROM login_codes WHERE expires_at < ?").bind(now),
      env.DB.prepare("DELETE FROM rate_limits WHERE window_end < ?").bind(Math.floor(now / 1000)),
      env.DB.prepare("DELETE FROM telemetry WHERE ts < ?").bind(now - days * 86_400_000),
      env.DB.prepare("DELETE FROM alerts WHERE created_at < ?").bind(now - 365 * 86_400_000),
      env.DB.prepare("DELETE FROM home_members WHERE expires_at IS NOT NULL AND expires_at < ?").bind(now),
    ]);
  },
} satisfies ExportedHandler<Env>;
