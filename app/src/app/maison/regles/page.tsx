"use client";
import { useEffect, useState } from "react";
import { api, errorText, PRIORITIES, useHomeId, type Device } from "@/lib/api";
import { HomeNav } from "@/lib/HomeNav";
import { describeAction, describeCondition, describeTrigger, type CustomRule, type RuleSet, type Trigger } from "@/lib/rules";

const SHED_CHOICES = [
  { v: 0, label: "Jamais coupé" },
  { v: 101, label: "Dès la coupure" },
  ...[20, 30, 40, 50, 60, 70, 80].map((v) => ({ v, label: `Sous ${v} %` })),
];

export default function Regles() {
  const id = useHomeId();
  const [rs, setRs] = useState<RuleSet | null>(null);
  const [defaults, setDefaults] = useState<RuleSet | null>(null);
  const [devices, setDevices] = useState<Device[]>([]);
  const [canEdit, setCanEdit] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    Promise.all([
      api<{ rules: RuleSet; defaults: RuleSet }>(`/homes/${id}/rules`),
      api<{ devices: Device[] }>(`/homes/${id}/devices`),
      api<{ role: string }>(`/homes/${id}`),
    ])
      .then(([r, d, h]) => {
        setRs(r.rules);
        setDefaults(r.defaults);
        setDevices(d.devices);
        setCanEdit(h.role === "owner" || h.role === "installer");
      })
      .catch((e) => setErr(errorText(e)));
  }, [id]);

  const name = (n: number) => devices.find((d) => d.hub_device_id === n)?.name ?? `appareil ${n}`;

  async function save(next: RuleSet) {
    setErr("");
    setMsg("");
    try {
      const r = await api<{ version: number }>(`/homes/${id}/rules`, { method: "PUT", body: next });
      setRs(next);
      setMsg(`Enregistré (version ${r.version}). Le boîtier applique les règles dès qu'il est en ligne.`);
    } catch (e) {
      setErr(errorText(e));
    }
  }

  if (!rs || !defaults) return <p className="muted">{err || "Chargement…"}</p>;
  const st = rs.standard;
  const setSt = (patch: Partial<typeof st>) => setRs({ ...rs, standard: { ...st, ...patch } });

  return (
    <>
      <h1>Règles</h1>
      <HomeNav id={id} current="regles" />

      <div className="card">
        <h2 style={{ marginTop: 0 }}>Règle standard TES-HOME</h2>
        <p className="muted">
          Pendant une coupure, les appareils sont coupés selon leur priorité et la batterie restante. Ils reviennent quand la
          batterie remonte de {st.hysteresis} points, puis un par un au retour du réseau.
        </p>
        <label>
          <input type="checkbox" checked={st.enabled} disabled={!canEdit} onChange={(e) => setSt({ enabled: e.target.checked })} /> Règle standard active
        </label>
        <table>
          <tbody>
            {(["1", "2", "3", "4"] as const).map((p) => (
              <tr key={p}>
                <td>{PRIORITIES[Number(p)]}</td>
                <td>
                  <select
                    disabled={!canEdit}
                    value={st.shed_soc[p]}
                    onChange={(e) => setSt({ shed_soc: { ...st.shed_soc, [p]: Number(e.target.value) } })}
                  >
                    {SHED_CHOICES.map((c) => (
                      <option key={c.v} value={c.v}>{c.label}</option>
                    ))}
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="inline">
          <div>
            <label>Retour après (points)</label>
            <input type="number" min={0} max={50} disabled={!canEdit} value={st.hysteresis} onChange={(e) => setSt({ hysteresis: Number(e.target.value) })} />
          </div>
          <div>
            <label>Rallumage, un appareil toutes les (s)</label>
            <input type="number" min={0} max={600} disabled={!canEdit} value={st.restore_stagger_s} onChange={(e) => setSt({ restore_stagger_s: Number(e.target.value) })} />
          </div>
          <div>
            <label>Surplus solaire : batterie au-dessus de (%)</label>
            <input type="number" min={0} max={100} disabled={!canEdit} value={st.surplus_soc} onChange={(e) => setSt({ surplus_soc: Number(e.target.value) })} />
          </div>
          <div>
            <label>Alerte batterie faible sous (%)</label>
            <input type="number" min={0} max={100} disabled={!canEdit} value={st.low_battery_alert_soc} onChange={(e) => setSt({ low_battery_alert_soc: Number(e.target.value) })} />
          </div>
        </div>
        {canEdit && (
          <div className="inline" style={{ marginTop: 12 }}>
            <button onClick={() => save(rs)}>Enregistrer</button>
            <button className="ghost" onClick={() => setRs({ ...rs, standard: defaults.standard })}>Valeurs TES-HOME</button>
          </div>
        )}
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0 }}>Mes règles</h2>
        {rs.custom.length === 0 && <p className="muted">Aucune règle personnelle.</p>}
        {rs.custom.map((r) => (
          <div className="row" key={r.id}>
            <div>
              <b>{r.name}</b>
              <div className="muted">
                Quand {describeTrigger(r.when, name).toLowerCase()}
                {r.if.length > 0 && `, si ${r.if.map(describeCondition).join(" et ")}`}, alors {r.then.map((a) => describeAction(a, name)).join(", puis ")}.
              </div>
            </div>
            {canEdit && (
              <div className="inline">
                <button className="ghost" onClick={() => save({ ...rs, custom: rs.custom.map((x) => (x.id === r.id ? { ...x, enabled: !x.enabled } : x)) })}>
                  {r.enabled ? "Désactiver" : "Activer"}
                </button>
                <button className="danger" onClick={() => save({ ...rs, custom: rs.custom.filter((x) => x.id !== r.id) })}>Supprimer</button>
              </div>
            )}
          </div>
        ))}
        {canEdit && <NewRule devices={devices} onAdd={(r) => save({ ...rs, custom: [...rs.custom, r] })} />}
      </div>
      {msg && <p className="banner ok">{msg}</p>}
      {err && <p className="error">{err}</p>}
    </>
  );
}

