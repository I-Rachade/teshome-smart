"use client";
import { useState } from "react";
import { useHome } from "@/components/AppShell";
import { deviceIcon, Icon } from "@/components/Icon";
import { Empty, Field, Page, Row, Section, Segmented, Sheet, Skeleton, Switch, toast } from "@/components/ui";
import { api, can, errorText, PRIORITIES, type Device } from "@/lib/api";
import { type Dashboard } from "@/lib/energy";
import { refresh, useApi } from "@/lib/store";
import { useDevices } from "@/lib/useDevices";

const PRIO_HINT: Record<number, string> = {
  1: "Jamais coupé automatiquement",
  2: "Coupé quand la batterie baisse",
  3: "Coupé tôt pendant une coupure",
  4: "Coupé dès la coupure",
};
const PRIO_TINT: Record<number, string> = { 1: "#34c759", 2: "#0a84ff", 3: "#ff9f0a", 4: "#5ac8fa" };

export default function Appareils() {
  const home = useHome()!;
  const { data: d } = useApi<Dashboard>(`/homes/${home.id}`, 10_000);
  const devices = useDevices(home.id);
  const [edit, setEdit] = useState<Device | null>(null);
  const [pairing, setPairing] = useState(false);
  const editable = can.editDevices(home.role);
  const online = !!d?.hub?.online;

  const list = devices.data?.devices ?? [];
  return (
    <Page
      title="Appareils"
      action={
        editable && d?.hub ? (
          <button type="button" className="icon-btn" aria-label="Ajouter un appareil" onClick={() => setPairing(true)}>
            <Icon name="plus" size={26} />
          </button>
        ) : undefined
      }
    >
      {!devices.data ? (
        <Skeleton h={220} r={12} />
      ) : list.length === 0 ? (
        <Empty icon="plug" title="Aucun appareil" text="Les prises et interrupteurs Zigbee apparaissent ici dès que le boîtier les a appairés.">
          {editable && d?.hub && (
            <button className="btn primary" onClick={() => setPairing(true)}>
              Ajouter un appareil
            </button>
          )}
        </Empty>
      ) : (
        [1, 2, 3, 4].map((p) => {
          const group = list.filter((x) => x.priority === p);
          if (!group.length) return null;
          return (
            <Section key={p} title={PRIORITIES[p]} footer={PRIO_HINT[p]}>
              {group.map((dev) => (
                <Row
                  key={dev.id}
                  icon={deviceIcon(dev.name, dev.priority)}
                  tint={dev.is_on === 1 ? PRIO_TINT[p] : "var(--faint)"}
                  title={dev.name}
                  subtitle={!dev.reachable ? "Injoignable" : `${dev.kind === "zigbee" ? "Zigbee" : "Tuya WiFi"}${dev.surplus_load ? " · surplus solaire" : ""}`}
                  onClick={editable ? () => setEdit(dev) : undefined}
                  right={
                    <Switch
                      label={`${dev.name} allumé`}
                      on={dev.is_on === 1}
                      disabled={!online || !dev.reachable || devices.busy === dev.id}
                      onChange={() => devices.toggle(dev)}
                    />
                  }
                />
              ))}
            </Section>
          );
        })
      )}
      {list.length > 0 && <p className="note" style={{ padding: "0 16px" }}>Une commande à la main est respectée par les règles pendant 1 heure.</p>}

      <EditSheet device={edit} homeId={home.id} onClose={() => setEdit(null)} />
      <PairingSheet open={pairing} homeId={home.id} onClose={() => setPairing(false)} />
    </Page>
  );
}

function EditSheet({ device, homeId, onClose }: { device: Device | null; homeId: string; onClose: () => void }) {
  return (
    <Sheet open={!!device} onClose={onClose} title={device?.name}>
      {device && <EditForm key={device.id} device={device} homeId={homeId} onClose={onClose} />}
    </Sheet>
  );
}

function EditForm({ device, homeId, onClose }: { device: Device; homeId: string; onClose: () => void }) {
  const [name, setName] = useState(device.name);
  const [priority, setPriority] = useState(device.priority);
  const [surplus, setSurplus] = useState(device.surplus_load === 1);
  const [busy, setBusy] = useState(false);
  async function save() {
    setBusy(true);
    try {
      await api(`/homes/${homeId}/devices/${device.id}`, { method: "PATCH", body: { name, priority, surplus_load: surplus } });
      await refresh(`/homes/${homeId}/devices`);
      toast("Enregistré. Le boîtier applique la nouvelle priorité.");
      onClose();
    } catch (e) {
      toast(errorText(e), "err");
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Field label="Nom">
        <input value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
      </Field>
      <Field label="Priorité pendant une coupure">
        <Segmented value={priority} onChange={setPriority} options={[1, 2, 3, 4].map((p) => ({ value: p, label: PRIORITIES[p]!.split(" ")[0]! }))} />
      </Field>
      <p className="note" style={{ margin: "-6px 4px 16px" }}>{PRIO_HINT[priority]}</p>
      <div className="group">
        <Row title="Surplus solaire" subtitle="Allumé quand la batterie est pleine et le soleil fort" right={<Switch label="Surplus solaire" on={surplus} onChange={setSurplus} />} />
      </div>
      <button className="btn primary block mt" disabled={busy || !name.trim()} onClick={save}>
        Enregistrer
      </button>
    </>
  );
}

function PairingSheet({ open, homeId, onClose }: { open: boolean; homeId: string; onClose: () => void }) {
  const [state, setState] = useState<"idle" | "busy" | "open">("idle");
  async function start() {
    setState("busy");
    try {
      await api(`/homes/${homeId}/hub/pairing`, { body: { seconds: 120 } });
      setState("open");
      setTimeout(() => void refresh(`/homes/${homeId}/devices`), 15_000);
    } catch (e) {
      toast(errorText(e), "err");
      setState("idle");
    }
  }
  return (
    <Sheet
      open={open}
      onClose={() => {
        setState("idle");
        onClose();
      }}
      title="Ajouter un appareil"
    >
      <div className="empty" style={{ paddingTop: 10 }}>
        <span className="empty-icon" style={state === "open" ? { background: "var(--brand-soft)", color: "var(--brand)", animation: "pulse 1.4s infinite" } : undefined}>
          <Icon name="wifi" size={30} />
        </span>
        {state === "open" ? (
          <>
            <b>Le boîtier cherche pendant 2 minutes</b>
            <p>Mettez la prise ou l'interrupteur en mode appairage (en général : bouton appuyé 5 secondes jusqu'au clignotement).</p>
          </>
        ) : (
          <>
            <b>Prise ou interrupteur Zigbee</b>
            <p>Le boîtier va écouter pendant 2 minutes. Branchez l'appareil près du boîtier pour le premier appairage.</p>
            <button className="btn primary block" disabled={state === "busy"} onClick={start}>
              Lancer la recherche
            </button>
          </>
        )}
      </div>
    </Sheet>
  );
}
