"use client";
/* Briques d'interface façon app native : grand titre, listes groupées, feuilles, interrupteurs, toasts. */
import Link from "next/link";
import { useEffect, useState, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import { Icon, type IconName } from "./Icon";

// --- En-tête : grand titre qui laisse place à une barre compacte et floue quand on fait défiler ---

export function Page({
  title,
  back,
  action,
  children,
}: {
  title: React.ReactNode;
  back?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
}) {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 40);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);
  return (
    <div className="page">
      <header className={`topbar ${scrolled ? "scrolled" : ""}`}>
        <div className="topbar-side">
          {back && (
            <Link href={back} className="icon-btn" aria-label="Retour">
              <Icon name="back" />
            </Link>
          )}
        </div>
        <div className="topbar-title">{title}</div>
        <div className="topbar-side right">{action}</div>
      </header>
      <h1 className="large-title">{title}</h1>
      <div className="page-body">{children}</div>
    </div>
  );
}

// --- Listes groupées ---

export function Section({ title, footer, children }: { title?: React.ReactNode; footer?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="section">
      {title && <h2 className="section-title">{title}</h2>}
      <div className="group">{children}</div>
      {footer && <p className="section-footer">{footer}</p>}
    </section>
  );
}

export function Row({
  icon,
  tint,
  title,
  subtitle,
  right,
  onClick,
  href,
  chevron,
  danger,
}: {
  icon?: IconName;
  tint?: string;
  title: React.ReactNode;
  subtitle?: React.ReactNode;
  right?: React.ReactNode;
  onClick?: () => void;
  href?: string;
  chevron?: boolean;
  danger?: boolean;
}) {
  const body = (
    <>
      {icon && (
        <span className="row-icon" style={tint ? { background: tint } : undefined}>
          <Icon name={icon} size={20} />
        </span>
      )}
      <span className="row-text">
        <span className={`row-title ${danger ? "danger-text" : ""}`}>{title}</span>
        {subtitle && <span className="row-sub">{subtitle}</span>}
      </span>
      {right}
      {(chevron || href) && <Icon name="chevron" size={18} className="row-chevron" />}
    </>
  );
  if (href)
    return (
      <Link href={href} className="row tappable">
        {body}
      </Link>
    );
  if (onClick)
    return (
      <button type="button" className="row tappable" onClick={onClick}>
        {body}
      </button>
    );
  return <div className="row">{body}</div>;
}

// --- Interrupteur iOS ---

export function Switch({ on, onChange, disabled, label }: { on: boolean; onChange: (v: boolean) => void; disabled?: boolean; label: string }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={label}
      disabled={disabled}
      className={`switch ${on ? "on" : ""}`}
      onClick={(e) => {
        e.stopPropagation();
        onChange(!on);
      }}
    >
      <span className="knob" />
    </button>
  );
}

// --- Contrôle segmenté ---

export function Segmented<T extends string | number>({ value, options, onChange }: { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="segmented" role="tablist">
      {options.map((o) => (
        <button key={String(o.value)} type="button" role="tab" aria-selected={o.value === value} className={o.value === value ? "active" : ""} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

// --- Feuille qui monte du bas ---

export function Sheet({ open, onClose, title, children }: { open: boolean; onClose: () => void; title?: string; children: React.ReactNode }) {
  useEffect(() => {
    if (!open) return;
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    document.body.classList.add("no-scroll");
    return () => {
      window.removeEventListener("keydown", esc);
      document.body.classList.remove("no-scroll");
    };
  }, [open, onClose]);
  if (!open) return null;
  // Rendue dans <body> : un parent animé (transform) ne doit pas changer sa position fixe.
  return createPortal(
    <div className="sheet-wrap">
      <button type="button" className="sheet-backdrop" aria-label="Fermer" onClick={onClose} />
      <div className="sheet" role="dialog" aria-modal="true" aria-label={title}>
        <span className="grabber" aria-hidden="true" />
        {title && (
          <div className="sheet-head">
            <span className="sheet-title">{title}</span>
            <button type="button" className="icon-btn soft" aria-label="Fermer" onClick={onClose}>
              <Icon name="close" size={20} />
            </button>
          </div>
        )}
        <div className="sheet-body">{children}</div>
      </div>
    </div>,
    document.body,
  );
}

// --- Toasts ---

type ToastT = { id: number; text: string; kind: "ok" | "err" };
let toasts: ToastT[] = [];
const tl = new Set<() => void>();
let nextId = 1;

export function toast(text: string, kind: "ok" | "err" = "ok") {
  const t = { id: nextId++, text, kind };
  toasts = [...toasts, t];
  tl.forEach((l) => l());
  setTimeout(() => {
    toasts = toasts.filter((x) => x.id !== t.id);
    tl.forEach((l) => l());
  }, 3200);
}

export function Toaster() {
  const list = useSyncExternalStore(
    (l) => {
      tl.add(l);
      return () => tl.delete(l);
    },
    () => toasts,
    () => toasts,
  );
  return (
    <div className="toaster" aria-live="polite">
      {list.map((t) => (
        <div key={t.id} className={`toast ${t.kind}`}>
          <Icon name={t.kind === "ok" ? "check" : "close"} size={18} />
          {t.text}
        </div>
      ))}
    </div>
  );
}

// --- Chargement ---

export function Skeleton({ h = 60, r = 14 }: { h?: number; r?: number }) {
  return <div className="skeleton" style={{ height: h, borderRadius: r }} />;
}

export function Empty({ icon, title, text, children }: { icon: IconName; title: string; text?: string; children?: React.ReactNode }) {
  return (
    <div className="empty">
      <span className="empty-icon">
        <Icon name={icon} size={30} />
      </span>
      <b>{title}</b>
      {text && <p>{text}</p>}
      {children}
    </div>
  );
}

export function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}
