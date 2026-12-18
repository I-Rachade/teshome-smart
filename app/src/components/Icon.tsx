/* Icônes au trait (24 × 24), dessinées à la main : aucune police d'icônes à télécharger. */
const PATHS = {
  home: "M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z",
  plug: "M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4",
  rules: "M4 6h10M4 12h6M4 18h10M17 4l3 3-3 3M14 15l3 3 3-3M17 10v8",
  bell: "M6 16V11a6 6 0 1 1 12 0v5l2 2H4zM10 20a2 2 0 0 0 4 0",
  settings: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 13a7.5 7.5 0 0 0 0-2l2-1.5-2-3.5-2.4 1a7.5 7.5 0 0 0-1.7-1L15 3.5h-4L10.7 6a7.5 7.5 0 0 0-1.7 1l-2.4-1-2 3.5 2 1.5a7.5 7.5 0 0 0 0 2l-2 1.5 2 3.5 2.4-1a7.5 7.5 0 0 0 1.7 1l.3 2.5h4l.3-2.5a7.5 7.5 0 0 0 1.7-1l2.4 1 2-3.5z",
  bolt: "M13 2 4 14h7l-1 8 9-12h-7z",
  sun: "M12 17a5 5 0 1 0 0-10 5 5 0 0 0 0 10zM12 1v2M12 21v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M1 12h2M21 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4",
  house: "M3 10.5 12 3l9 7.5M5 9v11h14V9",
  battery: "M3 7h15v10H3zM21 10v4M6 10v4",
  grid: "M12 2v4M7 6h10l-2 6H9zM9 12l-3 10M15 12l3 10M8 17h8",
  chevron: "M9 6l6 6-6 6",
  down: "M6 9l6 6 6-6",
  plus: "M12 5v14M5 12h14",
  close: "M6 6l12 12M18 6 6 18",
  check: "M5 12l5 5 9-11",
  back: "M15 5l-7 7 7 7",
  user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0",
  users: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21a7 7 0 0 1 14 0M16 3.5a4 4 0 0 1 0 7M18 14a7 7 0 0 1 4 7",
  box: "M4 4h16v16H4zM8 9h8M8 13h5",
  qr: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h2v2h-2zM18 14h2v2h-2zM14 18h2v2h-2zM18 18h2v2h-2z",
  wifi: "M2 9a15 15 0 0 1 20 0M5 12.5a10 10 0 0 1 14 0M8.5 16a5 5 0 0 1 7 0M12 19.5h.01",
  link: "M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1",
  trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6",
  logout: "M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10",
  download: "M12 3v12M7 10l5 5 5-5M4 21h16",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2",
  shield: "M12 3l8 3v6c0 4.5-3.4 8.2-8 9-4.6-.8-8-4.5-8-9V6z",
  power: "M12 3v9M6.3 6.3a8 8 0 1 0 11.4 0",
  snow: "M12 2v20M4 6l16 12M20 6 4 18",
  fan: "M12 12a2 2 0 1 0 0-.01M12 10c0-4 1-7 4-7s3 4-4 7zM14 12c4 0 7 1 7 4s-4 3-7-4zM12 14c0 4-1 7-4 7s-3-4 4-7zM10 12c-4 0-7-1-7-4s4-3 7 4z",
  drop: "M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z",
  fridge: "M6 2h12v20H6zM6 10h12M9 5v2M9 13v3",
  light: "M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9V16h7v-2.1A6 6 0 0 0 12 3z",
  tv: "M3 6h18v12H3zM8 21h8",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 24, className }: { name: IconName; size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}

/** Icône devinée d'après le nom de l'appareil (« Clim salon » → flocon). */
export function deviceIcon(name: string, priority: number): IconName {
  const n = name.toLowerCase();
  if (/clim|air|split/.test(n)) return "snow";
  if (/ventil|fan/.test(n)) return "fan";
  if (/chauffe|eau|pompe|boiler/.test(n)) return "drop";
  if (/frigo|cong|réfrig|refrig/.test(n)) return "fridge";
  if (/lumi|lamp|éclair|eclair/.test(n)) return "light";
  if (/tv|télé|tele/.test(n)) return "tv";
  return priority === 4 ? "snow" : "plug";
}
