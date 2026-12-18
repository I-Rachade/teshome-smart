"use client";
import { useCallback, useEffect, useState } from "react";
import { api, errorText, PRIORITIES, useHomeId, type Device } from "@/lib/api";
import { HomeNav } from "@/lib/HomeNav";

interface Member {
  id: string;
  email: string;
  role: "owner" | "member" | "installer";
  expires_at: number | null;
}

const ROLES = { owner: "Propriétaire", member: "Famille", installer: "Installateur" };

export default function Reglages() {
  const id = useHomeId();
  const [home, setHome] = useState<{ name: string; battery_wh: number | null } | null>(null);
  const [role, setRole] = useState("");
  const [hub, setHub] = useState<{ serial: string; online: boolean; firmware: string | null } | null>(null);
  const [devices, setDevices] = useState<Device[]>([]);
  const [members, setMembers] = useState<Member[]>([]);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    try {
      const [h, d, m] = await Promise.all([
        api(`/homes/${id}`),
        api<{ devices: Device[] }>(`/homes/${id}/devices`),
        api<{ members: Member[] }>(`/homes/${id}/members`),
      ]);
      setHome(h.home);
      setRole(h.role);
      setHub(h.hub);
      setDevices(d.devices);
      setMembers(m.members);
    } catch (e) {
      setErr(errorText(e));
    }
  }, [id]);
  useEffect(() => {
    load();
  }, [load]);

  async function run(fn: () => Promise<unknown>, ok: string) {
    setErr("");
    setMsg("");
    try {
      await fn();
      setMsg(ok);
      await load();
    } catch (e) {
      setErr(errorText(e));
    }
  }

  const owner = role === "owner";
  const manager = owner || role === "installer";
  if (!home) return <p className="muted">{err || "Chargement…"}</p>;

  return (
    <>
      <h1>{home.name}</h1>
      <HomeNav id={id} current="reglages" />
      {msg && <p className="banner ok">{msg}</p>}
      {err && <p className="error">{err}</p>}

      <div className="card">
        <h2 style={{ marginTop: 0 }}>Boîtier TES-HOME</h2>
        {hub ? (
          <>
            <p>
              N° <b>{hub.serial}</b> · {hub.online ? "en ligne" : "hors ligne"} {hub.firmware && `· firmware ${hub.firmware}`}
            </p>
            {manager && (
              <div className="inline">
                <button onClick={() => run(() => api(`/homes/${id}/hub/pairing`, { body: { seconds: 120 } }), "Appairage ouvert 2 minutes : mettez l'appareil Zigbee en mode appairage.")}>
                  Ajouter un appareil Zigbee
                </button>
                {owner && (
                  <button
                    className="danger"
                    onClick={() => confirm("Détacher le boîtier de cette maison ?") && run(() => api(`/homes/${id}/hub`, { method: "DELETE" }), "Boîtier détaché.")}
                  >
                    Détacher le boîtier
                  </button>
                )}
              </div>
            )}
          </>
        ) : manager ? (
          <ClaimForm onClaim={(serial, claim_code) => run(() => api(`/homes/${id}/hub`, { body: { serial, claim_code } }), "Boîtier relié.")} />
        ) : (
          <p className="muted">Aucun boîtier relié.</p>
        )}
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0 }}>Appareils</h2>
        <p className="muted">La priorité décide de l'ordre de coupure pendant une coupure de courant.</p>
        {devices.length === 0 && <p className="muted">Les appareils apparaissent ici dès que le boîtier les a appairés.</p>}
        {devices.map((d) => (
          <DeviceRow key={d.id} d={d} canEdit={manager} onSave={(patch) => run(() => api(`/homes/${id}/devices/${d.id}`, { method: "PATCH", body: patch }), "Appareil enregistré.")} />
        ))}
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0 }}>Maison</h2>
        <HomeForm
          home={home}
          canEdit={owner}
          onSave={(patch) => run(() => api(`/homes/${id}`, { method: "PATCH", body: patch }), "Maison enregistrée.")}
        />
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0 }}>Accès</h2>
        {members.map((m) => (
          <div className="row" key={m.id}>
            <span>
              {m.email} <span className="tag">{ROLES[m.role]}</span>
              {m.expires_at && <span className="muted"> jusqu'au {new Date(m.expires_at).toLocaleDateString("fr-FR")}</span>}
            </span>
            {owner && m.role !== "owner" && (
              <button className="ghost" onClick={() => run(() => api(`/homes/${id}/members/${m.id}`, { method: "DELETE" }), "Accès retiré.")}>
                Retirer
              </button>
            )}
          </div>
        ))}
        {owner && <InviteForm onInvite={(body) => run(() => api(`/homes/${id}/members`, { body }), "Accès donné. La personne se connecte avec son e-mail.")} />}
        <div className="inline" style={{ marginTop: 12 }}>
          <button className="ghost" onClick={() => run(() => api(`/homes/${id}/notify`, { method: "PUT", body: { notify: true } }), "Vous recevrez les alertes.")}>Recevoir les alertes</button>
          <button className="ghost" onClick={() => run(() => api(`/homes/${id}/notify`, { method: "PUT", body: { notify: false } }), "Alertes coupées pour vous.")}>Ne plus recevoir</button>
        </div>
      </div>
    </>
  );
}

