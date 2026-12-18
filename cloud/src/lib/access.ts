/*
 * Contrôle d'accès aux maisons : chaque requête vérifie le rôle de l'utilisateur dans CETTE maison.
 * Une maison d'un autre client répond 404 (on ne révèle même pas qu'elle existe).
 */
import type { Env } from "../env";
import { HttpError } from "./http";

export type Role = "owner" | "member" | "installer";

/** Ce que chaque rôle peut faire. */
export const CAN = {
  view: ["owner", "member", "installer"],
  command: ["owner", "member", "installer"],
  editRules: ["owner", "installer"],
  editDevices: ["owner", "installer"],
  manageHub: ["owner", "installer"],
  manageMembers: ["owner"],
  deleteHome: ["owner"],
} as const satisfies Record<string, readonly Role[]>;

export type Permission = keyof typeof CAN;

export async function roleIn(env: Env, userId: string, homeId: string): Promise<Role | null> {
  const row = await env.DB.prepare(
    `SELECT role FROM home_members WHERE home_id = ? AND user_id = ? AND (expires_at IS NULL OR expires_at > ?)`,
  )
    .bind(homeId, userId, Date.now())
    .first<{ role: Role }>();
  return row?.role ?? null;
}

export async function requireHome(env: Env, userId: string, homeId: string, perm: Permission): Promise<Role> {
  const role = await roleIn(env, userId, homeId);
  if (!role) throw new HttpError(404, "not_found");
  if (!(CAN[perm] as readonly Role[]).includes(role)) throw new HttpError(403, "forbidden");
  return role;
}
