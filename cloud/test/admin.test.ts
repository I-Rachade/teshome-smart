/*
 * Back-office : le Worker vérifie lui-même le jeton Cloudflare Access (clé RSA servie par un faux « team domain »).
 */
import { createHmac, generateKeyPairSync, createSign, createHash } from "node:crypto";
import { readFileSync, readdirSync } from "node:fs";
import { Miniflare, convertV4MiniflareOptions } from "miniflare";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

const ORIGIN = "https://smart.test";
const TEAM = "tes-home.cloudflareaccess.com";
const AUD = "aud-test-123";
const PEPPER = "p".repeat(40);
const { publicKey, privateKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });
const jwk = { ...publicKey.export({ format: "jwk" }), kid: "k1", alg: "RS256", use: "sig" };
let mf: Miniflare;

const b64u = (b: Buffer | string) => Buffer.from(b).toString("base64url");
function jwt(claims: Record<string, unknown>, key = privateKey, kid = "k1") {
  const h = b64u(JSON.stringify({ alg: "RS256", kid, typ: "JWT" }));
  const now = Math.floor(Date.now() / 1000);
  const p = b64u(JSON.stringify({ aud: [AUD], iss: `https://${TEAM}`, exp: now + 600, iat: now, email: "equipe@tes-home.tg", ...claims }));
  const s = createSign("RSA-SHA256").update(`${h}.${p}`).sign(key);
  return `${h}.${p}.${b64u(s)}`;
}
const GOOD = () => jwt({});

async function admin(path: string, opts: { method?: string; body?: unknown; token?: string | null; origin?: string } = {}) {
  const headers: Record<string, string> = {};
  const t = opts.token === undefined ? GOOD() : opts.token;
  if (t) headers["cf-access-jwt-assertion"] = t;
  if (opts.body !== undefined) headers["content-type"] = "application/json";
  if (opts.origin) headers["origin"] = opts.origin;
  const res = await mf.dispatchFetch(`${ORIGIN}${path}`, {
    method: opts.method ?? (opts.body === undefined ? "GET" : "POST"),
    headers,
    body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
  });
  const text = await res.text();
  return { status: res.status, body: text ? JSON.parse(text) : null };
}

async function sql(q: string, ...args: unknown[]) {
  return (await mf.getD1Database("DB")).prepare(q).bind(...args).run();
}

async function login(email: string): Promise<string> {
  const hash = createHmac("sha256", PEPPER).update(`${email}|123456`).digest("hex");
  await sql("INSERT OR REPLACE INTO login_codes (email, code_hash, expires_at, attempts) VALUES (?, ?, ?, 0)", email, hash, Date.now() + 60_000);
  const res = await mf.dispatchFetch(`${ORIGIN}/api/auth/verify`, {
    method: "POST",
    headers: { origin: ORIGIN, "content-type": "application/json" },
    body: JSON.stringify({ email, code: "123456" }),
  });
  return ((await res.json()) as { token: string }).token;
}

beforeAll(async () => {
  mf = new Miniflare(
    convertV4MiniflareOptions({
      workers: [
        {
          modules: true,
          scriptPath: "dist/index.js",
          compatibilityDate: "2026-12-01",
          compatibilityFlags: ["nodejs_compat"],
          d1Databases: ["DB"],
          durableObjects: { HUBS: "HubConnection" },
          bindings: { APP_ORIGIN: ORIGIN, MAIL_FROM: "t@t", ACCESS_TEAM_DOMAIN: TEAM, ACCESS_AUD: AUD, TELEMETRY_RETENTION_DAYS: "90", OTP_PEPPER: PEPPER, DEV_LOG_CODES: "1", ADMIN_EMAILS: "Equipe@tes-home.tg, tech@tes-home.tg" },
          serviceBindings: { ASSETS: () => new Response("site") },
          outboundService: (req: Request) =>
            new URL(req.url).href === `https://${TEAM}/cdn-cgi/access/certs` ? Response.json({ keys: [jwk] }) : new Response("non", { status: 404 }),
        },
      ],
    }),
  );
  const db = await mf.getD1Database("DB");
  for (const f of readdirSync("migrations").sort()) {
    const statements = readFileSync(`migrations/${f}`, "utf8").split("\n").filter((l) => !l.trim().startsWith("--")).join("\n").split(";").map((s) => s.trim()).filter(Boolean);
    for (const s of statements) await db.prepare(s).run();
  }
});

