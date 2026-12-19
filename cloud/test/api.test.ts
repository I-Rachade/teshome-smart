/*
 * Tests d'intégration : le vrai Worker (dist/index.js) tourne dans Miniflare avec D1 et le Durable Object.
 * On joue un client (connexion, maison, règles, commandes) et un boîtier (WebSocket signée).
 */
import { readFileSync, readdirSync } from "node:fs";
import { createHmac, createHash } from "node:crypto";
import { Miniflare, convertV4MiniflareOptions } from "miniflare";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

const ORIGIN = "https://smart.test";
const PEPPER = "p".repeat(40);
let mf: Miniflare;

async function sql(q: string, ...args: unknown[]) {
  const db = await mf.getD1Database("DB");
  return db.prepare(q).bind(...args).run();
}

async function api(path: string, opts: { method?: string; body?: unknown; token?: string; origin?: string | null } = {}) {
  const headers: Record<string, string> = {};
  if (opts.body !== undefined) headers["content-type"] = "application/json";
  if (opts.token) headers["cookie"] = `__Host-session=${opts.token}`;
  if (opts.origin !== null) headers["origin"] = opts.origin ?? ORIGIN;
  const res = await mf.dispatchFetch(`${ORIGIN}${path}`, {
    method: opts.method ?? (opts.body === undefined ? "GET" : "POST"),
    headers,
    body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
  });
  const text = await res.text();
  return { status: res.status, body: text ? JSON.parse(text) : null, headers: res.headers };
}

/** Connexion d'un utilisateur : on écrit nous-mêmes un code connu (le vrai part par e-mail). */
async function login(email: string): Promise<string> {
  const code = "123456";
  const hash = createHmac("sha256", PEPPER).update(`${email}|${code}`).digest("hex");
  await sql("INSERT OR REPLACE INTO login_codes (email, code_hash, expires_at, attempts) VALUES (?, ?, ?, 0)", email, hash, Date.now() + 60_000);
  const r = await api("/api/auth/verify", { body: { email, code } });
  expect(r.status).toBe(200);
  expect(r.headers.get("set-cookie")).toContain("HttpOnly; Secure; SameSite=Strict");
  return r.body.token;
}

beforeAll(async () => {
  mf = new Miniflare(convertV4MiniflareOptions({
    workers: [
      {
    modules: true,
    scriptPath: "dist/index.js",
    compatibilityDate: "2026-12-01",
    compatibilityFlags: ["nodejs_compat"],
    d1Databases: ["DB"],
    durableObjects: { HUBS: "HubConnection" },
    bindings: {
      APP_ORIGIN: ORIGIN,
      MAIL_FROM: "test@test",
      ACCESS_TEAM_DOMAIN: "",
      ACCESS_AUD: "",
      TELEMETRY_RETENTION_DAYS: "90",
      OTP_PEPPER: PEPPER,
      DEV_LOG_CODES: "1",
    },
    serviceBindings: { ASSETS: () => new Response("site") },
      },
    ],
  }));
  const db = await mf.getD1Database("DB");
  for (const f of readdirSync("migrations").sort()) {
    const statements = readFileSync(`migrations/${f}`, "utf8")
      .split("\n")
      .filter((l) => !l.trim().startsWith("--"))
      .join("\n")
      .split(";")
      .map((s) => s.trim())
      .filter(Boolean);
    for (const s of statements) await db.prepare(s).run();
  }
});

afterAll(async () => {
  await mf?.dispose();
});

describe("connexion", () => {
  it("demande de code : même réponse pour tout e-mail, puis limite d'essais", async () => {
    for (let i = 0; i < 5; i++) expect((await api("/api/auth/code", { body: { email: "limite@test.tg" } })).status).toBe(200);
    expect((await api("/api/auth/code", { body: { email: "limite@test.tg" } })).status).toBe(429);
  });

  it("mauvais code refusé, code bloqué après 5 essais", async () => {
    await api("/api/auth/code", { body: { email: "essais@test.tg" } });
    for (let i = 0; i < 5; i++) expect((await api("/api/auth/verify", { body: { email: "essais@test.tg", code: "000000" } })).status).toBe(401);
    const row = await (await mf.getD1Database("DB")).prepare("SELECT * FROM login_codes WHERE email = ?").bind("essais@test.tg").first();
    expect(row).toBeNull();
  });

  it("sans session : 401 ; requête d'un autre site : 403 ; corps non JSON : 415", async () => {
    expect((await api("/api/homes")).status).toBe(401);
    const token = await login("origine@test.tg");
    expect((await api("/api/homes", { body: { name: "X" }, token, origin: "https://pirate.example" })).status).toBe(403);
    const res = await mf.dispatchFetch(`${ORIGIN}/api/homes`, {
      method: "POST",
      headers: { origin: ORIGIN, cookie: `__Host-session=${token}`, "content-type": "text/plain" },
      body: "{}",
    });
    expect(res.status).toBe(415);
  });

  it("en-têtes de sécurité", async () => {
    const r = await api("/api/me");
    expect(r.headers.get("x-content-type-options")).toBe("nosniff");
    expect(r.headers.get("cache-control")).toBe("no-store");
  });
});

