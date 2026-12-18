"use client";
import { useState } from "react";
import { api, errorText } from "@/lib/api";

export default function Connexion() {
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"email" | "code">("email");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  async function sendCode(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await api("/auth/code", { body: { email } });
      setStep("code");
    } catch (x) {
      setErr(errorText(x));
    } finally {
      setBusy(false);
    }
  }

  async function verify(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await api("/auth/verify", { body: { email, code } });
      location.href = "/";
    } catch (x) {
      setErr(errorText(x));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card" style={{ maxWidth: 420, margin: "40px auto" }}>
      <h1>Connexion</h1>
      {step === "email" ? (
        <form onSubmit={sendCode}>
          <label htmlFor="email">Votre adresse e-mail</label>
          <input id="email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} style={{ width: "100%" }} />
          <p className="muted">Nous vous envoyons un code à 6 chiffres. Pas de mot de passe à retenir.</p>
          <button disabled={busy}>Recevoir le code</button>
        </form>
      ) : (
        <form onSubmit={verify}>
          <p>Code envoyé à <b>{email}</b>.</p>
          <label htmlFor="code">Code à 6 chiffres</label>
          <input id="code" inputMode="numeric" pattern="\d{6}" maxLength={6} required autoComplete="one-time-code" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} />
          <div className="inline" style={{ marginTop: 12 }}>
            <button disabled={busy || code.length !== 6}>Se connecter</button>
            <button type="button" className="ghost" onClick={() => setStep("email")}>Changer d'adresse</button>
          </div>
        </form>
      )}
      {err && <p className="error">{err}</p>}
    </div>
  );
}
