"use client";

export function HomeNav({ id, current }: { id: string; current: "tableau" | "regles" | "reglages" }) {
  const items = [
    ["tableau", "Tableau de bord", `/maison/?id=${id}`],
    ["regles", "Règles", `/maison/regles/?id=${id}`],
    ["reglages", "Appareils et boîtier", `/maison/reglages/?id=${id}`],
  ] as const;
  return (
    <nav className="nav">
      {items.map(([k, label, href]) => (
        <a key={k} href={href} className={`btn ${k === current ? "" : "ghost"}`}>
          {label}
        </a>
      ))}
    </nav>
  );
}
