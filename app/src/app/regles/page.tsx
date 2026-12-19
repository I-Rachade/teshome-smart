"use client";
import { useState } from "react";
import { useHome } from "@/components/AppShell";
import { Icon } from "@/components/Icon";
import { Field, Page, Row, Section, Segmented, Sheet, Skeleton, Switch, toast } from "@/components/ui";
import { api, can, errorText, PRIORITIES, type Device } from "@/lib/api";
import {
  BATTERY_PRESETS,
  describeAction,
  describeCondition,
  describeTrigger,
  fmtV,
  presetOf,
  SOC_SOURCES,
  socFromVoltage,
  type CustomRule,
  type RuleSet,
  type Standard,
  type Trigger,
  type VPoint,
} from "@/lib/rules";
import type { Dashboard } from "@/lib/energy";
import { setCached, useApi } from "@/lib/store";

const shedLabel = (v: number) => (v === 0 ? "Jamais" : v === 101 ? "Dès la coupure" : `Sous ${v} %`);
const SHED = [0, 101, 20, 30, 40, 50, 60, 70, 80];

interface RulesResp {
  version: number;
  rules: RuleSet;
  defaults: RuleSet;
}

export default function Regles() {
  const home = useHome()!;
  const path = `/homes/${home.id}/rules`;
  const { data } = useApi<RulesResp>(path);
  const devices = useApi<{ devices: Device[] }>(`/homes/${home.id}/devices`).data?.devices ?? [];
  const editable = can.editRules(home.role);
  const [sheet, setSheet] = useState<
    null | { kind: "prio"; p: "1" | "2" | "3" | "4" } | { kind: "advanced" } | { kind: "battery" } | { kind: "new" } | { kind: "rule"; rule: CustomRule }
  >(null);
  const latest = useApi<Dashboard>(`/homes/${home.id}`, 15_000).data?.hub?.latest ?? null;

  const name = (n: number) => devices.find((d) => d.hub_device_id === n)?.name ?? `appareil ${n}`;

  async function save(next: RuleSet, ok = "Enregistré. Le boîtier applique les règles.") {
    if (!data) return false;
    const before = data;
    setCached(path, { ...data, rules: next });
    try {
      const r = await api<{ version: number }>(path, { method: "PUT", body: next });
      setCached(path, { ...data, rules: next, version: r.version });
      toast(ok);
      return true;
    } catch (e) {
      setCached(path, before);
      toast(errorText(e), "err");
      return false;
    }
  }

  if (!data) {
    return (
      <Page title="Règles">
        <Skeleton h={260} r={12} />
      </Page>
    );
  }
  const rs = data.rules;
  const st = rs.standard;
  const setSt = (patch: Partial<Standard>, ok?: string) => save({ ...rs, standard: { ...st, ...patch } }, ok);

  return (
    <Page
      title="Règles"
      action={
        editable ? (
          <button type="button" className="icon-btn" aria-label="Nouvelle automatisation" onClick={() => setSheet({ kind: "new" })}>
            <Icon name="plus" size={26} />
          </button>
        ) : undefined
      }
    >
      <Section
        title="Pendant une coupure"
        footer="Les appareils sont coupés selon leur priorité et la batterie restante. Tout se passe dans le boîtier, même sans internet."
      >
        <Row
          icon="shield"
          title="Règle TES-HOME"
          subtitle="Protège la batterie automatiquement"
          right={<Switch label="Règle TES-HOME active" on={st.enabled} disabled={!editable} onChange={(v) => setSt({ enabled: v }, v ? "Règle activée." : "Règle désactivée.")} />}
        />
        {st.enabled &&
          (["4", "3", "2", "1"] as const).map((p) => (
            <Row
              key={p}
              title={PRIORITIES[Number(p)]}
              right={<span className="row-value">{shedLabel(st.shed_soc[p])}</span>}
              onClick={editable ? () => setSheet({ kind: "prio", p }) : undefined}
              chevron={editable}
            />
          ))}
      </Section>

      <Section title="Batterie" footer="Les seuils ci-dessus se comparent à ce pourcentage. Utile si le convertisseur ne donne pas le pourcentage, ou s'il se trompe.">
        <Row
          icon="battery"
          tint="#34c759"
          title="Pourcentage de batterie"
          subtitle={`${SOC_SOURCES.find((s) => s.value === st.soc_source)?.label ?? "Auto"} · ${BATTERY_PRESETS.find((p) => p.id === presetOf(st.voltage_curve))?.label ?? "courbe personnalisée"}`}
          right={latest?.battery_v ? <span className="row-value">{fmtV(Math.round(latest.battery_v * 10) / 10)}</span> : undefined}
          onClick={() => setSheet({ kind: "battery" })}
          chevron
        />
      </Section>

      {st.enabled && (
        <Section title="Retour et confort">
          <Row
            icon="clock"
            tint="#0a84ff"
            title="Retour des appareils"
            subtitle={`À +${st.hysteresis} points de batterie, puis un appareil toutes les ${st.restore_stagger_s} s au retour du réseau`}
            onClick={editable ? () => setSheet({ kind: "advanced" }) : undefined}
            chevron={editable}
          />
          <Row icon="sun" tint="#ff9f0a" title="Surplus solaire" subtitle={`Appareils « surplus » allumés quand la batterie dépasse ${st.surplus_soc} %`} onClick={editable ? () => setSheet({ kind: "advanced" }) : undefined} chevron={editable} />
          <Row icon="bell" tint="#e5372b" title="Alerte batterie faible" right={<span className="row-value">Sous {st.low_battery_alert_soc} %</span>} onClick={editable ? () => setSheet({ kind: "advanced" }) : undefined} chevron={editable} />
        </Section>
      )}

      <Section title="Mes automatisations" footer={rs.custom.length ? undefined : "Exemple : à 22 h, si la batterie est sous 50 %, éteindre le chauffe-eau."}>
        {rs.custom.map((r) => (
          <Row
            key={r.id}
            icon="rules"
            tint={r.enabled ? "#5e5ce6" : "var(--faint)"}
            title={r.name}
            subtitle={describeTrigger(r.when, name)}
            onClick={() => setSheet({ kind: "rule", rule: r })}
            right={
              <Switch
                label={`${r.name} active`}
                on={r.enabled}
                disabled={!editable}
                onChange={(v) => save({ ...rs, custom: rs.custom.map((x) => (x.id === r.id ? { ...x, enabled: v } : x)) }, v ? "Automatisation activée." : "Automatisation coupée.")}
              />
            }
          />
        ))}
        {editable && (
          <button type="button" className="row tappable" onClick={() => setSheet({ kind: "new" })}>
            <span className="row-icon" style={{ background: "var(--fill)", color: "var(--brand)" }}>
              <Icon name="plus" size={20} />
            </span>
            <span className="row-title" style={{ color: "var(--brand)" }}>Nouvelle automatisation</span>
          </button>
        )}
        {!editable && rs.custom.length === 0 && <Row title="Aucune automatisation" />}
      </Section>

      <Sheet open={sheet?.kind === "prio"} onClose={() => setSheet(null)} title={sheet?.kind === "prio" ? PRIORITIES[Number(sheet.p)] : ""}>
        {sheet?.kind === "prio" && (
          <>
            <p className="note" style={{ margin: "0 4px 14px" }}>Quand le réseau est coupé, couper ces appareils :</p>
            <div className="group">
              {SHED.map((v) => (
                <Row
                  key={v}
                  title={shedLabel(v)}
                  onClick={async () => {
                    setSheet(null);
                    await setSt({ shed_soc: { ...st.shed_soc, [sheet.p]: v } });
                  }}
                  right={st.shed_soc[sheet.p] === v ? <Icon name="check" size={20} className="row-chevron" /> : undefined}
                />
              ))}
            </div>
            <button
              className="btn tinted block mt"
              onClick={async () => {
                setSheet(null);
                await setSt({ shed_soc: { ...st.shed_soc, [sheet.p]: data.defaults.standard.shed_soc[sheet.p] } });
              }}
            >
              Valeur TES-HOME ({shedLabel(data.defaults.standard.shed_soc[sheet.p])})
            </button>
          </>
        )}
      </Sheet>

      <Sheet open={sheet?.kind === "advanced"} onClose={() => setSheet(null)} title="Réglages fins">
        {sheet?.kind === "advanced" && <Advanced st={st} defaults={data.defaults.standard} onSave={async (s) => (await setSt(s)) && setSheet(null)} />}
      </Sheet>

      <Sheet open={sheet?.kind === "battery"} onClose={() => setSheet(null)} title="Pourcentage de batterie">
        {sheet?.kind === "battery" && (
          <BatteryEditor
            st={st}
            defaults={data.defaults.standard}
            volts={latest?.battery_v ?? null}
            homeId={home.id}
            editable={editable}
            onSave={async (s) => (await setSt(s, "Réglage de la batterie enregistré.")) && setSheet(null)}
          />
        )}
      </Sheet>

      <Sheet open={sheet?.kind === "new"} onClose={() => setSheet(null)} title="Nouvelle automatisation">
        {sheet?.kind === "new" && <NewRule devices={devices} onAdd={async (r) => (await save({ ...rs, custom: [...rs.custom, r] }, "Automatisation ajoutée.")) && setSheet(null)} />}
      </Sheet>

      <Sheet open={sheet?.kind === "rule"} onClose={() => setSheet(null)} title={sheet?.kind === "rule" ? sheet.rule.name : ""}>
        {sheet?.kind === "rule" && (
          <>
            <div className="group" style={{ padding: 16 }}>
              <p className="rule-text" style={{ margin: 0 }}>
                <b>Quand</b> {describeTrigger(sheet.rule.when, name).toLowerCase()}
                {sheet.rule.if.length > 0 && (
                  <>
                    , <b>si</b> {sheet.rule.if.map(describeCondition).join(" et ")}
                  </>
                )}
                , <b>alors</b> {sheet.rule.then.map((a) => describeAction(a, name)).join(", puis ")}.
              </p>
            </div>
            {editable && (
              <button
                className="btn danger block mt"
                onClick={async () => {
                  const id = sheet.rule.id;
                  if (await save({ ...rs, custom: rs.custom.filter((x) => x.id !== id) }, "Automatisation supprimée.")) setSheet(null);
                }}
              >
                Supprimer
              </button>
            )}
          </>
        )}
      </Sheet>
    </Page>
  );
}

