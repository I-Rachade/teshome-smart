"use client";
/*
 * Cadre du back-office SMART (cloud.tes-home.com/admin), séparé du back-office principal de TES-HOME.
 * Barre latérale sur ordinateur, onglets en haut sur téléphone. Accès : Cloudflare Access uniquement.
 */
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { useApi } from "@/lib/store";
import { ApiError } from "@/lib/api";
import { Icon, type IconName } from "./Icon";
import { Logo } from "./AppShell";

const NAV: { href: string; label: string; icon: IconName }[] = [
  { href: "/admin/", label: "Tableau de bord", icon: "grid" },
  { href: "/admin/clients/", label: "Clients et maisons", icon: "users" },
  { href: "/admin/boitiers/", label: "Boîtiers", icon: "box" },
  { href: "/admin/journal/", label: "Journal", icon: "clock" },
];

export function AdminShell({ children }: { children: React.ReactNode }) {
  const path = usePathname() ?? "/admin/";
  const me = useApi<{ email: string }>("/admin/me");
  const denied = me.error instanceof ApiError && me.error.status === 403;
  const active = (href: string) =>
    href === "/admin/" ? path === "/admin/" || path === "/admin" : path.startsWith(href) || (href === "/admin/clients/" && /\/admin\/(client|maison)\//.test(path));

  if (denied)
    return (
      <div className="offline">
        <div>
          <Logo size={56} />
          <h1>Accès réservé</h1>
          <p>Ce back-office est réservé à l'équipe Smart Energy.</p>
        </div>
      </div>
    );

  return (
    <div className="admin">
      <aside className="admin-side">
        <div className="admin-brand">
          <Logo size={32} />
          <span>
            <b>Smart Energy</b>
            <small>Back-office</small>
          </span>
        </div>
        <nav aria-label="Back-office">
          {NAV.map((n) => (
            <Link key={n.href} href={n.href} className={`admin-link ${active(n.href) ? "active" : ""}`} aria-current={active(n.href) ? "page" : undefined}>
              <Icon name={n.icon} size={20} />
              {n.label}
            </Link>
          ))}
        </nav>
        <div className="admin-me">
          <Icon name="shield" size={16} />
          {me.data?.email ?? "…"}
        </div>
      </aside>
      <main className="admin-main">{me.data ? children : <div className="splash"><Logo size={48} /></div>}</main>
    </div>
  );
}

export function AdminPage({ title, sub, action, children }: { title: React.ReactNode; sub?: React.ReactNode; action?: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="admin-page">
      <header className="admin-head">
        <div>
          <h1>{title}</h1>
          {sub && <p>{sub}</p>}
        </div>
        {action}
      </header>
      {children}
    </div>
  );
}

export function Stat({ label, value, hint, tone }: { label: string; value: React.ReactNode; hint?: React.ReactNode; tone?: "ok" | "warn" | "bad" }) {
  return (
    <div className={`stat ${tone ?? ""}`}>
      <span className="stat-label">{label}</span>
      <span className="stat-value">{value}</span>
      {hint && <span className="stat-hint">{hint}</span>}
    </div>
  );
}

export function Pill({ tone, children }: { tone: "ok" | "warn" | "bad" | "muted"; children: React.ReactNode }) {
  return <span className={`pill ${tone}`}>{children}</span>;
}

export const fmtDate = (ts?: number | null) =>
  ts ? new Date(ts).toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", year: "2-digit", hour: "2-digit", minute: "2-digit" }) : "–";

/** Paramètre ?id= de la page (l'export statique n'a pas de routes dynamiques). */
export function useQueryId(): string | null {
  const [id, setId] = useState<string | null>(null);
  useEffect(() => setId(new URLSearchParams(window.location.search).get("id")), []);
  return id;
}

export const ALERT_TONE: Record<string, "ok" | "warn" | "bad" | "muted"> = {
  grid_lost: "bad",
  low_battery: "bad",
  hub_offline: "warn",
  grid_back: "ok",
  hub_online: "ok",
  rule: "muted",
};