afterAll(async () => {
  await mf?.dispose();
});

describe("Cloudflare Access revérifié par le Worker", () => {
  it("refuse sans jeton, jeton d'une autre clé, autre audience, expiré, autre émetteur", async () => {
    const other = generateKeyPairSync("rsa", { modulusLength: 2048 }).privateKey;
    expect((await admin("/api/admin/stats", { token: null })).status).toBe(403);
    expect((await admin("/api/admin/stats", { token: jwt({}, other) })).status).toBe(403);
    expect((await admin("/api/admin/stats", { token: jwt({}, privateKey, "inconnu") })).status).toBe(403);
    expect((await admin("/api/admin/stats", { token: jwt({ aud: ["autre"] }) })).status).toBe(403);
    expect((await admin("/api/admin/stats", { token: jwt({ exp: Math.floor(Date.now() / 1000) - 10 }) })).status).toBe(403);
    expect((await admin("/api/admin/stats", { token: jwt({ iss: "https://pirate.cloudflareaccess.com" }) })).status).toBe(403);
    expect((await admin("/api/admin/stats", { token: "abc.def.ghi" })).status).toBe(403);
    // Jeton Access valide, mais personne hors de l'équipe SMART (ex. back-office principal de TES-HOME).
    expect((await admin("/api/admin/stats", { token: jwt({ email: "compta@tes-home.tg" }) })).status).toBe(403);
    expect((await admin("/api/admin/stats", { token: jwt({ email: undefined }) })).status).toBe(403);
  });

  it("les pages /admin ne sont servies qu'avec un jeton valide", async () => {
    expect((await mf.dispatchFetch(`${ORIGIN}/admin/`)).status).toBe(403);
    expect((await mf.dispatchFetch(`${ORIGIN}/admin`)).status).toBe(403);
    expect((await mf.dispatchFetch(`${ORIGIN}/admin/boitiers/`, { headers: { "cf-access-jwt-assertion": jwt({ aud: ["autre"] }) } })).status).toBe(403);
    const ok = await mf.dispatchFetch(`${ORIGIN}/admin/`, { headers: { "cf-access-jwt-assertion": GOOD() } });
    expect(await ok.text()).toBe("site");
    expect(await (await mf.dispatchFetch(`${ORIGIN}/`)).text()).toBe("site");
  });

  it("accepte un jeton valide", async () => {
    const r = await admin("/api/admin/me");
    expect(r.status).toBe(200);
    expect(r.body.email).toBe("equipe@tes-home.tg");
  });

  it("un navigateur d'un autre site ne peut rien modifier", async () => {
    const r = await admin("/api/admin/hubs/TH-X/revoke", { body: {}, origin: "https://pirate.example" });
    expect(r.status).toBe(403);
  });

  it("une session client ne donne aucun accès admin", async () => {
    const token = await login("client@test.tg");
    const res = await mf.dispatchFetch(`${ORIGIN}/api/admin/stats`, { headers: { cookie: `__Host-session=${token}` } });
    expect(res.status).toBe(403);
  });
});

