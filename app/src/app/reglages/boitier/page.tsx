"use client";
import { useEffect, useState } from "react";
import { CLAIM_KEY, useHome } from "@/components/AppShell";
import { Icon } from "@/components/Icon";
import { Empty, Field, Page, Row, Section, Sheet, toast } from "@/components/ui";
import { api, can, errorText } from "@/lib/api";
import { ago, type Dashboard } from "@/lib/energy";
import { refresh, useApi } from "@/lib/store";

export default function Boitier() {
  const home = useHome()!;
  const path = `/homes/${home.id}`;
  const { data: d } = useApi<Dashboard>(path, 10_000);
  const [serial, setSerial] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [release, setRelease] = useState(false);
  const manager = can.editDevices(home.role);

  // QR code scanné : numéro et code déjà remplis.
  useEffect(() => {
    try {
      const v = JSON.parse(sessionStorage.getItem(CLAIM_KEY) ?? "null") as { serial: string; code: string } | null;
      if (v) {
        setSerial(v.serial);
        setCode(v.code);
      }
    } catch {}
  }, []);

  async function claim(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await api(`${path}/hub`, { body: { serial: serial.trim().toUpperCase(), claim_code: code.trim().toUpperCase() } });
      sessionStorage.removeItem(CLAIM_KEY);
      await Promise.all([refresh(path), refresh("/homes")]);
      toast("Boîtier relié.");
    } catch (x) {
      toast(errorText(x), "err");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Page title="Boîtier" back="/reglages/">
      {!d ? null : d.hub ? (
        <>
          <Section>
            <Row icon="box" tint="#5e5ce6" title={d.hub.serial} subtitle="Numéro de série" />
            <Row
              icon="wifi"
              tint={d.hub.online ? "#34c759" : "#8e8e93"}
              title={d.hub.online ? "En ligne" : "Hors ligne"}
              subtitle={d.hub.last_seen_at ? `Dernier signe ${ago(d.hub.last_seen_at)}` : undefined}
            />
            <Row icon="shield" tint="#0a84ff" title="Firmware" right={<span className="row-value">{d.hub.firmware ?? "–"}</span>} />
          </Section>
          <p className="note" style={{ padding: "0 16px 20px" }}>
            Le boîtier applique les règles lui-même. Sans internet, il continue de protéger la batterie ; l'app se met à jour dès qu'il revient.
          </p>
          {home.role === "owner" && (
            <Section>
              <Row icon="link" tint="#e5372b" title="Détacher le boîtier" danger onClick={() => setRelease(true)} />
            </Section>
          )}
        </>
      ) : manager ? (
        <form onSubmit={claim}>
          <Empty icon="qr" title="Relier le boîtier" text="Les deux informations sont sur l'étiquette et dans le QR code collés sous le boîtier." />
          <Field label="Numéro de série">
            <input required placeholder="TH-…" autoCapitalize="characters" value={serial} onChange={(e) => setSerial(e.target.value)} />
          </Field>
          <Field label="Code secret du QR code">
            <input required autoComplete="off" autoCapitalize="characters" value={code} onChange={(e) => setCode(e.target.value)} />
          </Field>
          <button className="btn primary block" disabled={busy}>
            Relier
          </button>
        </form>
      ) : (
        <Empty icon="box" title="Aucun boîtier" text="Le propriétaire de la maison peut relier le boîtier." />
      )}

      <Sheet open={release} onClose={() => setRelease(false)} title="Détacher le boîtier ?">
        <p className="rule-text">Les appareils de cette maison sont retirés. Le QR code du boîtier permet ensuite de le relier à une autre maison.</p>
        <button
          className="btn danger block mt"
          onClick={async () => {
            try {
              await api(`${path}/hub`, { method: "DELETE" });
              await Promise.all([refresh(path), refresh("/homes")]);
              setRelease(false);
              toast("Boîtier détaché.");
            } catch (e) {
              toast(errorText(e), "err");
            }
          }}
        >
          <Icon name="link" size={20} /> Détacher
        </button>
      </Sheet>
    </Page>
  );
}