describe("maisons, membres et isolation entre clients", () => {
  let owner: string;
  let other: string;
  let homeId: string;

  beforeAll(async () => {
    owner = await login("proprio@test.tg");
    other = await login("voisin@test.tg");
    const r = await api("/api/homes", { body: { name: "Maison Lomé", battery_wh: 10000 }, token: owner });
    expect(r.status).toBe(201);
    homeId = r.body.id;
  });

  it("le propriétaire voit sa maison et la règle standard", async () => {
    const r = await api(`/api/homes/${homeId}`, { token: owner });
    expect(r.status).toBe(200);
    expect(r.body.role).toBe("owner");
    const rules = await api(`/api/homes/${homeId}/rules`, { token: owner });
    expect(rules.body.rules.standard.shed_soc).toEqual({ "1": 0, "2": 30, "3": 60, "4": 101 });
  });

  it("un autre client ne voit rien (404, pas 403)", async () => {
    expect((await api(`/api/homes/${homeId}`, { token: other })).status).toBe(404);
    expect((await api(`/api/homes/${homeId}/rules`, { token: other })).status).toBe(404);
    expect((await api(`/api/homes/${homeId}/rules/reset`, { body: {}, token: other })).status).toBe(404);
  });

  it("un membre de la famille commande mais ne change pas les règles", async () => {
    expect((await api(`/api/homes/${homeId}/members`, { body: { email: "voisin@test.tg", role: "member" }, token: owner })).status).toBe(201);
    expect((await api(`/api/homes/${homeId}`, { token: other })).status).toBe(200);
    const rules = (await api(`/api/homes/${homeId}/rules`, { token: other })).body.rules;
    expect((await api(`/api/homes/${homeId}/rules`, { method: "PUT", body: rules, token: other })).status).toBe(403);
    expect((await api(`/api/homes/${homeId}/members`, { body: { email: "x@test.tg", role: "owner" }, token: other })).status).toBe(403);
  });

  it("le dernier propriétaire ne peut pas partir", async () => {
    const me = (await api("/api/me", { token: owner })).body.user.id;
    expect((await api(`/api/homes/${homeId}/members/${me}`, { method: "DELETE", token: owner })).status).toBe(409);
  });

  it("l'accès installateur expire", async () => {
    const r = await api(`/api/homes/${homeId}/members`, { body: { email: "install@test.tg", role: "installer", days: 3 }, token: owner });
    expect(r.body.expires_at).toBeGreaterThan(Date.now());
    const inst = await login("install@test.tg");
    expect((await api(`/api/homes/${homeId}`, { token: inst })).status).toBe(200);
    await sql("UPDATE home_members SET expires_at = ? WHERE home_id = ? AND role = 'installer'", Date.now() - 1, homeId);
    expect((await api(`/api/homes/${homeId}`, { token: inst })).status).toBe(404);
  });

  it("règles du client validées ; appareil inconnu refusé", async () => {
    const rules = (await api(`/api/homes/${homeId}/rules`, { token: owner })).body.rules;
    rules.custom = [{ id: "a", name: "Test", enabled: true, when: { type: "grid_lost" }, if: [], then: [{ type: "off", devices: [999] }] }];
    const r = await api(`/api/homes/${homeId}/rules`, { method: "PUT", body: rules, token: owner });
    expect(r.status).toBe(400);
    expect(r.body.error).toBe("unknown_devices");
  });
});

