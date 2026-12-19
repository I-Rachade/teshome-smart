"use client";
import Link from "next/link";
import { useState } from "react";
import { ALERT_TONE, AdminPage, fmtDate, Pill, Stat, useQueryId } from "@/components/AdminShell";
import { Field, Segmented, Skeleton, toast } from "@/components/ui";
import { api, errorText, PRIORITIES } from "@/lib/api";
import { ago } from "@/lib/energy";
import { refresh, useApi } from "@/lib/store";

type Fiche = {
  home: { id: string; name: string; timezone: string; battery_wh: number | null; created_at: number };
  members: { id: string; email: string; name: string | null; role: string; expires_at: number | null }[];
  hub: { serial: string; firmware: string | null; online: number; last_seen_at: number | null; revoked_at: number | null } | null;
  devices: { id: string; name: string; kind: string; model: string | null; priority: number; surplus_load: number; is_on: number | null; reachable: number }[];
  latest: { ts: number; soc: number | null; grid: number | null; pv_w: number | null; load_w: number | null; battery_w: number | null } | null;
  alerts: { id: string; kind: string; message: string; created_at: number; read_at: number | null }[];
  audit: { ts: number; action: string; detail: string | null; actor: string }[];
  rules: { version: number; updated_at: number } | null;
};

const ROLE: Record<string, string> = { owner: "Propriétaire", member: "Famille", installer: "Installateur" };
const w = (v: number | null | undefined) => (v == null ? "–" : Math.abs(v) >= 1000 ? `${(v / 1000).toFixed(1).replace(".", ",")} kW` : `${v} W`);

export default function Maison() {
  const id = useQueryId();
  const path = id ? `/admin/homes/${id}` : null;
  const { data: f, error } = useApi<Fiche>(path, 15_000);
  const [email, setEmail] = useState("");
  const [days, setDays] = useState(7);
  const [busy, setBusy] = useState(false);

  if (error) return <AdminPage title="Maison introuvable"><Link href="/admin/clients/">Retour à la recherche</Link></AdminPage>;
  if (!f || !path) return <AdminPage title="Maison"><Skeleton h={200} /></AdminPage>;

  async function addInstaller(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await api(`${path}/installers`, { body: { email, days } });
      setEmail("");
      await refresh(path!);
      toast(`Accès installateur donné pour ${days} jours.`);
    } catch (x) {
      toast(errorText(x), "err");
    } finally {
      setBusy(false);
    }
  }
  async function removeInstaller(userId: string) {
    try {
      await api(`${path}/installers/${userId}`, { method: "DELETE" });
      await refresh(path!);
      toast("Accès retiré.");
    } catch (x) {
      toast(errorText(x), "err");
    }
  }

  const l = f.latest;
  const live = l && Date.now() - l.ts < 15 * 60_000;
  return (
    <AdminPage
      title={f.home.name}
      sub={`Créée le ${fmtDate(f.home.created_at)} · ${f.home.timezone}${f.home.battery_wh ? ` · batterie ${(f.home.battery_wh / 1000).toLocaleString("fr-FR")} kWh` : ""}`}
    >
      <div className="stats">
        <Stat label="Réseau" value={!l ? "–" : l.grid ? "Présent" : "Coupé"} tone={!l ? undefined : l.grid ? "ok" : "bad"} hint={l ? `mesure ${ago(l.ts)}` : "aucune mesure"} />
        <Stat label="Batterie" value={l?.soc != null ? `${l.soc} %` : "–"} tone={l?.soc != null && l.soc < 25 ? "bad" : undefined} hint={live ? "en direct" : undefined} />
        <Stat label="Solaire / maison" value={`${w(l?.pv_w)} / ${w(l?.load_w)}`} />
        <Stat
          label="Boîtier"
          value={f.hub ? f.hub.serial : "Aucun"}
          tone={!f.hub ? undefined : f.hub.revoked_at ? "bad" : f.hub.online ? "ok" : "warn"}
          hint={!f.hub ? undefined : f.hub.revoked_at ? "bloqué" : `${f.hub.online ? "en ligne" : "hors ligne"} · firmware ${f.hub.firmware ?? "?"}`}
        />
      </div>

      <div className="admin-cols">
        <section className="card-block">
          <h2>Personnes</h2>
          <table className="table">
            <tbody>
              {f.members.map((m) => (
                <tr key={m.id}>
                  <td><Link href={`/admin/client/?id=${m.id}`}>{m.email}</Link></td>
                  <td>
                    {ROLE[m.role] ?? m.role}
                    {m.expires_at && <span className="muted"> · jusqu'au {fmtDate(m.expires_at)}</span>}
                  </td>
                  <td className="right">
                    {m.role === "installer" && (
                      <button className="btn small danger" onClick={() => void removeInstaller(m.id)}>Retirer</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <form className="inline-form" onSubmit={addInstaller}>
            <h3>Donner un accès installateur</h3>
            <Field label="E-mail du technicien">
              <input type="email" required placeholder="technicien@exemple.com" value={email} onChange={(e) => setEmail(e.target.value)} />
            </Field>
            <Segmented value={days} onChange={setDays} options={[1, 7, 30].map((d) => ({ value: d, label: `${d} jour${d > 1 ? "s" : ""}` }))} />
            <button className="btn primary" disabled={busy || !email.includes("@")}>Donner l'accès</button>
            <p className="muted small">Il peut régler les appareils et les règles, jamais gérer les personnes. L'accès s'arrête tout seul.</p>
          </form>
        </section>

        <section className="card-block">
          <h2>Appareils <span className="count">{f.devices.length}</span></h2>
          <table className="table">
            <thead><tr><th>Nom</th><th>Priorité</th><th>État</th></tr></thead>
            <tbody>
              {f.devices.map((d) => (
                <tr key={d.id}>
                  <td>{d.name}<div className="muted small">{d.kind === "zigbee" ? "Zigbee" : "Tuya WiFi"}{d.model ? ` · ${d.model}` : ""}</div></td>
                  <td>{PRIORITIES[d.priority]}{d.surplus_load ? " · surplus" : ""}</td>
                  <td>{!d.reachable ? <Pill tone="warn">injoignable</Pill> : d.is_on ? <Pill tone="ok">allumé</Pill> : <Pill tone="muted">éteint</Pill>}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted small">Règles : version {f.rules?.version ?? "–"}{f.rules ? `, modifiées le ${fmtDate(f.rules.updated_at)}` : ""}.</p>
        </section>
      </div>

      <div className="admin-cols">
        <section className="card-block">
          <h2>Alertes</h2>
          <table className="table">
            <tbody>
              {f.alerts.map((a) => (
                <tr key={a.id}>
                  <td className="nowrap">{fmtDate(a.created_at)}</td>
                  <td><Pill tone={ALERT_TONE[a.kind] ?? "muted"}>{a.message}</Pill></td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <section className="card-block">
          <h2>Journal</h2>
          <table className="table">
            <tbody>
              {f.audit.map((a, i) => (
                <tr key={i}>
                  <td className="nowrap">{fmtDate(a.ts)}</td>
                  <td>{a.actor.replace(/^admin:/, "équipe · ")}</td>
                  <td className="mono small">{a.action}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
    </AdminPage>
  );
}