function NewRule({ devices, onAdd }: { devices: Device[]; onAdd: (r: CustomRule) => void }) {
  const [name, setName] = useState("");
  const [when, setWhen] = useState<Trigger["type"]>("grid_lost");
  const [value, setValue] = useState(50);
  const [at, setAt] = useState("22:00");
  const [cond, setCond] = useState<"none" | "soc" | "time">("none");
  const [min, setMin] = useState(50);
  const [from, setFrom] = useState("18:00");
  const [to, setTo] = useState("06:00");
  const [act, setAct] = useState<"off" | "on" | "notify">("off");
  const [targets, setTargets] = useState<number[]>([]);
  const [text, setText] = useState("");

  function add(e: React.FormEvent) {
    e.preventDefault();
    const trigger: Trigger =
      when === "soc_below" || when === "soc_above" ? { type: when, value }
      : when === "surplus" ? { type: "surplus", watts: value }
      : when === "time" ? { type: "time", at }
      : when === "grid_back" ? { type: "grid_back" }
      : { type: "grid_lost" };
    onAdd({
      id: crypto.randomUUID().slice(0, 8),
      name,
      enabled: true,
      when: trigger,
      if: cond === "soc" ? [{ type: "soc_between", min, max: 100 }] : cond === "time" ? [{ type: "time_between", from, to }] : [],
      then: act === "notify" ? [{ type: "notify", message: text }] : [{ type: act, devices: targets }],
    });
    setName("");
    setTargets([]);
  }

  return (
    <form onSubmit={add} style={{ borderTop: "1px solid var(--line)", marginTop: 12, paddingTop: 8 }}>
      <h2>Nouvelle règle</h2>
      <label>Nom</label>
      <input required maxLength={80} value={name} onChange={(e) => setName(e.target.value)} placeholder="Ex. Pompe coupée la nuit pendant une coupure" style={{ width: "100%" }} />
      <div className="inline">
        <div>
          <label>QUAND</label>
          <select value={when} onChange={(e) => setWhen(e.target.value as Trigger["type"])}>
            <option value="grid_lost">Coupure du réseau</option>
            <option value="grid_back">Retour du réseau</option>
            <option value="soc_below">Batterie passe sous…</option>
            <option value="soc_above">Batterie passe au-dessus de…</option>
            <option value="surplus">Surplus solaire de… (W)</option>
            <option value="time">À une heure</option>
          </select>
        </div>
        {(when === "soc_below" || when === "soc_above" || when === "surplus") && (
          <div>
            <label>{when === "surplus" ? "Watts" : "%"}</label>
            <input type="number" min={0} max={when === "surplus" ? 100000 : 100} value={value} onChange={(e) => setValue(Number(e.target.value))} />
          </div>
        )}
        {when === "time" && (
          <div>
            <label>Heure</label>
            <input type="time" value={at} onChange={(e) => setAt(e.target.value)} />
          </div>
        )}
      </div>
      <div className="inline">
        <div>
          <label>SI (facultatif)</label>
          <select value={cond} onChange={(e) => setCond(e.target.value as typeof cond)}>
            <option value="none">Toujours</option>
            <option value="soc">Batterie au-dessus de…</option>
            <option value="time">Entre deux heures</option>
          </select>
        </div>
        {cond === "soc" && (
          <div>
            <label>%</label>
            <input type="number" min={0} max={100} value={min} onChange={(e) => setMin(Number(e.target.value))} />
          </div>
        )}
        {cond === "time" && (
          <>
            <div>
              <label>De</label>
              <input type="time" value={from} onChange={(e) => setFrom(e.target.value)} />
            </div>
            <div>
              <label>À</label>
              <input type="time" value={to} onChange={(e) => setTo(e.target.value)} />
            </div>
          </>
        )}
      </div>
      <div className="inline">
        <div>
          <label>ALORS</label>
          <select value={act} onChange={(e) => setAct(e.target.value as typeof act)}>
            <option value="off">Éteindre</option>
            <option value="on">Allumer</option>
            <option value="notify">Me prévenir</option>
          </select>
        </div>
        {act === "notify" ? (
          <div style={{ flex: 1 }}>
            <label>Message</label>
            <input required maxLength={200} value={text} onChange={(e) => setText(e.target.value)} style={{ width: "100%" }} />
          </div>
        ) : (
          <div>
            <label>Appareils</label>
            <select
              multiple
              required
              value={targets.map(String)}
              onChange={(e) => setTargets([...e.target.selectedOptions].map((o) => Number(o.value)))}
            >
              {devices.map((d) => (
                <option key={d.id} value={d.hub_device_id}>{d.name}</option>
              ))}
            </select>
          </div>
        )}
      </div>
      <button style={{ marginTop: 12 }}>Ajouter la règle</button>
    </form>
  );
}