describe("boîtier", () => {
  const SERIAL = "TH-TEST-0001";
  const CLAIM = "ABCDEFGHIJKLMNOP";
  let keys: CryptoKeyPair;
  let owner: string;
  let homeId: string;

  beforeAll(async () => {
    keys = (await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"])) as CryptoKeyPair;
    const spki = Buffer.from(await crypto.subtle.exportKey("spki", keys.publicKey)).toString("base64");
    const claimHash = createHash("sha256").update(CLAIM).digest("hex");
    await sql("INSERT INTO hubs (serial, public_key, claim_code_hash, created_at) VALUES (?, ?, ?, ?)", SERIAL, spki, claimHash, Date.now());
    owner = await login("boitier@test.tg");
    homeId = (await api("/api/homes", { body: { name: "Maison boîtier" }, token: owner })).body.id;
  });

  async function connect() {
    const res = await mf.dispatchFetch(`${ORIGIN}/hub/connect?serial=${SERIAL}`, { headers: { upgrade: "websocket" } });
    expect(res.status).toBe(101);
    const ws = res.webSocket!;
    const inbox: any[] = [];
    const waiters: ((m: any) => void)[] = [];
    ws.addEventListener("message", (e) => {
      const m = JSON.parse(e.data as string);
      const w = waiters.shift();
      if (w) w(m);
      else inbox.push(m);
    });
    const closed = new Promise<number>((r) => ws.addEventListener("close", (e) => r(e.code)));
    ws.accept();
    const next = () => (inbox.length ? Promise.resolve(inbox.shift()) : new Promise<any>((r) => waiters.push(r)));
    const send = (m: unknown) => ws.send(JSON.stringify(m));
    return { ws, next, send, closed };
  }

  async function sign(nonce: string) {
    const sig = await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, keys.privateKey, new TextEncoder().encode(`teshome-hub-v1|${SERIAL}|${nonce}`));
    return Buffer.from(sig).toString("base64url");
  }

  it("mauvais code de réclamation refusé, bon code accepté, pas deux fois", async () => {
    expect((await api(`/api/homes/${homeId}/hub`, { body: { serial: SERIAL, claim_code: "WRONGWRONGWRONG1" }, token: owner })).status).toBe(400);
    expect((await api(`/api/homes/${homeId}/hub`, { body: { serial: SERIAL, claim_code: CLAIM }, token: owner })).status).toBe(201);
    const thief = await login("voleur@test.tg");
    const h2 = (await api("/api/homes", { body: { name: "Autre" }, token: thief })).body.id;
    expect((await api(`/api/homes/${h2}/hub`, { body: { serial: SERIAL, claim_code: CLAIM }, token: thief })).status).toBe(409);
  });

  it("numéro de série inconnu : pas de liaison", async () => {
    const res = await mf.dispatchFetch(`${ORIGIN}/hub/connect?serial=TH-INCONNU`, { headers: { upgrade: "websocket" } });
    expect(res.status).toBe(404);
  });

  it("signature fausse : liaison fermée", async () => {
    const h = await connect();
    const ch = await h.next();
    expect(ch.t).toBe("challenge");
    h.send({ t: "auth", sig: await sign("autre-nonce") });
    expect(await h.closed).toBe(4001);
  });

  it("message avant authentification : liaison fermée", async () => {
    const h = await connect();
    await h.next();
    h.send({ t: "tel", valid: true, soc: 50, grid: true, pv_w: 0, load_w: 0, battery_w: 0 });
    expect(await h.closed).toBe(4001);
  });

  it("boîtier authentifié : règles, appareils, coupure, commande à distance", async () => {
    const h = await connect();
    const ch = await h.next();
    h.send({ t: "auth", sig: await sign(ch.nonce) });
    expect((await h.next()).t).toBe("welcome");

    // Version des règles différente : le cloud envoie les règles.
    h.send({ t: "hello", v: 1, fw: "0.1.0", rules_version: 0 });
    const rules = await h.next();
    expect(rules.t).toBe("rules");
    expect(rules.body.standard.shed_soc["4"]).toBe(101);
    expect(rules.body.standard.soc_source).toBe("auto");
    expect(rules.body.standard.voltage_curve[0]).toEqual({ v: 44, soc: 0 });

    h.send({ t: "devices", list: [{ id: 4, kind: "zigbee", model: "TS011F", on: true, reachable: true }] });
    h.send({ t: "tel", valid: true, soc: 80, grid: true, pv_w: 1200, load_w: 900, battery_w: 300 });
    h.send({ t: "tel", valid: true, soc: 79, soc_src: "voltage", battery_v: 52.62, grid: false, pv_w: 0, load_w: 900, battery_w: -900 });
    h.send({ t: "ping" });
    expect((await h.next()).t).toBe("pong");

    const alerts = (await api(`/api/homes/${homeId}/alerts`, { token: owner })).body.alerts;
    expect(alerts.map((a: any) => a.kind)).toContain("grid_lost");

    const home = (await api(`/api/homes/${homeId}`, { token: owner })).body;
    expect(home.hub.online).toBe(true);
    expect(home.hub.latest.soc).toBe(79);
    expect(home.hub.latest.battery_v).toBe(52.62);
    expect(home.hub.latest.soc_src).toBe("voltage");

    const devices = (await api(`/api/homes/${homeId}/devices`, { token: owner })).body.devices;
    expect(devices).toHaveLength(1);
    const dev = devices[0];

    // Priorité changée : le boîtier reçoit les nouvelles règles.
    expect((await api(`/api/homes/${homeId}/devices/${dev.id}`, { method: "PATCH", body: { priority: 4, name: "Clim salon" }, token: owner })).status).toBe(200);
    const pushed = await h.next();
    expect(pushed.t).toBe("rules");
    expect(pushed.devices).toEqual([{ id: 4, priority: 4, surplus: false }]);

    // Commande à distance : le boîtier confirme.
    const cmdP = api(`/api/homes/${homeId}/devices/${dev.id}/command`, { body: { on: false }, token: owner });
    const cmd = await h.next();
    expect(cmd).toMatchObject({ t: "cmd", device: 4, on: false, hold_s: 3600 });
    h.send({ t: "ack", id: cmd.id, ok: true });
    expect((await cmdP).status).toBe(200);

    // Règle du client sur cet appareil : acceptée et envoyée.
    const rs = (await api(`/api/homes/${homeId}/rules`, { token: owner })).body.rules;
    rs.custom = [{ id: "clim", name: "Clim off si coupure", enabled: true, when: { type: "grid_lost" }, if: [], then: [{ type: "off", devices: [4] }] }];
    expect((await api(`/api/homes/${homeId}/rules`, { method: "PUT", body: rs, token: owner })).status).toBe(200);
    expect((await h.next()).body.custom[0].id).toBe("clim");

    // Courbe de batterie plomb 24 V, pourcentage d'après la tension : envoyée au boîtier.
    rs.standard.soc_source = "voltage";
    rs.standard.voltage_curve = [{ v: 23.6, soc: 0 }, { v: 24.4, soc: 50 }, { v: 25.4, soc: 100 }];
    expect((await api(`/api/homes/${homeId}/rules`, { method: "PUT", body: rs, token: owner })).status).toBe(200);
    expect((await h.next()).body.standard).toMatchObject({ soc_source: "voltage", voltage_curve: [{ v: 23.6, soc: 0 }, { v: 24.4, soc: 50 }, { v: 25.4, soc: 100 }] });

    // Étalonnage de la tension au multimètre : le boîtier reçoit la valeur en millivolts.
    expect((await api(`/api/homes/${homeId}/hub/vbat-calibration`, { body: { volts: 5 }, token: owner })).status).toBe(400);
    const calP = api(`/api/homes/${homeId}/hub/vbat-calibration`, { body: { volts: 24.83 }, token: owner });
    const cal = await h.next();
    expect(cal).toMatchObject({ t: "vbat_cal", mv: 24830 });
    h.send({ t: "ack", id: cal.id, ok: true });
    expect((await calP).status).toBe(200);

    // Journal.
    const log = (await api(`/api/homes/${homeId}/audit`, { token: owner })).body.entries.map((e: any) => e.action);
    expect(log).toEqual(expect.arrayContaining(["device_command", "rules_updated", "hub_claimed", "vbat_calibrated"]));
    h.ws.close();
  });

  it("boîtier hors ligne : la commande échoue proprement", async () => {
    const dev = (await api(`/api/homes/${homeId}/devices`, { token: owner })).body.devices[0];
    await new Promise((r) => setTimeout(r, 200));
    const r = await api(`/api/homes/${homeId}/devices/${dev.id}/command`, { body: { on: true }, token: owner });
    expect(r.status).toBe(503);
  });

  it("admin fermé sans Cloudflare Access", async () => {
    expect((await api("/api/admin/hubs", {})).status).toBe(403);
  });
});
