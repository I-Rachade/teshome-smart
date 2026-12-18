/*
 * HubConnection : un Durable Object par boîtier (nommé par son numéro de série).
 *
 * Le boîtier ouvre lui-même une WebSocket TLS vers /hub/connect (aucun port ouvert chez le client).
 * Il doit d'abord prouver son identité : le cloud envoie un nonce aléatoire, le boîtier le signe avec
 * sa clé privée ECDSA P-256 créée en usine (jamais sortie du boîtier, flash chiffrée), le cloud vérifie
 * avec la clé publique enregistrée. Tant que ce n'est pas fait, tout autre message ferme la liaison.
 *
 * Le Durable Object utilise l'API WebSocket « hibernation » : il ne coûte rien quand rien ne passe.
 */
import { DurableObject } from "cloudflare:workers";
import type { Env } from "../env";
import { createAlert } from "../lib/alerts";
import { b64url, importHubKey, randomBytes, verifyHubSignature } from "../lib/crypto";
import { authMessage, hubAuthMsg, hubMsg, MAX_HUB_MESSAGE, PROTOCOL_VERSION, type CloudMsg, type HubMsg } from "../lib/protocol";
import { loadRuleSet } from "../lib/rules";

const AUTH_TIMEOUT_MS = 10_000;
const OFFLINE_GRACE_MS = 120_000;
const TELEMETRY_EVERY_MS = 60_000;
const ACK_TIMEOUT_MS = 8_000;
const MAX_MSGS_PER_10S = 60;

interface Attachment {
  serial: string;
  authed: boolean;
  nonce: string;
  openedAt: number;
}

interface Latest {
  ts: number;
  valid: boolean;
  soc: number | null;
  soc_src: "inverter" | "voltage" | null;
  battery_v: number | null;
  grid: boolean | null;
  pv_w: number | null;
  load_w: number | null;
  battery_w: number | null;
}

interface HubRow {
  home_id: string | null;
  public_key: string;
  revoked_at: number | null;
}

export class HubConnection extends DurableObject<Env> {
  private pending = new Map<string, (r: { ok: boolean; err?: string }) => void>();
  private msgCount = new Map<WebSocket, { n: number; since: number }>();

  // --- Appels internes depuis le Worker (jamais exposés directement à internet) ---

  override async fetch(request: Request): Promise<Response> {
    const url = new URL(request.url);
    const serial = request.headers.get("x-hub-serial") ?? "";
    switch (url.pathname) {
      case "/connect":
        return this.openSocket(serial);
      case "/status":
        return Response.json(await this.status());
      case "/command": {
        const b = (await request.json()) as { id: string; device: number; on: boolean; hold_s: number };
        return Response.json(await this.sendAndWait({ t: "cmd", id: b.id, device: b.device, on: b.on, hold_s: b.hold_s }, b.id));
      }
      case "/permit_join": {
        const b = (await request.json()) as { id: string; seconds: number };
        return Response.json(await this.sendAndWait({ t: "permit_join", id: b.id, seconds: b.seconds }, b.id));
      }
      case "/vbat_cal": {
        const b = (await request.json()) as { id: string; mv: number };
        return Response.json(await this.sendAndWait({ t: "vbat_cal", id: b.id, mv: b.mv }, b.id));
      }
      case "/rules":
        await this.pushRules();
        return Response.json({ ok: true });
      case "/disconnect":
        for (const ws of this.ctx.getWebSockets()) ws.close(4003, "revoked");
        await this.ctx.storage.deleteAll();
        return Response.json({ ok: true });
      default:
        return new Response("not found", { status: 404 });
    }
  }

  private openSocket(serial: string): Response {
    const pair = new WebSocketPair();
    const [client, server] = [pair[0], pair[1]];
    this.ctx.acceptWebSocket(server);
    const nonce = b64url(randomBytes(32));
    const att: Attachment = { serial, authed: false, nonce, openedAt: Date.now() };
    server.serializeAttachment(att);
    this.send(server, { t: "challenge", nonce, v: PROTOCOL_VERSION });
    void this.scheduleAlarm(Date.now() + AUTH_TIMEOUT_MS);
    return new Response(null, { status: 101, webSocket: client });
  }

  // --- Messages du boîtier ---

