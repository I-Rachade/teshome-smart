"use client";
/* Connexion sans mot de passe : e-mail, puis code à 6 chiffres (envoi automatique au 6e chiffre). */
import { useEffect, useRef, useState } from "react";
import { Logo } from "@/components/AppShell";
import { Field } from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { haptic } from "@/lib/store";

/** Page où revenir après la connexion : seulement un chemin de ce site (jamais « //autre-site » ni une URL). */
function safeNext(): string {
  const n = new URLSearchParams(location.search).get("next") ?? "/";
  return /^\/(?![/\\])[\w\-./?=&%]*$/.test(n) ? n : "/";
}

export default function Connexion() {
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"email" | "code">("email");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [shake, setShake] = useState(false);
  const codeRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (step === "code") codeRef.current?.focus();
  }, [step]);

  async function sendCode(e?: React.FormEvent) {
    e?.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await api("/auth/code", { body: { email: email.trim() } });
      setCode("");
      setStep("code");
    } catch (x) {
      setErr(errorText(x));
    } finally {
      setBusy(false);
    }
  }

  async function verify(value: string) {
    setBusy(true);
    setErr("");
    try {
      await api("/auth/verify", { body: { email: email.trim(), code: value } });
      haptic();
      location.replace(safeNext());
    } catch (x) {
      setErr(errorText(x));
      setShake(true);
      haptic(30);
      setTimeout(() => setShake(false), 450);
      setCode("");
      setBusy(false);
      codeRef.current?.focus();
    }
  }

  function onCode(v: string) {
    const digits = v.replace(/\D/g, "").slice(0, 6);
    setCode(digits);
    if (digits.length === 6 && !busy) void verify(digits);
  }

  return (
    <div className="login">
      <Logo size={64} />
      {step === "email" ? (
        <form onSubmit={sendCode} style={{ display: "contents" }}>
          <h1>Smart Energy</h1>
          <p>Pilotez votre maison et votre énergie solaire, où que vous soyez. Pas de mot de passe : nous vous envoyons un code.</p>
          <Field label="Adresse e-mail">
            <input id="email" type="email" required autoComplete="email" inputMode="email" placeholder="vous@exemple.com" value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
          {err && <p className="form-error" role="alert">{err}</p>}
          <div className="spacer" />
          <button className="btn primary block" disabled={busy || !email.includes("@")}>
            {busy ? "Envoi…" : "Recevoir le code"}
          </button>
        </form>
      ) : (
        <>
          <h1>Code reçu ?</h1>
          <p>
            Saisissez le code à 6 chiffres envoyé à <b style={{ color: "var(--text)" }}>{email}</b>. Il reste valable 10 minutes.
          </p>
          <div className={`code-boxes ${shake ? "shake" : ""}`} onClick={() => codeRef.current?.focus()}>
            {Array.from({ length: 6 }, (_, i) => (
              <span key={i} className={i === code.length ? "cur" : ""}>
                {code[i] ?? ""}
              </span>
            ))}
            <input
              ref={codeRef}
              id="code"
              aria-label="Code à 6 chiffres"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={code}
              disabled={busy}
              onChange={(e) => onCode(e.target.value)}
            />
          </div>
          {err && <p className="form-error" role="alert">{err}</p>}
          <div className="spacer" />
          <button type="button" className="btn tinted block" disabled={busy} onClick={() => void sendCode()}>
            Renvoyer un code
          </button>
          <button type="button" className="text-btn" style={{ marginTop: 8 }} onClick={() => { setStep("email"); setErr(""); }}>
            Changer d'adresse
          </button>
        </>
      )}
    </div>
  );
}