describe("back-office", () => {
  let homeId: string;
  let userToken: string;

  beforeAll(async () => {
    userToken = await login("awa@test.tg");
    const res = await mf.dispatchFetch(`${ORIGIN}/api/homes`, {
      method: "POST",
      headers: { origin: ORIGIN, "content-type": "application/json", cookie: `__Host-session=${userToken}` },
      body: JSON.stringify({ name: "Maison Awa" }),
    });
    homeId = ((await res.json()) as { id: string }).id;
  });

  it("enregistre un boîtier, refuse un doublon et une clé invalide", async () => {
    const { publicKey: ec } = generateKeyPairSync("ec", { namedCurve: "P-256" });
    const spki = ec.export({ format: "der", type: "spki" }).toString("base64");
    const claim = "ABCDEFGHIJKLMNOPQRST";
    expect((await admin("/api/admin/hubs", { body: { serial: "TH-0001", public_key: spki, claim_code: claim }, origin: ORIGIN })).status).toBe(201);
    expect((await admin("/api/admin/hubs", { body: { serial: "TH-0001", public_key: spki, claim_code: claim } })).status).toBe(409);
    expect((await admin("/api/admin/hubs", { body: { serial: "TH-0002", public_key: "A".repeat(120), claim_code: claim } })).status).toBe(400);
    const row = await (await mf.getD1Database("DB")).prepare("SELECT claim_code_hash FROM hubs WHERE serial = 'TH-0001'").first<{ claim_code_hash: string }>();
    expect(row!.claim_code_hash).toBe(createHash("sha256").update(claim).digest("hex"));
    const list = await admin("/api/admin/hubs");
    expect(list.body.hubs[0].serial).toBe("TH-0001");
  });

  it("tableau de bord : chiffres, coupure en cours", async () => {
    await sql("INSERT INTO telemetry (home_id, ts, soc, grid, pv_w, load_w, battery_w) VALUES (?, ?, 41, 0, 0, 800, -800)", homeId, Date.now());
    const r = await admin("/api/admin/stats");
    expect(r.status).toBe(200);
    expect(r.body.users.total).toBeGreaterThanOrEqual(2);
    expect(r.body.homes.total).toBe(1);
    expect(r.body.hubs.total).toBe(1);
    expect(r.body.outages).toEqual([expect.objectContaining({ id: homeId, name: "Maison Awa", soc: 41 })]);
  });

  it("recherche client et maison (les jokers % et _ sont pris à la lettre)", async () => {
    expect((await admin("/api/admin/users?q=awa")).body.users.map((u: { email: string }) => u.email)).toEqual(["awa@test.tg"]);
    expect((await admin("/api/admin/users?q=%25")).body.users).toEqual([]);
    expect((await admin("/api/admin/homes?q=awa@")).body.homes[0].id).toBe(homeId);
    const user = (await admin("/api/admin/users?q=awa")).body.users[0];
    const fiche = await admin(`/api/admin/users/${user.id}`);
    expect(fiche.body.homes).toEqual([expect.objectContaining({ id: homeId, role: "owner" })]);
  });

  it("fiche maison et accès installateur limité dans le temps, journalisé", async () => {
    expect((await admin(`/api/admin/homes/${homeId}/installers`, { body: { email: "tech@tes-home.tg", days: 60 } })).status).toBe(400);
    expect((await admin(`/api/admin/homes/${homeId}/installers`, { body: { email: "awa@test.tg", days: 3 } })).status).toBe(409);
    const add = await admin(`/api/admin/homes/${homeId}/installers`, { body: { email: "Tech@tes-home.tg", days: 3 } });
    expect(add.status).toBe(201);
    expect(add.body.expires_at).toBeGreaterThan(Date.now() + 2 * 86_400_000);
    const fiche = await admin(`/api/admin/homes/${homeId}`);
    expect(fiche.status).toBe(200);
    expect(fiche.body.members.map((m: { role: string }) => m.role).sort()).toEqual(["installer", "owner"]);
    expect(fiche.body.latest.soc).toBe(41);
    expect(fiche.body.audit[0]).toEqual(expect.objectContaining({ action: "installer_added", actor: "admin:equipe@tes-home.tg" }));
    const owner = fiche.body.members.find((m: { role: string }) => m.role === "owner");
    expect((await admin(`/api/admin/homes/${homeId}/installers/${owner.id}`, { method: "DELETE" })).status).toBe(404);
    expect((await admin(`/api/admin/homes/${homeId}/installers/${add.body.user_id}`, { method: "DELETE" })).status).toBe(200);
    expect((await admin("/api/admin/homes/inconnue")).status).toBe(404);
  });

  it("journal global", async () => {
    const r = await admin("/api/admin/audit");
    expect(r.body.audit.map((a: { action: string }) => a.action)).toEqual(expect.arrayContaining(["hub_registered", "installer_added", "installer_removed"]));
  });
});