function Advanced({ st, defaults, onSave }: { st: Standard; defaults: Standard; onSave: (s: Partial<Standard>) => void }) {
  const [v, setV] = useState(st);
  const num = (k: keyof Standard, min: number, max: number) => (
    <input type="number" inputMode="numeric" min={min} max={max} value={v[k] as number} onChange={(e) => setV({ ...v, [k]: Number(e.target.value) })} />
  );
  return (
    <>
      <div className="inline-fields">
        <Field label="Retour (+ points)">{num("hysteresis", 0, 50)}</Field>
        <Field label="Rallumage (secondes)">{num("restore_stagger_s", 0, 600)}</Field>
        <Field label="Surplus dès (%)">{num("surplus_soc", 0, 100)}</Field>
        <Field label="Surplus solaire (W)">{num("surplus_w", 0, 100000)}</Field>
      </div>
      <Field label="Alerte batterie faible sous (%)">{num("low_battery_alert_soc", 0, 100)}</Field>
      <button className="btn primary block" onClick={() => onSave(v)}>
        Enregistrer
      </button>
      <button className="btn tinted block mt" onClick={() => setV({ ...v, ...defaults, enabled: v.enabled, shed_soc: v.shed_soc })}>
        Valeurs TES-HOME
      </button>
    </>
  );
}

