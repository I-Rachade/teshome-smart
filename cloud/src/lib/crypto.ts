/*
 * Outils cryptographiques (Web Crypto, disponible dans les Workers).
 */
const enc = new TextEncoder();

export function randomBytes(n: number): Uint8Array {
  const b = new Uint8Array(n);
  crypto.getRandomValues(b);
  return b;
}

export function b64url(bytes: Uint8Array): string {
  let s = "";
  for (const x of bytes) s += String.fromCharCode(x);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function fromB64(s: string): Uint8Array {
  const norm = s.replace(/-/g, "+").replace(/_/g, "/");
  const pad = norm.length % 4 === 0 ? "" : "=".repeat(4 - (norm.length % 4));
  const bin = atob(norm + pad);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function hex(buf: ArrayBuffer): string {
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

/** Identifiant aléatoire de 128 bits, utilisable dans une URL. */
export function newId(): string {
  return b64url(randomBytes(16));
}

/** Jeton de session : 256 bits aléatoires. */
export function newToken(): string {
  return b64url(randomBytes(32));
}

/** Code à 6 chiffres sans biais (tirage avec rejet). */
export function sixDigitCode(): string {
  const limit = Math.floor(0xffffffff / 1_000_000) * 1_000_000;
  for (;;) {
    const v = new Uint32Array(1);
    crypto.getRandomValues(v);
    if (v[0]! < limit) return String(v[0]! % 1_000_000).padStart(6, "0");
  }
}

export async function sha256(s: string): Promise<string> {
  return hex(await crypto.subtle.digest("SHA-256", enc.encode(s)));
}

export async function hmacSha256(key: string, msg: string): Promise<string> {
  const k = await crypto.subtle.importKey("raw", enc.encode(key), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", k, enc.encode(msg)));
}

/** Comparaison en temps constant de deux chaînes (évite de deviner un code caractère par caractère). */
export function safeEqual(a: string, b: string): boolean {
  const x = enc.encode(a);
  const y = enc.encode(b);
  let diff = x.length ^ y.length;
  const n = Math.max(x.length, y.length);
  for (let i = 0; i < n; i++) diff |= (x[i] ?? 0) ^ (y[i] ?? 0);
  return diff === 0;
}

/** Importe la clé publique d'un boîtier (SPKI DER en base64, ECDSA P-256). */
export async function importHubKey(spkiB64: string): Promise<CryptoKey> {
  return crypto.subtle.importKey("spki", fromB64(spkiB64), { name: "ECDSA", namedCurve: "P-256" }, false, ["verify"]);
}

/**
 * Convertit une signature ECDSA au format DER (celui de mbedTLS dans l'ESP32) vers le format brut r||s
 * que demande Web Crypto. Accepte aussi une signature déjà brute (64 octets).
 */
export function derToRawSig(sig: Uint8Array): Uint8Array {
  if (sig.length === 64) return sig;
  let p = 0;
  const fail = () => {
    throw new Error("bad_der");
  };
  if (sig[p++] !== 0x30) fail();
  let seqLen = sig[p++]!;
  if (seqLen & 0x80) {
    const nb = seqLen & 0x7f;
    if (nb !== 1) fail();
    seqLen = sig[p++]!;
  }
  if (p + seqLen !== sig.length) fail();
  const readInt = (): Uint8Array => {
    if (sig[p++] !== 0x02) fail();
    const len = sig[p++]!;
    if (len === 0 || len > 33 || p + len > sig.length) fail();
    let v = sig.slice(p, p + len);
    p += len;
    while (v.length > 32 && v[0] === 0) v = v.slice(1);
    if (v.length > 32) fail();
    const out = new Uint8Array(32);
    out.set(v, 32 - v.length);
    return out;
  };
  const r = readInt();
  const s = readInt();
  if (p !== sig.length) fail();
  const raw = new Uint8Array(64);
  raw.set(r, 0);
  raw.set(s, 32);
  return raw;
}

export async function verifyHubSignature(key: CryptoKey, message: string, sigB64: string): Promise<boolean> {
  try {
    const raw = derToRawSig(fromB64(sigB64));
    return await crypto.subtle.verify({ name: "ECDSA", hash: "SHA-256" }, key, raw, enc.encode(message));
  } catch {
    return false;
  }
}
