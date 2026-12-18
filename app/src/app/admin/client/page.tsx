"use client";
import Link from "next/link";
import { AdminPage, fmtDate, Pill, useQueryId } from "@/components/AdminShell";
import { Skeleton } from "@/components/ui";
import { useApi } from "@/lib/store";

const ROLE: Record<string, string> = { owner: "Propriétaire", member: "Famille", installer: "Installateur" };

export default function Client() {
  const id = useQueryId();
  const { data, error } = useApi<{
    user: { id: string; email: string; name: string | null; created_at: number };
    homes: { id: string; name: string; role: string; expires_at: number | null; serial: string | null; online: number | null }[];
  }>(id ? `/admin/users/${id}` : null);
  if (error) return <AdminPage title="Client introuvable"><Link href="/admin/clients/">Retour à la recherche</Link></AdminPage>;
  if (!data) return <AdminPage title="Client"><Skeleton h={160} /></AdminPage>;
  return (
    <AdminPage title={data.user.email} sub={`${data.user.name ? data.user.name + " · " : ""}inscrit le ${fmtDate(data.user.created_at)}`}>
      <section className="card-block">
        <h2>Maisons</h2>
        <table className="table">
          <thead><tr><th>Maison</th><th>Rôle</th><th>Boîtier</th></tr></thead>
          <tbody>
            {data.homes.map((h) => (
              <tr key={h.id}>
                <td><Link href={`/admin/maison/?id=${h.id}`}>{h.name}</Link></td>
                <td>{ROLE[h.role] ?? h.role}{h.expires_at ? ` jusqu'au ${fmtDate(h.expires_at)}` : ""}</td>
                <td>{h.serial ? <Pill tone={h.online ? "ok" : "warn"}>{h.serial}</Pill> : "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </AdminPage>
  );
}