  override async webSocketMessage(ws: WebSocket, data: string | ArrayBuffer): Promise<void> {
    const size = typeof data === "string" ? data.length : data.byteLength;
    if (size > MAX_HUB_MESSAGE || typeof data !== "string") return ws.close(1009, "too_big");
    if (!this.allowMessage(ws)) return ws.close(1008, "rate_limited");

    let raw: unknown;
    try {
      raw = JSON.parse(data);
    } catch {
      return ws.close(1007, "invalid_json");
    }
    const att = ws.deserializeAttachment() as Attachment;

    if (!att.authed) {
      const a = hubAuthMsg.safeParse(raw);
      if (!a.success) return ws.close(4001, "auth_required");
      return this.authenticate(ws, att, a.data.sig);
    }

    const m = hubMsg.safeParse(raw);
    if (!m.success) {
      this.send(ws, { t: "error", code: "invalid_message" });
      return;
    }
    await this.handle(ws, att.serial, m.data);
  }

  private async authenticate(ws: WebSocket, att: Attachment, sig: string): Promise<void> {
    const hub = await this.env.DB.prepare("SELECT home_id, public_key, revoked_at FROM hubs WHERE serial = ?")
      .bind(att.serial)
      .first<HubRow>();
    const ok =
      hub !== null &&
      hub.revoked_at === null &&
      Date.now() - att.openedAt < AUTH_TIMEOUT_MS &&
      (await verifyHubSignature(await importHubKey(hub.public_key), authMessage(att.serial, att.nonce), sig));
    if (!ok) {
      console.warn("authentification boîtier refusée", att.serial);
      return ws.close(4001, "auth_failed");
    }
    // Une seule liaison par boîtier : la nouvelle remplace l'ancienne.
    for (const other of this.ctx.getWebSockets()) {
      if (other !== ws && (other.deserializeAttachment() as Attachment).authed) other.close(4000, "replaced");
    }
    ws.serializeAttachment({ ...att, authed: true, nonce: "" } satisfies Attachment);
    this.send(ws, { t: "welcome" });

    const wasOffline = (await this.ctx.storage.get<boolean>("offlineAlerted")) === true;
    await this.ctx.storage.put({ serial: att.serial, offlineAlerted: false, offlineCheckAt: 0 });
    await this.env.DB.prepare("UPDATE hubs SET online = 1, last_seen_at = ? WHERE serial = ?").bind(Date.now(), att.serial).run();
    if (wasOffline && hub!.home_id) await createAlert(this.env, hub!.home_id, "hub_online", "Le boîtier est de nouveau en ligne.");
  }

  private async homeId(serial: string): Promise<string | null> {
    const row = await this.env.DB.prepare("SELECT home_id FROM hubs WHERE serial = ? AND revoked_at IS NULL")
      .bind(serial)
      .first<{ home_id: string | null }>();
    return row?.home_id ?? null;
  }

  private async handle(ws: WebSocket, serial: string, m: HubMsg): Promise<void> {
    if (m.t === "ping") return this.send(ws, { t: "pong" });
    if (m.t === "ack") {
      this.pending.get(m.id)?.({ ok: m.ok, err: m.err });
      this.pending.delete(m.id);
      return;
    }
    const homeId = await this.homeId(serial);
    if (m.t === "hello") {
      await this.env.DB.prepare("UPDATE hubs SET firmware = ?, last_seen_at = ? WHERE serial = ?").bind(m.fw, Date.now(), serial).run();
      if (!homeId) return;
      const rs = await this.env.DB.prepare("SELECT version FROM rule_sets WHERE home_id = ?").bind(homeId).first<{ version: number }>();
      if (rs && rs.version !== m.rules_version) await this.pushRules();
      return;
    }
    // Un boîtier pas encore relié à une maison n'envoie rien d'autre que hello et ping.
    if (!homeId) return;

    switch (m.t) {
      case "tel":
        return this.onTelemetry(homeId, m);
      case "devices":
        return this.onDevices(homeId, m.list);
      case "state":
        await this.env.DB.prepare("UPDATE devices SET is_on = ?, updated_at = ? WHERE home_id = ? AND hub_device_id = ?")
          .bind(m.on ? 1 : 0, Date.now(), homeId, m.id)
          .run();
        return;
      case "rules_applied":
        await this.ctx.storage.put("rulesApplied", m.version);
        return;
      case "notify":
        return createAlert(this.env, homeId, "rule", m.message);
    }
  }

