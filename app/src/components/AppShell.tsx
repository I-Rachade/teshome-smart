"use client";
/*
 * Cadre de l'application : largeur d'un téléphone, barre d'onglets en bas (comme ZEDEKA), maison choisie,
 * écran d'accueil quand le client n'a encore aucune maison.
 */
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api, errorText, type Home } from "@/lib/api";
import { refresh, setHomeId, useApi, useHomeId } from "@/lib/store";
import { Icon, type IconName } from "./Icon";
import { Field, toast, Toaster } from "./ui";

const TABS: { href: string; label: string; icon: IconName }[] = [
  { href: "/", label: "Accueil", icon: "home" },
  { href: "/appareils/", label: "Appareils", icon: "plug" },
  { href: "/regles/", label: "Règles", icon: "rules" },
  { href: "/alertes/", label: "Alertes", icon: "bell" },
  { href: "/reglages/", label: "Réglages", icon: "settings" },
];

const BARE = ["/connexion", "/hors-ligne", "/admin"];

/** Numéro et code lus dans le QR code du boîtier (gardés le temps de l'onglet, pour la connexion). */
export const CLAIM_KEY = "teshome.claim";

/** Maison choisie (et le rôle du client dans cette maison). */
export function useHome(): Home | null {
  const id = useHomeId();
  const { data } = useApi<{ homes: Home[] }>("/homes");
  return data?.homes.find((h) => h.id === id) ?? null;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname() ?? "/";
  const bare = BARE.some((p) => path.startsWith(p));
  useEffect(() => {
    const q = new URLSearchParams(location.search);
    const serial = q.get("serial");
    const code = q.get("code");
    if (serial && code) sessionStorage.setItem(CLAIM_KEY, JSON.stringify({ serial: serial.slice(0, 40), code: code.slice(0, 64) }));
  }, []);
  return (
    <>
      {bare ? children : <Shell path={path}>{children}</Shell>}
      <Toaster />
    </>
  );
}

function Shell({ path, children }: { path: string; children: React.ReactNode }) {
  const { data } = useApi<{ homes: Home[] }>("/homes");
  const homeId = useHomeId();
  const home = data?.homes.find((h) => h.id === homeId);
  const alerts = useApi<{ alerts: { read_at: number | null }[] }>(home ? `/homes/${home.id}/alerts` : null, 30_000);
  const unread = alerts.data?.alerts.filter((a) => !a.read_at).length ?? 0;

  // Maison choisie absente (première ouverture, maison supprimée) : on prend la première.
  useEffect(() => {
    if (data && !home && data.homes.length > 0) setHomeId(data.homes[0]!.id);
  }, [data, home]);

  const active = (href: string) => (href === "/" ? path === "/" : path.startsWith(href.slice(0, -1)));

  return (
    <div className="app">
      <main id="contenu" key={path} className="screen">
        {!data ? <Splash /> : data.homes.length === 0 ? <FirstHome /> : home ? children : <Splash />}
      </main>
      {data && data.homes.length > 0 && (
        <nav className="tabbar" aria-label="Navigation">
          {TABS.map((t) => (
            <Link key={t.href} href={t.href} className={`tab ${active(t.href) ? "active" : ""}`} aria-current={active(t.href) ? "page" : undefined}>
              <span className="tab-icon">
                <Icon name={t.icon} size={26} />
                {t.href === "/alertes/" && unread > 0 && <span className="badge">{unread > 9 ? "9+" : unread}</span>}
              </span>
              {t.label}
            </Link>
          ))}
        </nav>
      )}
    </div>
  );
}

function Splash() {
  return (
    <div className="splash">
      <Logo size={64} />
    </div>
  );
}

export function Logo({ size = 40 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-label="Smart Energy" role="img">
      <rect width="64" height="64" rx="15" fill="#0f6b3f" />
      <path d="M14 31 32 16l18 15v17a2 2 0 0 1-2 2H16a2 2 0 0 1-2-2z" fill="none" stroke="#fff" strokeWidth="4" strokeLinejoin="round" />
      <path d="M34 27l-7 11h6l-2 8 8-12h-6z" fill="#ffc531" />
    </svg>
  );
}

/** Premier écran d'un nouveau client : créer sa maison. */
function FirstHome() {
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  async function create(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await api<{ id: string }>("/homes", { body: { name } });
      setHomeId(r.id);
      await refresh("/homes");
      // QR code du boîtier scanné avant d'avoir une maison : on reprend directement sur la page du boîtier.
      location.href = sessionStorage.getItem(CLAIM_KEY) ? "/reglages/boitier/" : "/reglages/";
    } catch (x) {
      toast(errorText(x), "err");
      setBusy(false);
    }
  }
  return (
    <div className="welcome">
      <Logo size={72} />
      <h1>Bienvenue</h1>
      <p>Ajoutez votre maison, puis reliez le boîtier TES-HOME posé à côté de votre convertisseur.</p>
      <form onSubmit={create} className="welcome-form">
        <Field label="Nom de la maison">
          <input required maxLength={80} placeholder="Ex. Maison Lomé" value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <button className="btn primary block" disabled={busy || !name.trim()}>
          Continuer
        </button>
      </form>
    </div>
  );
}