/** Source du pourcentage et courbe tension -> pourcentage de la batterie de la maison. */
function BatteryEditor({
  st,
  defaults,
  volts,
  homeId,
  editable,
  onSave,
}: {
  st: Standard;
  defaults: Standard;
  volts: number | null;
  homeId: string;
  editable: boolean;
  onSave: (s: Partial<Standard>) => void;
}) {
  const [source, setSource] = useState(st.soc_source);
  const [curve, setCurve] = useState<VPoint[]>(st.voltage_curve);
  const preset = presetOf(curve);
  const now = socFromVoltage(curve, volts);
  const bad = socFromVoltage(curve, curve[0]?.v ?? 0) === null || curve.some((p) => p.v < 10 || p.v > 60 || p.soc < 0 || p.soc > 100);
  const [meter, setMeter] = useState("");
  const [calBusy, setCalBusy] = useState(false);
  async function calibrate() {
    setCalBusy(true);
    try {
      await api(`/homes/${homeId}/hub/vbat-calibration`, { body: { volts: Number(meter.replace(",", ".")) } });
      setMeter("");
      toast("Mesure étalonnée. Elle s'affiche à la prochaine mise à jour.");
    } catch (e) {
      toast(errorText(e), "err");
    } finally {
      setCalBusy(false);
    }
  }
  const meterV = Number(meter.replace(",", "."));
  const set = (i: number, k: keyof VPoint, val: number) => setCurve(curve.map((p, j) => (j === i ? { ...p, [k]: val } : p)));

  return (
    <>
      <Segmented value={source} onChange={setSource} options={SOC_SOURCES.map((s) => ({ value: s.value, label: s.label }))} />
      <p className="note" style={{ margin: "10px 4px 16px" }}>{SOC_SOURCES.find((s) => s.value === source)?.text}</p>

      <div className="group" style={{ padding: "14px 16px", marginBottom: 16 }}>
        {volts ? (
          <p className="rule-text" style={{ margin: 0 }}>
            Tension mesurée maintenant : <b>{fmtV(Math.round(volts * 100) / 100)}</b>
            {now != null && <>, soit <b>{now} %</b> avec cette courbe</>}.
          </p>
        ) : (
          <p className="rule-text" style={{ margin: 0 }}>Pas encore de mesure de tension du boîtier.</p>
        )}
      </div>

      {editable && volts != null && (
        <div className="calib">
          <Field label="Étalonner : tension lue au multimètre aux bornes de la batterie (V)">
            <input type="text" inputMode="decimal" placeholder="Ex. 52,4" value={meter} onChange={(e) => setMeter(e.target.value)} />
          </Field>
          <button className="btn tinted" disabled={calBusy || !(meterV >= 10 && meterV <= 60)} onClick={() => void calibrate()}>
            Étalonner
          </button>
        </div>
      )}

      <h3 className="section-title" style={{ margin: "0 4px 8px" }}>Type de batterie</h3>
      <div className="chips">
        {BATTERY_PRESETS.map((p) => (
          <button key={p.id} type="button" className={`chip ${preset === p.id ? "sel" : ""}`} disabled={!editable} onClick={() => setCurve(p.curve.map((x) => ({ ...x })))}>
            {p.label}
          </button>
        ))}
        <span className={`chip ${preset ? "" : "sel"}`} aria-disabled="true">Personnalisée</span>
      </div>

      <h3 className="section-title" style={{ margin: "18px 4px 8px" }}>Courbe (batterie au repos)</h3>
      <div className="group curve">
        <div className="curve-row head">
          <span>Tension (V)</span>
          <span>Batterie (%)</span>
          <span />
        </div>
        {curve.map((p, i) => (
          <div key={i} className="curve-row">
            <input aria-label={`Tension du point ${i + 1}`} type="number" inputMode="decimal" step="0.01" min={10} max={60} value={p.v} disabled={!editable} onChange={(e) => set(i, "v", Number(e.target.value))} />
            <input aria-label={`Pourcentage du point ${i + 1}`} type="number" inputMode="numeric" min={0} max={100} value={p.soc} disabled={!editable} onChange={(e) => set(i, "soc", Number(e.target.value))} />
            {editable && curve.length > 2 ? (
              <button type="button" className="icon-btn soft" aria-label="Retirer ce point" onClick={() => setCurve(curve.filter((_, j) => j !== i))}>
                <Icon name="close" size={16} />
              </button>
            ) : (
              <span />
            )}
          </div>
        ))}
      </div>
      {editable && curve.length < 12 && (
        <button
          type="button"
          className="text-btn"
          onClick={() => {
            const last = curve[curve.length - 1]!;
            setCurve([...curve, { v: Math.min(60, Math.round((last.v + 0.5) * 100) / 100), soc: 100 }]);
          }}
        >
          + Ajouter un point
        </button>
      )}
      {bad && <p className="form-error">Les tensions (10 à 60 V) et les pourcentages doivent monter d'un point à l'autre.</p>}
      <p className="note" style={{ margin: "10px 4px 16px" }}>
        Sous une forte consommation, la tension baisse un peu : le boîtier garde l'écart de retour ({st.hysteresis} points) pour ne pas couper et rallumer sans arrêt.
      </p>
      {editable && (
        <>
          <button className="btn primary block" disabled={bad} onClick={() => onSave({ soc_source: source, voltage_curve: curve })}>
            Enregistrer
          </button>
          <button
            className="btn tinted block mt"
            onClick={() => {
              setSource(defaults.soc_source);
              setCurve(defaults.voltage_curve.map((x) => ({ ...x })));
            }}
          >
            Valeurs TES-HOME
          </button>
        </>
      )}
    </>
  );
}

