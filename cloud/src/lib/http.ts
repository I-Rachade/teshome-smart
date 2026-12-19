/*
 * Petit routeur et réponses JSON. Pas de framework : moins de dépendances, moins de surface d'attaque.
 */
import { z } from "zod";
import type { Env } from "../env";

export class HttpError extends Error {
  constructor(
    public status: number,
    public code: string,
    message?: string,
  ) {
    super(message ?? code);
  }
}

export interface Ctx {
  req: Request;
  env: Env;
  exec: ExecutionContext;
  url: URL;
  params: Record<string, string>;
  ip: string;
}

type Handler = (c: Ctx) => Promise<Response> | Response;

interface Route {
  method: string;
  parts: string[];
  handler: Handler;
}

export class Router {
  private routes: Route[] = [];

  on(method: string, path: string, handler: Handler): this {
    this.routes.push({ method, parts: path.split("/").filter(Boolean), handler });
    return this;
  }
  get(p: string, h: Handler) {
    return this.on("GET", p, h);
  }
  post(p: string, h: Handler) {
    return this.on("POST", p, h);
  }
  put(p: string, h: Handler) {
    return this.on("PUT", p, h);
  }
  patch(p: string, h: Handler) {
    return this.on("PATCH", p, h);
  }
  delete(p: string, h: Handler) {
    return this.on("DELETE", p, h);
  }

  match(method: string, pathname: string): { handler: Handler; params: Record<string, string> } | null {
    const parts = pathname.split("/").filter(Boolean);
    let pathMatched = false;
    for (const r of this.routes) {
      if (r.parts.length !== parts.length) continue;
      const params: Record<string, string> = {};
      let ok = true;
      for (let i = 0; i < parts.length; i++) {
        const rp = r.parts[i]!;
        const pp = parts[i]!;
        if (rp.startsWith(":")) {
          // Les paramètres d'URL sont des identifiants : on refuse tout ce qui n'en a pas la forme.
          if (!/^[A-Za-z0-9_-]{1,64}$/.test(pp)) {
            ok = false;
            break;
          }
          params[rp.slice(1)] = pp;
        } else if (rp !== pp) {
          ok = false;
          break;
        }
      }
      if (!ok) continue;
      pathMatched = true;
      if (r.method === method) return { handler: r.handler, params };
    }
    if (pathMatched) throw new HttpError(405, "method_not_allowed");
    return null;
  }
}

export function json(data: unknown, status = 200, headers: HeadersInit = {}): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", ...headers },
  });
}

const MAX_BODY = 64 * 1024;

/** Lit et valide le corps JSON d'une requête. Refuse les corps trop gros ou qui ne sont pas du JSON. */
export async function body<T extends z.ZodType>(c: Ctx, schema: T): Promise<z.infer<T>> {
  const type = c.req.headers.get("content-type") ?? "";
  if (!type.toLowerCase().startsWith("application/json")) throw new HttpError(415, "json_required");
  const len = Number(c.req.headers.get("content-length") ?? "0");
  if (len > MAX_BODY) throw new HttpError(413, "body_too_large");
  const text = await c.req.text();
  if (text.length > MAX_BODY) throw new HttpError(413, "body_too_large");
  let raw: unknown;
  try {
    raw = JSON.parse(text);
  } catch {
    throw new HttpError(400, "invalid_json");
  }
  const parsed = schema.safeParse(raw);
  if (!parsed.success) {
    throw new HttpError(400, "invalid_body", parsed.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join("; "));
  }
  return parsed.data;
}

/** En-têtes de sécurité ajoutés à toutes les réponses de l'API. */
export function withSecurityHeaders(res: Response): Response {
  const r = new Response(res.body, res);
  r.headers.set("x-content-type-options", "nosniff");
  r.headers.set("referrer-policy", "no-referrer");
  r.headers.set("cache-control", "no-store");
  r.headers.set("x-frame-options", "DENY");
  r.headers.set("strict-transport-security", "max-age=63072000; includeSubDomains");
  return r;
}
