"use client";
import { useCallback, useEffect, useState } from "react";
import { api, errorText, PRIORITIES, useHomeId, type Device, type Latest } from "@/lib/api";
import { HomeNav } from "@/lib/HomeNav";

interface Dashboard {
  home: { id: string; name: string; battery_wh: number | null };
  role: string;
  hub: { serial: string; online: boolean; latest: Latest | null; firmware: string | null } | null;
  avg_load_w: number | null;
}

interface Alert {
  id: string;
  kind: string;
  message: string;
  created_at: number;
  read_at: number | null;
}

function autonomy(d: Dashboard): string | null {
  const l = d.hub?.latest;
  if (!l?.valid || l.soc == null || !d.home.battery_wh) return null;
  const load = d.avg_load_w ?? l.load_w;
  if (!load || load <= 0) return null;
  const h = (d.home.battery_wh * l.soc) / 100 / load;
  return h >= 1 ? `${Math.floor(h)} h ${Math.round((h % 1) * 60)} min` : `${Math.round(h * 60)} min`;
}

const w = (v: number | null | undefined) => (v == null ? "?" : v >= 1000 ? `${(v / 1000).toFixed(1)} kW` : `${v} W`);

export default function Tableau() {
  const id = useHomeId();
  const [d, setD] = useState<Dashboard | null>(null);
  const [devices, setDevices] = useState<Device[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    try {
      const [a, b, c] = await Promise.all([
        api<Dashboard>(`/homes/${id}`),
        api<{ devices: Device[] }>(`/homes/${id}/devices`),
        api<{ alerts: Alert[] }>(`/homes/${id}/alerts`),
      ]);
      setD(a);
      setDevices(b.devices);
      setAlerts(c.alerts.slice(0, 10));
    } catch (e) {
      setErr(errorText(e));
    }
  }, [id]);

  useEffect(() => {
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [load]);

  async function toggle(dev: Device) {
    setBusy(dev.id);
    setErr("");
    try {
      await api(`/homes/${id}/devices/${dev.id}/command`, { body: { on: dev.is_on !== 1 } });
      await load();
    } catch (e) {
      setErr(`${dev.name} : ${errorText(e)}`);
    } finally {
      setBusy(null);
    }
  }

  if (!d) return <p className="muted">{err || "Chargement…"}</p>;
  const l = d.hub?.latest;
  const auto = autonomy(d);

  return (
    <>
      <h1>{d.home.name}</h1>
      <HomeNav id={id} current="tableau" />

      {!d.hub && (
        <div className="banner warn">
          Aucun boîtier relié. <a href={`/maison/reglages/?id=${id}`}>Relier le boîtier</a>
        </div>
      )}
      {d.hub && !d.hub.online && <div className="banner bad">Le boîtier est hors ligne. Les règles continuent de tourner dans le boîtier s'il est alimenté.</div>}
      {d.hub?.online && l?.valid && l.grid === false && <div className="banner bad">Coupure de courant : la maison tourne sur batterie.</div>}
      {d.hub?.online && l?.valid && l.grid === true && <div className="banner ok">Réseau électrique présent.</div>}
      {d.hub?.online && l && !l.valid && <div className="banner warn">Le boîtier ne lit pas le convertisseur. Vérifiez le câble.</div>}

      {l?.valid && (
        <div className="grid">
          <div className="stat">
            <div className="v">{l.soc ?? "?"} %</div>
            <div className="l">Batterie</div>
          </div>
          <div className="stat">
            <div className="v">{auto ?? "?"}</div>
            <div className="l">Autonomie estimée</div>
          </div>
          <div className="stat">
            <div className="v">{w(l.pv_w)}</div>
            <div className="l">Production solaire</div>
          </div>
          <div className="stat">
            <div className="v">{w(l.load_w)}</div>
            <div className="l">Consommation</div>
          </div>
        </div>
      )}

      <h2>Appareils</h2>
      <div className="card">
        {devices.length === 0 && <p className="muted">Aucun appareil. Ajoutez-en depuis « Appareils et boîtier ».</p>}
        {devices.map((dev) => (
          <div className="row" key={dev.id}>
            <div>
              <b>{dev.name}</b> <span className={`tag p${dev.priority}`}>{PRIORITIES[dev.priority]}</span>
              {!dev.reachable && <div className="muted">Injoignable</div>}
            </div>
            <button
              className={`switch ${dev.is_on === 1 ? "on" : "off"}`}
              disabled={busy === dev.id || !d.hub?.online}
              onClick={() => toggle(dev)}
            >
              {dev.is_on === 1 ? "Allumé" : dev.is_on === 0 ? "Éteint" : "?"}
            </button>
          </div>
        ))}
        <p className="muted">Une commande manuelle est respectée par les règles pendant 1 heure.</p>
      </div>
      {err && <p className="error">{err}</p>}

      <h2>Alertes</h2>
      <div className="card">
        {alerts.length === 0 && <p className="muted">Aucune alerte.</p>}
        {alerts.map((a) => (
          <div className="row" key={a.id}>
            <span>{a.message}</span>
            <span className="muted">{new Date(a.created_at).toLocaleString("fr-FR")}</span>
          </div>
        ))}
      </div>
    </>
  );
}