const WHEN: { v: Trigger["type"]; label: string }[] = [
  { v: "grid_lost", label: "Coupure" },
  { v: "grid_back", label: "Retour du réseau" },
  { v: "soc_below", label: "Batterie sous…" },
  { v: "soc_above", label: "Batterie au-dessus…" },
  { v: "voltage_below", label: "Tension sous…" },
  { v: "voltage_above", label: "Tension au-dessus…" },
  { v: "surplus", label: "Surplus solaire" },
  { v: "time", label: "À une heure" },
];

function Chips<T extends string>({ value, options, onChange }: { value: T; options: { v: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="chips">
      {options.map((o) => (
        <button key={o.v} type="button" className={`chip ${o.v === value ? "sel" : ""}`} onClick={() => onChange(o.v)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

function NewRule({ devices, onAdd }: { devices: Device[]; onAdd: (r: CustomRule) => void }) {
  const [name, setName] = useState("");
  const [when, setWhen] = useState<Trigger["type"]>("grid_lost");
  const [value, setValue] = useState(50);
  const [volts, setVolts] = useState(48);
  const [vmin, setVmin] = useState(50);
  const [at, setAt] = useState("22:00");
  const [cond, setCond] = useState<"none" | "soc" | "volt" | "time">("none");
  const [min, setMin] = useState(50);
  const [from, setFrom] = useState("18:00");
  const [to, setTo] = useState("06:00");
  const [act, setAct] = useState<"off" | "on" | "notify">("off");
  const [targets, setTargets] = useState<number[]>([]);
  const [text, setText] = useState("");

  const voltOk = (x: number) => x >= 10 && x <= 60;
  const ready =
    name.trim() &&
    (act === "notify" ? text.trim() : targets.length > 0) &&
    (!(when === "voltage_below" || when === "voltage_above") || voltOk(volts)) &&
    (cond !== "volt" || voltOk(vmin));
  function add() {
    const trigger: Trigger =
      when === "soc_below" || when === "soc_above" ? { type: when, value }
      : when === "voltage_below" || when === "voltage_above" ? { type: when, volts }
      : when === "surplus" ? { type: "surplus", watts: value }
      : when === "time" ? { type: "time", at }
      : { type: when as "grid_lost" | "grid_back" };
    onAdd({
      id: crypto.randomUUID().slice(0, 8),
      name: name.trim(),
      enabled: true,
      when: trigger,
      if: cond === "soc" ? [{ type: "soc_between", min, max: 100 }]
        : cond === "volt" ? [{ type: "voltage_between", min: vmin, max: 60 }]
        : cond === "time" ? [{ type: "time_between", from, to }] : [],
      then: act === "notify" ? [{ type: "notify", message: text.trim() }] : [{ type: act, devices: targets }],
    });
  }
  return (
    <>
      <Field label="Nom">
        <input maxLength={80} placeholder="Ex. Chauffe-eau coupé la nuit" value={name} onChange={(e) => setName(e.target.value)} />
      </Field>
      <h3 className="section-title" style={{ margin: "6px 4px 8px" }}>Quand</h3>
      <Chips value={when} options={WHEN} onChange={setWhen} />
      {(when === "soc_below" || when === "soc_above" || when === "surplus") && (
        <Field label={when === "surplus" ? "Watts de surplus" : "Batterie (%)"}>
          <input type="number" inputMode="numeric" value={value} onChange={(e) => setValue(Number(e.target.value))} />
        </Field>
      )}
      {(when === "voltage_below" || when === "voltage_above") && (
        <Field label="Tension de la batterie (V, de 10 à 60)">
          <input type="number" inputMode="decimal" step="0.1" min={10} max={60} value={volts} onChange={(e) => setVolts(Number(e.target.value))} />
        </Field>
      )}
      {when === "time" && (
        <Field label="Heure">
          <input type="time" value={at} onChange={(e) => setAt(e.target.value)} />
        </Field>
      )}
      <h3 className="section-title" style={{ margin: "18px 4px 8px" }}>Si</h3>
      <Chips value={cond} options={[{ v: "none", label: "Toujours" }, { v: "soc", label: "Batterie au-dessus…" }, { v: "volt", label: "Tension au-dessus…" }, { v: "time", label: "Entre deux heures" }]} onChange={setCond} />
      {cond === "soc" && (
        <Field label="Batterie au-dessus de (%)">
          <input type="number" inputMode="numeric" value={min} onChange={(e) => setMin(Number(e.target.value))} />
        </Field>
      )}
      {cond === "volt" && (
        <Field label="Tension au-dessus de (V)">
          <input type="number" inputMode="decimal" step="0.1" min={10} max={60} value={vmin} onChange={(e) => setVmin(Number(e.target.value))} />
        </Field>
      )}
      {cond === "time" && (
        <div className="inline-fields mt">
          <Field label="De">
            <input type="time" value={from} onChange={(e) => setFrom(e.target.value)} />
          </Field>
          <Field label="À">
            <input type="time" value={to} onChange={(e) => setTo(e.target.value)} />
          </Field>
        </div>
      )}
      <h3 className="section-title" style={{ margin: "18px 4px 8px" }}>Alors</h3>
      <Chips value={act} options={[{ v: "off", label: "Éteindre" }, { v: "on", label: "Allumer" }, { v: "notify", label: "Me prévenir" }]} onChange={setAct} />
      <div className="mt">
        {act === "notify" ? (
          <Field label="Message">
            <input maxLength={200} value={text} onChange={(e) => setText(e.target.value)} />
          </Field>
        ) : devices.length === 0 ? (
          <p className="note">Ajoutez d'abord des appareils.</p>
        ) : (
          <div className="chips">
            {devices.map((d) => {
              const sel = targets.includes(d.hub_device_id);
              return (
                <button
                  key={d.id}
                  type="button"
                  className={`chip ${sel ? "sel" : ""}`}
                  onClick={() => setTargets(sel ? targets.filter((t) => t !== d.hub_device_id) : [...targets, d.hub_device_id])}
                >
                  {d.name}
                </button>
              );
            })}
          </div>
        )}
      </div>
      <button className="btn primary block" style={{ marginTop: 22 }} disabled={!ready} onClick={add}>
        Ajouter
      </button>
    </>
  );
}