function ClaimForm({ onClaim }: { onClaim: (serial: string, code: string) => void }) {
  const [serial, setSerial] = useState("");
  const [code, setCode] = useState("");
  return (
    <form
      className="inline"
      onSubmit={(e) => {
        e.preventDefault();
        onClaim(serial.trim().toUpperCase(), code.trim().toUpperCase());
      }}
    >
      <div>
        <label>N° de série (étiquette)</label>
        <input required value={serial} onChange={(e) => setSerial(e.target.value)} placeholder="TH-…" />
      </div>
      <div>
        <label>Code du QR code</label>
        <input required value={code} onChange={(e) => setCode(e.target.value)} autoComplete="off" />
      </div>
      <button>Relier le boîtier</button>
    </form>
  );
}

function DeviceRow({ d, canEdit, onSave }: { d: Device; canEdit: boolean; onSave: (p: object) => void }) {
  const [name, setName] = useState(d.name);
  const [priority, setPriority] = useState(d.priority);
  const [surplus, setSurplus] = useState(d.surplus_load === 1);
  return (
    <div className="row">
      <div className="inline">
        <input value={name} maxLength={80} disabled={!canEdit} onChange={(e) => setName(e.target.value)} />
        <select value={priority} disabled={!canEdit} onChange={(e) => setPriority(Number(e.target.value))}>
          {[1, 2, 3, 4].map((p) => (
            <option key={p} value={p}>{p} · {PRIORITIES[p]}</option>
          ))}
        </select>
        <label style={{ margin: 0 }}>
          <input type="checkbox" checked={surplus} disabled={!canEdit} onChange={(e) => setSurplus(e.target.checked)} /> Surplus solaire
        </label>
        <span className="muted">{d.kind === "zigbee" ? "Zigbee" : "Tuya WiFi"} {d.model ?? ""}</span>
      </div>
      {canEdit && <button className="ghost" onClick={() => onSave({ name, priority, surplus_load: surplus })}>Enregistrer</button>}
    </div>
  );
}

function HomeForm({ home, canEdit, onSave }: { home: { name: string; battery_wh: number | null }; canEdit: boolean; onSave: (p: object) => void }) {
  const [name, setName] = useState(home.name);
  const [wh, setWh] = useState(home.battery_wh ?? 0);
  return (
    <form
      className="inline"
      onSubmit={(e) => {
        e.preventDefault();
        onSave({ name, battery_wh: wh || null });
      }}
    >
      <div>
        <label>Nom</label>
        <input value={name} maxLength={80} disabled={!canEdit} onChange={(e) => setName(e.target.value)} />
      </div>
      <div>
        <label>Capacité batterie (Wh), pour l'autonomie</label>
        <input type="number" min={0} value={wh} disabled={!canEdit} onChange={(e) => setWh(Number(e.target.value))} />
      </div>
      {canEdit && <button>Enregistrer</button>}
    </form>
  );
}

function InviteForm({ onInvite }: { onInvite: (b: object) => void }) {
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<"member" | "installer" | "owner">("member");
  const [days, setDays] = useState(7);
  return (
    <form
      className="inline"
      style={{ marginTop: 12 }}
      onSubmit={(e) => {
        e.preventDefault();
        onInvite(role === "installer" ? { email, role, days } : { email, role });
        setEmail("");
      }}
    >
      <div>
        <label>E-mail</label>
        <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
      </div>
      <div>
        <label>Rôle</label>
        <select value={role} onChange={(e) => setRole(e.target.value as typeof role)}>
          <option value="member">Famille (commande les appareils)</option>
          <option value="installer">Installateur TES-HOME (temporaire)</option>
          <option value="owner">Propriétaire</option>
        </select>
      </div>
      {role === "installer" && (
        <div>
          <label>Jours</label>
          <input type="number" min={1} max={30} value={days} onChange={(e) => setDays(Number(e.target.value))} />
        </div>
      )}
      <button>Donner l'accès</button>
    </form>
  );
}
