/* Jauge de batterie en anneau (270°), couleur selon le niveau. */
export function Gauge({ soc, size = 220, dark }: { soc: number | null; size?: number; dark?: boolean }) {
  const r = 88;
  const c = 2 * Math.PI * r;
  const arc = c * 0.75;
  const v = soc == null ? 0 : Math.max(0, Math.min(100, soc));
  const color = soc == null ? "var(--faint)" : v < 20 ? "var(--red)" : v < 45 ? "var(--orange)" : "#34c759";
  return (
    <svg width={size} height={size} viewBox="0 0 200 200" aria-hidden="true">
      <circle cx="100" cy="100" r={r} fill="none" stroke={dark ? "rgb(255 255 255 / 0.14)" : "var(--fill)"} strokeWidth="14" strokeLinecap="round"
        strokeDasharray={`${arc} ${c}`} transform="rotate(135 100 100)" />
      <circle className="gauge-arc" cx="100" cy="100" r={r} fill="none" stroke={color} strokeWidth="14" strokeLinecap="round"
        strokeDasharray={`${arc} ${c}`} strokeDashoffset={arc * (1 - v / 100)} transform="rotate(135 100 100)" />
    </svg>
  );
}
