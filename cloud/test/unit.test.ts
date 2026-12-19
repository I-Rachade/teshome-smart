import { describe, expect, it } from "vitest";
import { derToRawSig, safeEqual, sixDigitCode, verifyHubSignature, b64url } from "../src/lib/crypto";
import { defaultRuleSet, referencedDevices, ruleSetSchema } from "../src/lib/rules";
import { hubMsg } from "../src/lib/protocol";

describe("crypto", () => {
  it("code à 6 chiffres", () => {
    for (let i = 0; i < 200; i++) expect(sixDigitCode()).toMatch(/^\d{6}$/);
  });

  it("comparaison en temps constant", () => {
    expect(safeEqual("abc", "abc")).toBe(true);
    expect(safeEqual("abc", "abd")).toBe(false);
    expect(safeEqual("abc", "abcd")).toBe(false);
  });

  it("signature DER (mbedTLS) acceptée comme la signature brute", async () => {
    const kp = (await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"])) as CryptoKeyPair;
    const msg = "teshome-hub-v1|TH-000001|nonce";
    const raw = new Uint8Array(await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, kp.privateKey, new TextEncoder().encode(msg)));
    // Construit la forme DER à partir de r||s, comme mbedtls_pk_sign.
    const int = (b: Uint8Array) => {
      let v = b;
      while (v.length > 1 && v[0] === 0 && v[1]! < 0x80) v = v.slice(1);
      if (v[0]! & 0x80) v = new Uint8Array([0, ...v]);
      return [0x02, v.length, ...v];
    };
    const body = [...int(raw.slice(0, 32)), ...int(raw.slice(32))];
    const der = new Uint8Array([0x30, body.length, ...body]);
    expect(derToRawSig(der)).toEqual(raw);
    expect(await verifyHubSignature(kp.publicKey, msg, b64url(der))).toBe(true);
    expect(await verifyHubSignature(kp.publicKey, msg + "x", b64url(der))).toBe(false);
    expect(await verifyHubSignature(kp.publicKey, msg, "AAAA")).toBe(false);
  });
});

describe("règles", () => {
  it("la règle standard est valide", () => {
    expect(ruleSetSchema.safeParse(defaultRuleSet()).success).toBe(true);
  });

  it("refuse les seuils hors limites et les champs inconnus", () => {
    const rs = defaultRuleSet();
    expect(ruleSetSchema.safeParse({ ...rs, standard: { ...rs.standard, hysteresis: 99 } }).success).toBe(false);
    expect(ruleSetSchema.safeParse({ ...rs, extra: 1 }).success).toBe(false);
  });

  it("règle du client QUAND + SI + ALORS", () => {
    const rs = defaultRuleSet();
    rs.custom.push({
      id: "nuit",
      name: "Clim chambre la nuit si batterie > 70 %",
      enabled: true,
      when: { type: "time", at: "22:00" },
      if: [{ type: "soc_between", min: 70, max: 100 }],
      then: [{ type: "on", devices: [4] }, { type: "notify", message: "Clim allumée" }],
    });
    const p = ruleSetSchema.safeParse(rs);
    expect(p.success).toBe(true);
    expect([...referencedDevices(rs)]).toEqual([4]);
  });

  it("refuse les identifiants en double et min > max", () => {
    const rs = defaultRuleSet();
    const r = {
      id: "a",
      name: "a",
      enabled: true,
      when: { type: "grid_lost" as const },
      if: [{ type: "soc_between" as const, min: 80, max: 20 }],
      then: [{ type: "off" as const, devices: [1] }],
    };
    rs.custom.push(r, { ...r, if: [] });
    const p = ruleSetSchema.safeParse(rs);
    expect(p.success).toBe(false);
    expect(p.error!.issues.map((i) => i.message)).toEqual(expect.arrayContaining(["identifiant en double", "min > max"]));
  });
});

describe("protocole boîtier", () => {
  it("accepte une mesure valide et refuse les valeurs aberrantes", () => {
    expect(hubMsg.safeParse({ t: "tel", valid: true, soc: 55, grid: false, pv_w: 0, load_w: 800, battery_w: -800 }).success).toBe(true);
    expect(hubMsg.safeParse({ t: "tel", valid: true, soc: 150, grid: false, pv_w: 0, load_w: 800, battery_w: 0 }).success).toBe(false);
    expect(hubMsg.safeParse({ t: "cmd", id: "x" }).success).toBe(false);
  });
});

describe("tension de la batterie", () => {
  const base = () => defaultRuleSet();

  it("anciennes règles : réglages de tension ajoutés avec leur valeur par défaut", () => {
    const old = base() as any;
    delete old.standard.soc_source;
    delete old.standard.voltage_curve;
    const r = ruleSetSchema.parse(old);
    expect(r.standard.soc_source).toBe("auto");
    expect(r.standard.voltage_curve).toHaveLength(9);
  });

  it("courbe d'une batterie plomb 12 V acceptée, courbe qui descend ou hors 10-60 V refusée", () => {
    const rs = base();
    rs.standard.soc_source = "voltage";
    rs.standard.voltage_curve = [{ v: 11.8, soc: 0 }, { v: 12.7, soc: 100 }];
    expect(ruleSetSchema.safeParse(rs).success).toBe(true);
    rs.standard.voltage_curve = [{ v: 12.7, soc: 0 }, { v: 11.8, soc: 100 }];
    expect(ruleSetSchema.safeParse(rs).success).toBe(false);
    rs.standard.voltage_curve = [{ v: 9, soc: 0 }, { v: 12, soc: 100 }];
    expect(ruleSetSchema.safeParse(rs).success).toBe(false);
    rs.standard.voltage_curve = [{ v: 12, soc: 0 }];
    expect(ruleSetSchema.safeParse(rs).success).toBe(false);
  });

  it("règle du client sur la tension", () => {
    const rs = base();
    rs.custom = [
      {
        id: "pompe",
        name: "Pompe coupée sous 47 V",
        enabled: true,
        when: { type: "voltage_below", volts: 47 },
        if: [{ type: "grid", present: false }],
        then: [{ type: "off", devices: [3] }],
      },
    ];
    expect(ruleSetSchema.safeParse(rs).success).toBe(true);
    (rs.custom[0]!.if as any) = [{ type: "voltage_between", min: 50, max: 48 }];
    expect(ruleSetSchema.safeParse(rs).success).toBe(false);
    (rs.custom[0]!.when as any) = { type: "voltage_below", volts: 70 };
    expect(ruleSetSchema.safeParse(rs).success).toBe(false);
  });

  it("mesure du boîtier avec la tension", () => {
    expect(hubMsg.safeParse({ t: "tel", valid: true, soc: 40, soc_src: "voltage", battery_v: 25.4, grid: false, pv_w: 0, load_w: 300, battery_w: -300 }).success).toBe(true);
    expect(hubMsg.safeParse({ t: "tel", valid: true, soc: 40, battery_v: 500, grid: false, pv_w: 0, load_w: 300, battery_w: -300 }).success).toBe(false);
  });
});
