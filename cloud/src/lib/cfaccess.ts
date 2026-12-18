/*
 * Vérifie le jeton Cloudflare Access (en-tête Cf-Access-Jwt-Assertion) des requêtes /api/admin.
 * Access protège déjà /api/admin devant le Worker ; on revérifie ici la signature, l'audience,
 * l'émetteur et l'expiration, pour qu'une erreur de configuration d'Access n'ouvre pas l'admin.
 */
import type { Env } from "../env";
import { fromB64 } from "./crypto";
import { HttpError } from "./http";

interface Jwk extends JsonWebKey {
  kid: string;
}

let certCache: { at: number; team: string; keys: Jwk[] } | null = null;

async function certs(team: string): Promise<Jwk[]> {
  if (certCache && certCache.team === team && Date.now() - certCache.at < 3600_000) return certCache.keys;
  const res = await fetch(`https://${team}/cdn-cgi/access/certs`);
  if (!res.ok) throw new HttpError(503, "access_certs_unavailable");
  const keys = ((await res.json()) as { keys: Jwk[] }).keys;
  certCache = { at: Date.now(), team, keys };
  return keys;
}

const dec = new TextDecoder();

export async function requireAdmin(req: Request, env: Env): Promise<string> {
  // Liste des e-mails de l'équipe SMART (secret ADMIN_EMAILS, séparés par des virgules). Vide : admin fermé.
  const allowed = (env.ADMIN_EMAILS ?? "").split(",").map((e) => e.trim().toLowerCase()).filter(Boolean);
  if (!env.ACCESS_TEAM_DOMAIN || !env.ACCESS_AUD || allowed.length === 0) throw new HttpError(403, "admin_disabled");
  const jwt = req.headers.get("cf-access-jwt-assertion");
  if (!jwt) throw new HttpError(403, "forbidden");
  const [h, p, s] = jwt.split(".");
  if (!h || !p || !s) throw new HttpError(403, "forbidden");
  let header: { alg: string; kid: string };
  let payload: { aud: string | string[]; exp: number; nbf?: number; iss: string; email?: string; sub?: string };
  try {
    header = JSON.parse(dec.decode(fromB64(h)));
    payload = JSON.parse(dec.decode(fromB64(p)));
  } catch {
    throw new HttpError(403, "forbidden");
  }
  if (header.alg !== "RS256") throw new HttpError(403, "forbidden");
  const jwk = (await certs(env.ACCESS_TEAM_DOMAIN)).find((k) => k.kid === header.kid);
  if (!jwk) throw new HttpError(403, "forbidden");
  const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  const ok = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, fromB64(s), new TextEncoder().encode(`${h}.${p}`));
  const now = Date.now() / 1000;
  const aud = Array.isArray(payload.aud) ? payload.aud : [payload.aud];
  if (
    !ok ||
    !aud.includes(env.ACCESS_AUD) ||
    payload.iss !== `https://${env.ACCESS_TEAM_DOMAIN}` ||
    payload.exp < now ||
    (payload.nbf !== undefined && payload.nbf > now + 60)
  ) {
    throw new HttpError(403, "forbidden");
  }
  // Deuxième barrière : même si la règle Access était trop large, seule l'équipe SMART entre.
  const email = (payload.email ?? "").toLowerCase();
  if (!email || !allowed.includes(email)) throw new HttpError(403, "forbidden");
  return `admin:${email}`;
}
