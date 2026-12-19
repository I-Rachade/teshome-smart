"use client";
import Link from "next/link";
import { useState } from "react";
import { useHome } from "@/components/AppShell";
import { Gauge } from "@/components/Gauge";
import { deviceIcon, Icon } from "@/components/Icon";
import { Empty, Section, Sheet, Skeleton } from "@/components/ui";
import { type Home } from "@/lib/api";
import { autonomy, status, watts, type Dashboard } from "@/lib/energy";
import { setHomeId, useApi } from "@/lib/store";
import { useDevices } from "@/lib/useDevices";

const STATUS = {
  grid: { pill: "ok", text: "Réseau présent" },
  outage: { pill: "bad", text: "Coupure de courant" },
  offline: { pill: "mute", text: "Boîtier hors ligne" },
  noread: { pill: "warn", text: "Convertisseur non lu" },
  nohub: { pill: "mute", text: "Pas de boîtier" },
} as const;

export default function Accueil() {
  const home = useHome()!;
  const { data: d } = useApi<Dashboard>(`/homes/${home.id}`, 5000);
  const devices = useDevices(home.id);
  const [switcher, setSwitcher] = useState(false);

  const st = d ? status(d) : null;
  const l = d?.hub?.latest;
  const outage = st === "outage";
  const auto = d ? autonomy(d) : null;

  return (
    <div className="page">
      <div style={{ height: "calc(var(--safe-top) + 12px)" }} />
      <div style={{ padding: "0 20px 12px" }}>
        <button type="button" className="home-switch" onClick={() => setSwitcher(true)} aria-label="Changer de maison">
          {home.name}
          <Icon name="down" size={22} />
        </button>
      </div>
      <div className="page-body">
        {!d ? (
          <>
            <Skeleton h={300} r={22} />
            <Skeleton h={90} r={16} />
          </>
        ) : st === "nohub" ? (
          <div className="hero">
            <Empty icon="link" title="Reliez votre boîtier" text="Scannez le QR code collé sur le boîtier TES-HOME pour voir la batterie et piloter vos appareils.">
              <Link href="/reglages/boitier/" className="btn primary">
                Relier le boîtier
              </Link>
            </Empty>
          </div>
        ) : (
          <>
            <div className={`hero ${outage ? "outage" : ""}`}>
              <div className="hero-top">
                <span className={`pill ${STATUS[st!].pill}`}>
                  <span className={`dot ${st === "outage" ? "live" : ""}`} />
                  {STATUS[st!].text}
                </span>
                {l?.ts && <span className="note" style={outage ? { color: "rgb(255 255 255 / 0.6)" } : undefined}>mis à jour {new Date(l.ts).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}</span>}
              </div>
              <div className="gauge-wrap">
                <Gauge soc={l?.valid ? l.soc : null} dark={outage} />
                <div className="gauge-center">
                  <span className="gauge-value">
                    {l?.valid && l.soc != null ? l.soc : "–"}
                    <small>%</small>
                  </span>
                  <span className="gauge-label">
                    {l?.battery_v ? `Batterie · ${l.battery_v.toLocaleString("fr-FR", { maximumFractionDigits: 1 })} V` : "Batterie"}
                  </span>
                </div>
              </div>
              <div className="hero-foot">
                {st === "offline" ? (
                  "Les règles continuent dans le boîtier tant qu'il est alimenté."
                ) : st === "noread" ? (
                  "Vérifiez le câble entre le boîtier et le convertisseur."
                ) : auto ? (
                  <>
                    {outage ? "Encore environ " : "Sur batterie : environ "}
                    <b>{auto}</b>
                  </>
                ) : d.home.battery_wh ? (
                  "Autonomie en cours de calcul"
                ) : (
                  <Link href="/reglages/" style={{ color: "var(--brand)" }}>
                    Indiquez la capacité de la batterie pour voir l'autonomie
                  </Link>
                )}
              </div>
            </div>

            <div className="tiles">
              <Tile icon="sun" color="#ff9f0a" value={watts(l?.valid ? l.pv_w : null)} label="Solaire" />
              <Tile icon="house" color="#0a84ff" value={watts(l?.valid ? l.load_w : null)} label="Maison" />
              <Tile
                icon="battery"
                color="#34c759"
                value={watts(l?.valid && l.battery_w != null ? Math.abs(l.battery_w) : null)}
                label={l?.battery_w != null && l.battery_w < 0 ? "Décharge" : "Charge"}
              />
            </div>
          </>
        )}

        {d?.hub && (
          <Section title="Appareils">
            <div style={{ padding: 10 }}>
              {!devices.data ? (
                <Skeleton h={104} r={16} />
              ) : devices.data.devices.length === 0 ? (
                <Empty icon="plug" title="Aucun appareil" text="Ajoutez vos prises et interrupteurs Zigbee depuis l'onglet Appareils." />
              ) : (
                <div className="devices">
                  {devices.data.devices.slice(0, 6).map((dev) => (
                    <button
                      key={dev.id}
                      type="button"
                      className={`device ${dev.is_on === 1 ? "on" : "off"} ${devices.busy === dev.id ? "busy" : ""}`}
                      onClick={() => devices.toggle(dev)}
                      disabled={!d.hub!.online || !dev.reachable}
                      aria-pressed={dev.is_on === 1}
                    >
                      <span className="d-icon">
                        <Icon name={deviceIcon(dev.name, dev.priority)} size={20} />
                      </span>
                      <span>
                        <span className="d-name">{dev.name}</span>
                        <br />
                        <span className="d-state">{!dev.reachable ? "Injoignable" : dev.is_on === 1 ? "Allumé" : "Éteint"}</span>
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </Section>
        )}
        {devices.data && devices.data.devices.length > 6 && (
          <Link href="/appareils/" className="btn tinted block">
            Tous les appareils
          </Link>
        )}
      </div>

      <HomeSwitcher open={switcher} onClose={() => setSwitcher(false)} current={home.id} />
    </div>
  );
}

function Tile({ icon, color, value, label }: { icon: "sun" | "house" | "battery"; color: string; value: string; label: string }) {
  return (
    <div className="tile">
      <span className="tile-icon" style={{ background: `${color}22`, color }}>
        <Icon name={icon} size={18} />
      </span>
      <span className="tile-value">{value}</span>
      <span className="tile-label">{label}</span>
    </div>
  );
}

function HomeSwitcher({ open, onClose, current }: { open: boolean; onClose: () => void; current: string }) {
  const { data } = useApi<{ homes: Home[] }>("/homes");
  return (
    <Sheet open={open} onClose={onClose} title="Mes maisons">
      <div className="group">
        {data?.homes.map((h) => (
          <button
            key={h.id}
            type="button"
            className="row tappable"
            onClick={() => {
              setHomeId(h.id);
              onClose();
            }}
          >
            <span className="row-icon">
              <Icon name="home" size={20} />
            </span>
            <span className="row-text">
              <span className="row-title">{h.name}</span>
              <span className="row-sub">{h.hub_serial ? (h.hub_online ? "Boîtier en ligne" : "Boîtier hors ligne") : "Pas de boîtier"}</span>
            </span>
            {h.id === current && <Icon name="check" size={20} className="row-chevron" />}
          </button>
        ))}
      </div>
      <Link href="/reglages/nouvelle-maison/" className="btn tinted block mt" onClick={onClose}>
        <Icon name="plus" size={20} /> Ajouter une maison
      </Link>
    </Sheet>
  );
}