  private async onTelemetry(homeId: string, m: Extract<HubMsg, { t: "tel" }>): Promise<void> {
    const prev = await this.ctx.storage.get<Latest>("latest");
    const now = Date.now();
    const latest: Latest = {
      ts: now,
      valid: m.valid,
      soc: m.soc,
      soc_src: m.soc_src ?? null,
      battery_v: m.battery_v ?? null,
      grid: m.grid,
      pv_w: m.pv_w,
      load_w: m.load_w,
      battery_w: m.battery_w,
    };
    await this.ctx.storage.put("latest", latest);
    if (!m.valid) return;

    // Coupure et retour du réseau.
    if (prev?.valid && prev.grid !== null && m.grid !== null && prev.grid !== m.grid) {
      if (m.grid) await createAlert(this.env, homeId, "grid_back", "Le courant du réseau est revenu.");
      else await createAlert(this.env, homeId, "grid_lost", `Coupure de courant. Batterie à ${m.soc ?? "?"} %.`);
    }
    // Batterie faible : une alerte en passant sous le seuil, pas à chaque mesure.
    if (m.soc !== null && prev?.soc != null && m.grid === false) {
      const rs = await this.env.DB.prepare("SELECT body FROM rule_sets WHERE home_id = ?").bind(homeId).first<{ body: string }>();
      const threshold = rs ? loadRuleSet(rs.body).standard.low_battery_alert_soc : 20;
      if (prev.soc >= threshold && m.soc < threshold) {
        await createAlert(this.env, homeId, "low_battery", `Batterie faible : ${m.soc} %, réseau toujours coupé.`);
      }
    }
    // Historique : une mesure par minute au plus.
    const lastSaved = (await this.ctx.storage.get<number>("lastSaved")) ?? 0;
    if (now - lastSaved >= TELEMETRY_EVERY_MS) {
      await this.ctx.storage.put("lastSaved", now);
      await this.env.DB.prepare(
        "INSERT OR REPLACE INTO telemetry (home_id, ts, soc, grid, pv_w, load_w, battery_w, battery_v) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
      )
        .bind(homeId, now, m.soc, m.grid === null ? null : m.grid ? 1 : 0, m.pv_w, m.load_w, m.battery_w, m.battery_v ?? null)
        .run();
      await this.env.DB.prepare("UPDATE hubs SET last_seen_at = ? WHERE home_id = ?").bind(now, homeId).run();
    }
  }

  private async onDevices(homeId: string, list: Extract<HubMsg, { t: "devices" }>["list"]): Promise<void> {
    const now = Date.now();
    const stmts = list.map((d) =>
      this.env.DB.prepare(
        `INSERT INTO devices (id, home_id, hub_device_id, name, kind, model, is_on, reachable, updated_at)
         VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9)
         ON CONFLICT(home_id, hub_device_id) DO UPDATE SET kind = ?5, model = ?6, is_on = ?7, reachable = ?8, updated_at = ?9`,
      ).bind(
        b64url(randomBytes(16)),
        homeId,
        d.id,
        `Appareil ${d.id}`,
        d.kind,
        d.model ?? null,
        d.on === null ? null : d.on ? 1 : 0,
        d.reachable ? 1 : 0,
        now,
      ),
    );
    if (stmts.length) await this.env.DB.batch(stmts);
  }

  // --- Envois vers le boîtier ---

  private authedSocket(): WebSocket | null {
    for (const ws of this.ctx.getWebSockets()) {
      if ((ws.deserializeAttachment() as Attachment).authed) return ws;
    }
    return null;
  }

  private send(ws: WebSocket, m: CloudMsg): void {
    try {
      ws.send(JSON.stringify(m));
    } catch {
      /* liaison déjà fermée */
    }
  }

  private async sendAndWait(m: CloudMsg, id: string): Promise<{ ok: boolean; err?: string }> {
    const ws = this.authedSocket();
    if (!ws) return { ok: false, err: "hub_offline" };
    const result = new Promise<{ ok: boolean; err?: string }>((resolve) => {
      this.pending.set(id, resolve);
      setTimeout(() => {
        if (this.pending.delete(id)) resolve({ ok: false, err: "timeout" });
      }, ACK_TIMEOUT_MS);
    });
    this.send(ws, m);
    return result;
  }

