"use client";
import Link from "next/link";
import { useState } from "react";
import { AdminPage, fmtDate } from "@/components/AdminShell";
import { Icon } from "@/components/Icon";
import { Skeleton } from "@/components/ui";
import { useApi } from "@/lib/store";

type Entry = { ts: number; action: string; detail: string | null; home_id: string | null; home: string | null; actor: string };

export default function Journal() {
  const { data } = useApi<{ audit: Entry[] }>("/admin/audit", 30_000);
  const [team, setTeam] = useState(false);
  const list = (data?.audit ?? []).filter((a) => !team || a.actor.startsWith("admin:"));
  return (
    <AdminPage
      title="Journal"
      sub="Les 200 dernières actions : clients, installateurs et équipe Smart Energy."
      action={
        <label className="check">
          <input type="checkbox" checked={team} onChange={(e) => setTeam(e.target.checked)} /> Équipe seulement
        </label>
      }
    >
      <section className="card-block">
        {!data ? (
          <Skeleton h={240} />
        ) : (
          <table className="table">
            <thead><tr><th>Quand</th><th>Qui</th><th>Action</th><th>Maison</th><th>Détail</th></tr></thead>
            <tbody>
              {list.map((a, i) => (
                <tr key={i}>
                  <td className="nowrap">{fmtDate(a.ts)}</td>
                  <td>{a.actor.startsWith("admin:") ? <><Icon name="shield" size={13} /> {a.actor.slice(6)}</> : a.actor}</td>
                  <td className="mono small">{a.action}</td>
                  <td>{a.home_id ? <Link href={`/admin/maison/?id=${a.home_id}`}>{a.home ?? "?"}</Link> : "–"}</td>
                  <td className="mono small detail">{a.detail ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </AdminPage>
  );
}
