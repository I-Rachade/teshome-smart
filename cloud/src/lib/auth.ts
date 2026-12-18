/*
 * Connexion par e-mail + code à 6 chiffres, puis session.
 *  - le code est haché (HMAC avec un secret) et expire après 10 minutes, 5 essais au plus ;
 *  - la session est un jeton aléatoire de 256 bits ; la base ne garde que son empreinte SHA-256 ;
 *  - navigateur : cookie __Host-session (HttpOnly, Secure, SameSite=Strict) ;
 *    apps Capacitor : en-tête Authorization: Bearer.
 */
import type { Env } from "../env";
import { hmacSha256, newId, newToken, safeEqual, sha256, sixDigitCode } from "./crypto";
import { HttpError, type Ctx } from "./http";
import { rateLimit } from "./ratelimit";

export const SESSION_COOKIE = "__Host-session";
const CODE_TTL_MS = 10 * 60 * 1000;
const CODE_MAX_ATTEMPTS = 5;
export const SESSION_TTL_MS = 30 * 24 * 3600 * 1000;

export interface User {
  id: string;
  email: string;
  name: string | null;
}

export function normalizeEmail(e: string): string {
  return e.trim().toLowerCase();
}

async function codeHash(env: Env, email: string, code: string): Promise<string> {
  if (!env.OTP_PEPPER || env.OTP_PEPPER.length < 32) throw new HttpError(500, "server_misconfigured");
  return hmacSha256(env.OTP_PEPPER, `${email}|${code}`);
}

/** Crée un code de connexion et l'envoie. Répond pareil que l'adresse existe ou non. */
export async function requestCode(c: Ctx, emailRaw: string): Promise<void> {
  const email = normalizeEmail(emailRaw);
  await rateLimit(c.env, `code:ip:${c.ip}`, 20, 3600);
  await rateLimit(c.env, `code:email:${email}`, 5, 3600);
  const code = sixDigitCode();
  await c.env.DB.prepare(
    `INSERT INTO login_codes (email, code_hash, expires_at, attempts) VALUES (?1, ?2, ?3, 0)
     ON CONFLICT(email) DO UPDATE SET code_hash = ?2, expires_at = ?3, attempts = 0`,
  )
    .bind(email, await codeHash(c.env, email, code), Date.now() + CODE_TTL_MS)
    .run();
  await sendLoginCode(c.env, email, code);
}

async function sendLoginCode(env: Env, email: string, code: string): Promise<void> {
  if (env.DEV_LOG_CODES === "1") {
    console.log(`[dev] code de connexion pour ${email} : ${code}`);
    return;
  }
  if (!env.EMAIL) throw new HttpError(500, "email_not_configured");
  await env.EMAIL.send({
    from: env.MAIL_FROM,
    to: email,
    subject: `Votre code TES-HOME SMART : ${code}`,
    text: `Votre code de connexion TES-HOME SMART est ${code}.\nIl est valable 10 minutes.\n\nSi vous n'avez rien demandé, ignorez ce message.`,
  });
}

/** Vérifie le code ; crée le compte au premier passage. Renvoie un jeton de session. */
export async function verifyCode(c: Ctx, emailRaw: string, code: string): Promise<{ token: string; user: User }> {
  const email = normalizeEmail(emailRaw);
  await rateLimit(c.env, `verify:ip:${c.ip}`, 30, 3600);
  const row = await c.env.DB.prepare(
    "UPDATE login_codes SET attempts = attempts + 1 WHERE email = ? RETURNING code_hash, expires_at, attempts",
  )
    .bind(email)
    .first<{ code_hash: string; expires_at: number; attempts: number }>();
  const ok =
    row !== null &&
    row.expires_at > Date.now() &&
    row.attempts <= CODE_MAX_ATTEMPTS &&
    safeEqual(row.code_hash, await codeHash(c.env, email, code));
  if (!ok) {
    if (row && row.attempts >= CODE_MAX_ATTEMPTS) {
      await c.env.DB.prepare("DELETE FROM login_codes WHERE email = ?").bind(email).run();
    }
    throw new HttpError(401, "invalid_code");
  }
  await c.env.DB.prepare("DELETE FROM login_codes WHERE email = ?").bind(email).run();

  let user = await c.env.DB.prepare("SELECT id, email, name FROM users WHERE email = ? AND deleted_at IS NULL")
    .bind(email)
    .first<User>();
  if (!user) {
    const id = newId();
    await c.env.DB.prepare("INSERT INTO users (id, email, created_at) VALUES (?, ?, ?)").bind(id, email, Date.now()).run();
    user = { id, email, name: null };
  }
  const token = newToken();
  await c.env.DB.prepare(
    "INSERT INTO sessions (token_hash, user_id, created_at, expires_at, user_agent) VALUES (?, ?, ?, ?, ?)",
  )
    .bind(await sha256(token), user.id, Date.now(), Date.now() + SESSION_TTL_MS, (c.req.headers.get("user-agent") ?? "").slice(0, 200))
    .run();
  return { token, user };
}

function tokenFrom(req: Request): string | null {
  const auth = req.headers.get("authorization");
  if (auth?.startsWith("Bearer ")) return auth.slice(7).trim();
  const cookie = req.headers.get("cookie") ?? "";
  for (const part of cookie.split(";")) {
    const [k, ...v] = part.trim().split("=");
    if (k === SESSION_COOKIE) return v.join("=");
  }
  return null;
}

/** Renvoie l'utilisateur connecté, ou lève 401. */
export async function requireUser(c: Ctx): Promise<User> {
  const token = tokenFrom(c.req);
  if (!token || token.length > 100) throw new HttpError(401, "unauthenticated");
  const user = await c.env.DB.prepare(
    `SELECT u.id, u.email, u.name FROM sessions s JOIN users u ON u.id = s.user_id
     WHERE s.token_hash = ? AND s.expires_at > ? AND u.deleted_at IS NULL`,
  )
    .bind(await sha256(token), Date.now())
    .first<User>();
  if (!user) throw new HttpError(401, "unauthenticated");
  return user;
}

export async function logout(c: Ctx): Promise<void> {
  const token = tokenFrom(c.req);
  if (token) await c.env.DB.prepare("DELETE FROM sessions WHERE token_hash = ?").bind(await sha256(token)).run();
}

export function sessionCookie(token: string): string {
  return `${SESSION_COOKIE}=${token}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=${SESSION_TTL_MS / 1000}`;
}

export function clearSessionCookie(): string {
  return `${SESSION_COOKIE}=; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=0`;
}
