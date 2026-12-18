"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AdminPage, fmtDate, Pill } from "@/components/AdminShell";
import { Icon } from "@/components/Icon";
import { Empty } from "@/components/ui";
import { api } from "@/lib/api";

type U = { id: string; email: string; name: string | null; created_at: number; homes: number };
type H = { id: string; name: string; created_at: number; serial: string | null; online: number | null; owner: string | null };

export default function Clients() {
  const [q, setQ] = useState("");
  const [users, setUsers] = useState<U[] | null>(null);
  const [homes, setHomes] = useState<H[] | null>(null);

  // Recherche au fil de la frappe, avec un petit délai.
  useEffect(() => {
    const t = setTimeout(async () => {
      const p = encodeURIComponent(q.trim());
      const [u, h] = await Promise.all([api<{ users: U[] }>(`/admin/users?q=${p}`), api<{ homes: H[] }>(`/admin/homes?q=${p}`)]);
      setUsers(u.users);
      setHomes(h.homes);
    }, 250);
    return () => clearTimeout(t);
  }, [q]);

  return (
    <AdminPage title="Clients et maisons" sub="Recherchez par e-mail, nom de maison ou numéro de boîtier.">
      <div className="search">
        <Icon name="users" size={18} />
        <input autoFocus type="search" placeholder="awa@exemple.com, Maison Lomé, TH-0001…" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <div className="admin-cols">
        <section className="card-block">
          <h2>Maisons {homes && <span className="count">{homes.length}</span>}</h2>
          {homes?.length === 0 && <Empty icon="house" title="Aucune maison" />}
          <ul className="list">
            {homes?.map((h) => (
              <li key={h.id}>
                <Link href={`/admin/maison/?id=${h.id}`}>
                  <b>{h.name}</b>
                  <span className="muted">{h.owner ?? "sans propriétaire"}</span>
                  {h.serial ? <Pill tone={h.online ? "ok" : "warn"}>{h.serial}</Pill> : <Pill tone="muted">sans boîtier</Pill>}
                </Link>
              </li>
            ))}
          </ul>
        </section>
        <section className="card-block">
          <h2>Clients {users && <span className="count">{users.length}</span>}</h2>
          {users?.length === 0 && <Empty icon="user" title="Aucun client" />}
          <ul className="list">
            {users?.map((u) => (
              <li key={u.id}>
                <Link href={`/admin/client/?id=${u.id}`}>
                  <b>{u.email}</b>
                  <span className="muted">inscrit le {fmtDate(u.created_at).slice(0, 8)}</span>
                  <Pill tone="muted">{u.homes} maison{u.homes > 1 ? "s" : ""}</Pill>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </AdminPage>
  );
}