  /** Envoie au boîtier les règles de la maison et la priorité de chaque appareil. */
  private async pushRules(): Promise<void> {
    const ws = this.authedSocket();
    if (!ws) return; // le boîtier les recevra à sa prochaine connexion (message hello)
    const serial = (ws.deserializeAttachment() as Attachment).serial;
    const homeId = await this.homeId(serial);
    if (!homeId) return;
    const rs = await this.env.DB.prepare("SELECT version, body FROM rule_sets WHERE home_id = ?").bind(homeId).first<{ version: number; body: string }>();
    if (!rs) return;
    const { results } = await this.env.DB.prepare("SELECT hub_device_id, priority, surplus_load FROM devices WHERE home_id = ?")
      .bind(homeId)
      .all<{ hub_device_id: number; priority: number; surplus_load: number }>();
    this.send(ws, {
      t: "rules",
      version: rs.version,
      body: loadRuleSet(rs.body),
      devices: results.map((d) => ({ id: d.hub_device_id, priority: d.priority, surplus: d.surplus_load === 1 })),
    });
  }

  private async status() {
    const latest = (await this.ctx.storage.get<Latest>("latest")) ?? null;
    return { online: this.authedSocket() !== null, latest, rules_applied: (await this.ctx.storage.get<number>("rulesApplied")) ?? null };
  }

  private allowMessage(ws: WebSocket): boolean {
    const now = Date.now();
    const c = this.msgCount.get(ws);
    if (!c || now - c.since > 10_000) {
      this.msgCount.set(ws, { n: 1, since: now });
      return true;
    }
    c.n++;
    return c.n <= MAX_MSGS_PER_10S;
  }

  // --- Fermeture, délai d'authentification et détection « hors ligne » ---

  override async webSocketClose(ws: WebSocket): Promise<void> {
    await this.onSocketGone(ws);
  }

  override async webSocketError(ws: WebSocket): Promise<void> {
    await this.onSocketGone(ws);
  }

  private async onSocketGone(ws: WebSocket): Promise<void> {
    this.msgCount.delete(ws);
    const att = ws.deserializeAttachment() as Attachment | null;
    if (!att?.authed) return;
    // On attend un peu avant d'alerter : un boîtier qui se reconnecte vite n'est pas « hors ligne ».
    const at = Date.now() + OFFLINE_GRACE_MS;
    await this.ctx.storage.put("offlineCheckAt", at);
    await this.scheduleAlarm(at);
  }

  private async scheduleAlarm(at: number): Promise<void> {
    const cur = await this.ctx.storage.getAlarm();
    if (cur === null || at < cur) await this.ctx.storage.setAlarm(at);
  }

  override async alarm(): Promise<void> {
    const now = Date.now();
    // Liaisons qui ne se sont pas authentifiées à temps.
    for (const ws of this.ctx.getWebSockets()) {
      const att = ws.deserializeAttachment() as Attachment;
      if (!att.authed && now - att.openedAt >= AUTH_TIMEOUT_MS) ws.close(4001, "auth_timeout");
    }
    const checkAt = (await this.ctx.storage.get<number>("offlineCheckAt")) ?? 0;
    if (checkAt && now >= checkAt) {
      await this.ctx.storage.put("offlineCheckAt", 0);
      if (!this.authedSocket()) {
        const serial = await this.ctx.storage.get<string>("serial");
        if (serial) {
          await this.env.DB.prepare("UPDATE hubs SET online = 0 WHERE serial = ?").bind(serial).run();
          const homeId = await this.homeId(serial);
          if (homeId) {
            await createAlert(this.env, homeId, "hub_offline", "Le boîtier ne répond plus depuis 2 minutes (internet ou alimentation).");
            await this.ctx.storage.put("offlineAlerted", true);
          }
        }
      }
    } else if (checkAt) {
      await this.ctx.storage.setAlarm(checkAt);
    }
    // Encore des liaisons en attente d'authentification : on revient vérifier.
    const waiting = this.ctx.getWebSockets().filter((ws) => !(ws.deserializeAttachment() as Attachment).authed);
    if (waiting.length) await this.scheduleAlarm(now + AUTH_TIMEOUT_MS);
  }
}
