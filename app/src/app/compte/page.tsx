"use client";
import { useEffect, useState } from "react";
import { api, errorText } from "@/lib/api";

export default function Compte() {
  const [email, setEmail] = useState("");
  const [err, setErr] = useState("");
  useEffect(() => {
    api<{ user: { email: string } }>("/me").then((r) => setEmail(r.user.email)).catch((e) => setErr(errorText(e)));
  }, []);

  async function logout() {
    await api("/auth/logout", { body: {} });
    location.href = "/connexion/";
  }

  async function remove() {
    if (prompt("Supprimer votre compte ? Les maisons dont vous êtes le seul propriétaire et leur historique seront effacés. Tapez SUPPRIMER pour confirmer.") !== "SUPPRIMER") return;
    try {
      await api("/me", { method: "DELETE" });
      location.href = "/connexion/";
    } catch (e) {
      setErr(errorText(e));
    }
  }

  return (
    <>
      <h1>Mon compte</h1>
      <div className="card">
        <p>Connecté avec <b>{email}</b></p>
        <button className="ghost" onClick={logout}>Se déconnecter</button>
      </div>
      <div className="card">
        <h2>Supprimer mon compte</h2>
        <p className="muted">Vos accès, vos sessions et les maisons dont vous êtes le seul propriétaire sont supprimés.</p>
        <button className="danger" onClick={remove}>Supprimer mon compte</button>
      </div>
      {err && <p className="error">{err}</p>}
    </>
  );
}
