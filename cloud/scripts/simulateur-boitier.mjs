#!/usr/bin/env node
/*
 * Simulateur de boîtier TES-HOME pour développer l'app sans matériel.
 * Il fait exactement ce que fera le firmware : connexion WebSocket, signature du défi avec sa clé
 * ECDSA P-256, puis mesures toutes les 5 s, liste d'appareils, réponses aux commandes.
 *
 *   node scripts/simulateur-boitier.mjs init TH-DEV-0001        # crée la clé et affiche les valeurs à enregistrer
 *   node scripts/simulateur-boitier.mjs run  TH-DEV-0001 http://localhost:8787
 *
 * Touches : c = coupure / retour du réseau. La batterie baisse pendant la coupure.
 * Option --coupure : simule une coupure 15 s après le démarrage (pour les démos et les tests).
 * La clé privée reste dans .simulateur/ (ignoré par Git). Pour le développement uniquement.
 */
import { webcrypto as crypto, randomBytes, createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync, existsSync } from "node:fs";

const [cmd, serial, base = "http://localhost:8787"] = process.argv.slice(2).filter((a) => !a.startsWith("--"));
if (!cmd || !serial) {
  console.log("usage : simulateur-boitier.mjs init|run SERIAL [URL]");
  process.exit(1);
}
const dir = ".simulateur";
const keyFile = `${dir}/${serial}.json`;

if (cmd === "init") {
  mkdirSync(dir, { recursive: true });
  const kp = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"]);
  const spki = Buffer.from(await crypto.subtle.exportKey("spki", kp.publicKey)).toString("base64");
  const jwk = await crypto.subtle.exportKey("jwk", kp.privateKey);
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const claim = [...randomBytes(20)].map((b) => alphabet[b % 32]).join("");
  writeFileSync(keyFile, JSON.stringify({ jwk, spki, claim }), { mode: 0o600 });
  const hash = createHash("sha256").update(claim).digest("hex");
  console.log(`Clé créée dans ${keyFile}.\n`);
  console.log(`Enregistrement local (D1) :\n  npx wrangler d1 execute teshome-smart-db --local --command "INSERT INTO hubs (serial, public_key, claim_code_hash, created_at) VALUES ('${serial}', '${spki}', '${hash}', ${Date.now()})"\n`);
  console.log(`Code de réclamation à saisir dans l'app : ${claim}`);
  process.exit(0);
}

if (!existsSync(keyFile)) throw new Error(`lancez d'abord : init ${serial}`);
const { jwk } = JSON.parse(readFileSync(keyFile, "utf8"));
const key = await crypto.subtle.importKey("jwk", jwk, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);

const state = { grid: true, soc: 85, rulesVersion: 0, devices: new Map([[1, true], [2, true], [3, true], [4, true]]) };
const url = `${base.replace(/^http/, "ws")}/hub/connect?serial=${encodeURIComponent(serial)}`;
const ws = new WebSocket(url);
const send = (m) => ws.send(JSON.stringify(m));

ws.addEventListener("message", async (e) => {
  const m = JSON.parse(e.data);
  if (m.t === "challenge") {
    const sig = await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, key, new TextEncoder().encode(`teshome-hub-v1|${serial}|${m.nonce}`));
    send({ t: "auth", sig: Buffer.from(sig).toString("base64url") });
  } else if (m.t === "welcome") {
    console.log("authentifié");
    send({ t: "hello", v: 1, fw: "sim-0.1", rules_version: state.rulesVersion });
    send({
      t: "devices",
      list: [...state.devices].map(([id, on]) => ({ id, kind: id === 4 ? "tuya_wifi" : "zigbee", model: "TS011F", on, reachable: true })),
    });
  } else if (m.t === "rules") {
    state.rulesVersion = m.version;
    console.log("règles reçues : version %d, seuils %s", m.version, JSON.stringify(m.body.standard.shed_soc));
    send({ t: "rules_applied", version: m.version });
  } else if (m.t === "cmd") {
    state.devices.set(m.device, m.on);
    console.log(`commande : appareil ${m.device} ${m.on ? "ON" : "OFF"}`);
    send({ t: "ack", id: m.id, ok: true });
  } else if (m.t === "vbat_cal") {
    console.log("étalonnage de la tension : %d mV", m.mv);
    state.vcal = m.mv / 1000 - batteryVolts(state.soc);
    send({ t: "ack", id: m.id, ok: true });
  } else if (m.t === "permit_join") {
    send({ t: "ack", id: m.id, ok: true });
  } else if (m.t === "error") {
    console.warn("erreur du cloud :", m.code);
  }
});
ws.addEventListener("close", (e) => {
  console.log("liaison fermée", e.code, e.reason);
  process.exit(e.code === 1000 ? 0 : 1);
});

/** Tension d'une batterie lithium 48 V selon sa charge (approximation linéaire entre 48 et 54,4 V). */
function batteryVolts(soc) {
  return 48 + (6.4 * soc) / 100;
}

setInterval(() => {
  if (ws.readyState !== WebSocket.OPEN) return;
  if (!state.grid) state.soc = Math.max(0, state.soc - 1);
  else state.soc = Math.min(100, state.soc + 1);
  const load = [...state.devices.values()].filter(Boolean).length * 350;
  const pv = state.grid ? 1500 : 0;
  const battery_v = Math.round((batteryVolts(state.soc) + (state.vcal ?? 0)) * 100) / 100;
  send({ t: "tel", valid: true, soc: state.soc, soc_src: "inverter", battery_v, grid: state.grid, pv_w: pv, load_w: load, battery_w: state.grid ? pv - load : -load });
}, 5000);

if (process.argv.includes("--coupure")) {
  setTimeout(() => {
    state.grid = false;
    console.log("coupure du réseau (simulée)");
  }, 15_000);
}

if (process.stdin.isTTY) {
  process.stdin.setRawMode(true);
  process.stdin.on("data", (d) => {
    const k = d.toString();
    if (k === "\u0003") process.exit(0);
    if (k === "c") {
      state.grid = !state.grid;
      console.log(state.grid ? "retour du réseau" : "coupure du réseau");
    }
  });
}
