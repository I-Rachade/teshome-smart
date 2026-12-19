"use client";
import Link from "next/link";
import { ALERT_TONE, AdminPage, fmtDate, Pill, Stat } from "@/components/AdminShell";
import { Icon } from "@/components/Icon";
import { Empty, Skeleton } from "@/components/ui";
import { ago } from "@/lib/energy";
import { useApi } from "@/lib/store";

type Stats = {
  users: { total: number; week: number | null };
  homes: { total: number };
  hubs: { total: number; claimed: number | null; online: number | null; revoked: number | null };
  outages: { id: string; name: string; soc: number | null; ts: number }[];
  silent_hubs: { serial: string; last_seen_at: number | null; home_id: string; name: string }[];
  alerts: { id: string; kind: string; message: string; created_at: number; home_id: string; name: string }[];
};


export default function AdminHome() {
  const { data: s } = useApi<Stats>("/admin/stats", 30_000);
  if (!s)
    return (
      <AdminPage title="Tableau de bord">
        <div className="stats">{[1, 2, 3, 4].map((i) => <Skeleton key={i} h={110} />)}</div>
      </AdminPage>
    );
  const online = s.hubs.online ?? 0;
  const claimed = s.hubs.claimed ?? 0;
  return (
    <AdminPage title="Tableau de bord" sub="Mis à jour toutes les 30 secondes">
      <div className="stats">
        <Stat label="Clients" value={s.users.total} hint={`+${s.users.week ?? 0} cette semaine`} />
        <Stat label="Maisons" value={s.homes.total} />
        <Stat label="Boîtiers en ligne" value={`${online} / ${claimed}`} hint={`${s.hubs.total} fabriqués · ${s.hubs.revoked ?? 0} bloqués`} tone={claimed && online < claimed ? "warn" : "ok"} />
        <Stat label="Coupures en cours" value={s.outages.length} tone={s.outages.length ? "bad" : "ok"} />
      </div>

      <div className="admin-cols">
        <section className="card-block">
          <h2>Coupures en cours</h2>
          {s.outages.length === 0 ? (
            <Empty icon="bolt" title="Aucune coupure" text="Toutes les maisons connectées ont le réseau." />
          ) : (
            <ul className="list">
              {s.outages.map((o) => (
                <li key={o.id}>
                  <Link href={`/admin/maison/?id=${o.id}`}>
                    <b>{o.name}</b>
                    <span className="muted">mesure {ago(o.ts)}</span>
                    <Pill tone={(o.soc ?? 0) < 25 ? "bad" : "warn"}>Batterie {o.soc ?? "?"} %</Pill>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="card-block">
          <h2>Boîtiers hors ligne</h2>
          {s.silent_hubs.length === 0 ? (
            <Empty icon="wifi" title="Tous en ligne" />
          ) : (
            <ul className="list">
              {s.silent_hubs.map((h) => (
                <li key={h.serial}>
                  <Link href={`/admin/maison/?id=${h.home_id}`}>
                    <b>{h.name}</b>
                    <span className="muted mono">{h.serial}</span>
                    <Pill tone="warn">{h.last_seen_at ? ago(h.last_seen_at) : "jamais vu"}</Pill>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="card-block">
        <h2>Dernières alertes</h2>
        {s.alerts.length === 0 ? (
          <Empty icon="bell" title="Aucune alerte" />
        ) : (
          <table className="table">
            <thead>
              <tr><th>Quand</th><th>Maison</th><th>Alerte</th></tr>
            </thead>
            <tbody>
              {s.alerts.map((a) => (
                <tr key={a.id}>
                  <td className="nowrap">{fmtDate(a.created_at)}</td>
                  <td><Link href={`/admin/maison/?id=${a.home_id}`}>{a.name}</Link></td>
                  <td><Pill tone={ALERT_TONE[a.kind] ?? "muted"}>{a.message}</Pill></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      <p className="admin-foot"><Icon name="shield" size={14} /> Back-office Smart Energy, séparé du back-office principal de TES-HOME. Chaque action est inscrite au journal.</p>
    </AdminPage>
  );
}
