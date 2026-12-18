"use client";
import { useEffect, useState } from "react";
import { api, errorText, type Home } from "@/lib/api";

const ROLES = { owner: "Propriétaire", member: "Famille", installer: "Installateur" };

export default function Accueil() {
  const [homes, setHomes] = useState<Home[] | null>(null);
  const [name, setName] = useState("");
  const [err, setErr] = useState("");

  const load = () => api<{ homes: Home[] }>("/homes").then((r) => setHomes(r.homes)).catch((e) => setErr(errorText(e)));
  useEffect(() => {
    load();
  }, []);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    try {
      const r = await api<{ id: string }>("/homes", { body: { name } });
      location.href = `/maison/reglages/?id=${r.id}`;
    } catch (x) {
      setErr(errorText(x));
    }
  }

  return (
    <>
      <h1>Mes maisons</h1>
      {homes?.map((h) => (
        <a key={h.id} href={`/maison/?id=${h.id}`} style={{ textDecoration: "none", color: "inherit" }}>
          <div className="card row">
            <div>
              <b>{h.name}</b>
              <div className="muted">{ROLES[h.role]}</div>
            </div>
            <span className="tag">{h.hub_serial ? (h.hub_online ? "Boîtier en ligne" : "Boîtier hors ligne") : "Pas de boîtier"}</span>
          </div>
        </a>
      ))}
      {homes?.length === 0 && <p className="muted">Aucune maison pour l'instant.</p>}
      <form className="card inline" onSubmit={create}>
        <div>
          <label htmlFor="n">Ajouter une maison</label>
          <input id="n" required maxLength={80} placeholder="Ex. Maison Lomé" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <button>Ajouter</button>
      </form>
      {err && <p className="error">{err}</p>}
    </>
  );
}
