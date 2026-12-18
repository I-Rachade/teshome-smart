import { requireHome } from "../lib/access";
import { audit } from "../lib/audit";
import { requireUser } from "../lib/auth";
import { body, HttpError, json, type Router } from "../lib/http";
import { callHub, hubOfHome } from "../lib/hubs";
import { defaultRuleSet, loadRuleSet, referencedDevices, ruleSetSchema, type RuleSet } from "../lib/rules";
import type { Env } from "../env";

async function save(env: Env, homeId: string, userId: string, rs: RuleSet): Promise<number> {
  const row = await env.DB.prepare(
    `UPDATE rule_sets SET version = version + 1, body = ?, updated_by = ?, updated_at = ? WHERE home_id = ? RETURNING version`,
  )
    .bind(JSON.stringify(rs), userId, Date.now(), homeId)
    .first<{ version: number }>();
  if (!row) throw new HttpError(404, "not_found");
  const serial = await hubOfHome(env, homeId);
  if (serial) await callHub(env, serial, "/rules", {});
  return row.version;
}

export function ruleRoutes(r: Router) {
  r.get("/api/homes/:homeId/rules", async (c) => {
    const user = await requireUser(c);
    await requireHome(c.env, user.id, c.params.homeId!, "view");
    const row = await c.env.DB.prepare("SELECT version, body, updated_at FROM rule_sets WHERE home_id = ?")
      .bind(c.params.homeId)
      .first<{ version: number; body: string; updated_at: number }>();
    if (!row) throw new HttpError(404, "not_found");
    return json({ version: row.version, rules: loadRuleSet(row.body), updated_at: row.updated_at, defaults: defaultRuleSet() });
  });

  r.put("/api/homes/:homeId/rules", async (c) => {
    const user = await requireUser(c);
    const homeId = c.params.homeId!;
    await requireHome(c.env, user.id, homeId, "editRules");
    const rs = await body(c, ruleSetSchema);
    // Les règles ne peuvent viser que des appareils de cette maison.
    const used = [...referencedDevices(rs)];
    if (used.length) {
      const { results } = await c.env.DB.prepare(
        `SELECT hub_device_id FROM devices WHERE home_id = ? AND hub_device_id IN (${used.map(() => "?").join(",")})`,
      )
        .bind(homeId, ...used)
        .all<{ hub_device_id: number }>();
      const known = new Set(results.map((d) => d.hub_device_id));
      const unknown = used.filter((d) => !known.has(d));
      if (unknown.length) throw new HttpError(400, "unknown_devices", unknown.join(","));
    }
    const version = await save(c.env, homeId, user.id, rs);
    await audit(c.env, user.id, homeId, "rules_updated", { version }, c.ip);
    return json({ ok: true, version });
  });

  r.post("/api/homes/:homeId/rules/reset", async (c) => {
    const user = await requireUser(c);
    const homeId = c.params.homeId!;
    await requireHome(c.env, user.id, homeId, "editRules");
    const version = await save(c.env, homeId, user.id, defaultRuleSet());
    await audit(c.env, user.id, homeId, "rules_reset", { version }, c.ip);
    return json({ ok: true, version });
  });
}
