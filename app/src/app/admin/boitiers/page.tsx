"use client";
import Link from "next/link";
import { useMemo, useState } from "react";
import { AdminPage, fmtDate, Pill } from "@/components/AdminShell";
import { Icon } from "@/components/Icon";
import { Logo } from "@/components/AppShell";
import { QrCode } from "@/components/QrCode";
import { Field, Segmented, Sheet, Skeleton, toast } from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { ago } from "@/lib/energy";
import { refresh, useApi } from "@/lib/store";

type Hub = { serial: string; home_id: string | null; home: string | null; firmware: string | null; online: number; last_seen_at: number | null; revoked_at: number | null; created_at: number };
type Filter = "all" | "online" | "offline" | "stock" | "revoked";

/** Code de réclamation : 20 caractères base32 tirés au hasard dans le navigateur (100 bits). */
function newClaimCode(): string {
  const a = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  return [...crypto.getRandomValues(new Uint8Array(20))].map((b) => a[b & 31]).join("");
}

export default function Boitiers() {
  const { data } = useApi<{ hubs: Hub[] }>("/admin/hubs", 30_000);
  const [filter, setFilter] = useState<Filter>("all");
  const [q, setQ] = useState("");
  const [add, setAdd] = useState(false);
  const [label, setLabel] = useState<{ serial: string; code: string } | null>(null);
  const [revoke, setRevoke] = useState<Hub | null>(null);

  const list = useMemo(() => {
    const s = q.trim().toUpperCase();
    return (data?.hubs ?? []).filter((h) => {
      if (s && !h.serial.includes(s) && !(h.home ?? "").toUpperCase().includes(s)) return false;
      if (filter === "online") return h.online === 1 && !h.revoked_at;
      if (filter === "offline") return !h.online && h.home_id && !h.revoked_at;
      if (filter === "stock") return !h.home_id && !h.revoked_at;
      if (filter === "revoked") return !!h.revoked_at;
      return true;
    });
  }, [data, filter, q]);

  return (
    <AdminPage
      title="Boîtiers"
      sub="Enregistrement en atelier, étiquettes QR, blocage d'un boîtier perdu ou volé."
      action={<button className="btn primary" onClick={() => setAdd(true)}><Icon name="plus" size={18} /> Enregistrer un boîtier</button>}
    >
      <div className="toolbar">
        <div className="search">
          <Icon name="box" size={18} />
          <input type="search" placeholder="TH-0001 ou nom de maison" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <Segmented<Filter>
          value={filter}
          onChange={setFilter}
          options={[
            { value: "all", label: "Tous" },
            { value: "online", label: "En ligne" },
            { value: "offline", label: "Hors ligne" },
            { value: "stock", label: "En stock" },
            { value: "revoked", label: "Bloqués" },
          ]}
        />
      </div>
      <section className="card-block">
        {!data ? (
          <Skeleton h={200} />
        ) : (
          <table className="table">
            <thead><tr><th>Numéro</th><th>Maison</th><th>État</th><th>Firmware</th><th>Fabriqué</th><th /></tr></thead>
            <tbody>
              {list.map((h) => (
                <tr key={h.serial}>
                  <td className="mono">{h.serial}</td>
                  <td>{h.home_id ? <Link href={`/admin/maison/?id=${h.home_id}`}>{h.home}</Link> : <span className="muted">en stock</span>}</td>
                  <td>
                    {h.revoked_at ? <Pill tone="bad">bloqué</Pill> : h.online ? <Pill tone="ok">en ligne</Pill> : h.home_id ? <Pill tone="warn">{h.last_seen_at ? `vu ${ago(h.last_seen_at)}` : "jamais vu"}</Pill> : <Pill tone="muted">–</Pill>}
                  </td>
                  <td className="mono">{h.firmware ?? "–"}</td>
                  <td className="nowrap">{fmtDate(h.created_at)}</td>
                  <td className="right">{!h.revoked_at && <button className="btn small danger" onClick={() => setRevoke(h)}>Bloquer</button>}</td>
                </tr>
              ))}
              {list.length === 0 && <tr><td colSpan={6} className="muted">Aucun boîtier.</td></tr>}
            </tbody>
          </table>
        )}
      </section>

      <Register open={add} onClose={() => setAdd(false)} onDone={(l) => { setAdd(false); setLabel(l); }} />
      <Sheet open={!!label} onClose={() => setLabel(null)} title="Étiquette du boîtier">
        {label && <Label {...label} />}
      </Sheet>
      <Sheet open={!!revoke} onClose={() => setRevoke(null)} title="Bloquer ce boîtier ?">
        {revoke && (
          <div className="sheet-form">
            <p>
              <b className="mono">{revoke.serial}</b>{revoke.home ? ` (${revoke.home})` : ""} sera déconnecté tout de suite et ne pourra plus jamais se connecter.
              À faire pour un boîtier perdu, volé ou dont la clé a fuité. Le client garde ses règles : le boîtier continue de les appliquer hors ligne.
            </p>
            <button
              className="btn danger block"
              onClick={async () => {
                try {
                  await api(`/admin/hubs/${encodeURIComponent(revoke.serial)}/revoke`, { body: {} });
                  await refresh("/admin/hubs");
                  toast("Boîtier bloqué.");
                } catch (x) {
                  toast(errorText(x), "err");
                }
                setRevoke(null);
              }}
            >
              Bloquer définitivement
            </button>
          </div>
        )}
      </Sheet>
    </AdminPage>
  );
}

function Register({ open, onClose, onDone }: { open: boolean; onClose: () => void; onDone: (l: { serial: string; code: string }) => void }) {
  const [serial, setSerial] = useState("");
  const [key, setKey] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    const code = newClaimCode();
    const s = serial.trim().toUpperCase();
    try {
      await api("/admin/hubs", { body: { serial: s, public_key: key.trim(), claim_code: code } });
      await refresh("/admin/hubs");
      setSerial("");
      setKey("");
      onDone({ serial: s, code });
    } catch (x) {
      const m = x instanceof Error && x.message === "serial_exists" ? "Ce numéro existe déjà." : x instanceof Error && x.message === "invalid_public_key" ? "Clé publique invalide." : errorText(x);
      toast(m, "err");
    } finally {
      setBusy(false);
    }
  }
  return (
    <Sheet open={open} onClose={onClose} title="Enregistrer un boîtier">
      <form className="sheet-form" onSubmit={submit}>
        <Field label="Numéro de série">
          <input required placeholder="TH-0001" autoCapitalize="characters" value={serial} onChange={(e) => setSerial(e.target.value)} />
        </Field>
        <Field label="Clé publique du boîtier (affichée par l'outil d'atelier)">
          <textarea required rows={4} className="mono" placeholder="MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAE…" value={key} onChange={(e) => setKey(e.target.value)} />
        </Field>
        <p className="muted small">
          Le code secret du QR code est tiré au hasard ici, dans votre navigateur. Le serveur n'en garde que l'empreinte : imprimez l'étiquette tout de suite,
          elle ne pourra plus être réaffichée.
        </p>
        <button className="btn primary block" disabled={busy}>Enregistrer et créer l'étiquette</button>
      </form>
    </Sheet>
  );
}

/** Étiquette à coller sous le boîtier. Scanner le QR ouvre l'app avec numéro et code déjà remplis. */
function Label({ serial, code }: { serial: string; code: string }) {
  const url = `${location.origin}/reglages/boitier/?serial=${encodeURIComponent(serial)}&code=${encodeURIComponent(code)}`;
  return (
    <div className="sheet-form">
      <div className="label-print" id="etiquette">
        <div className="label-head"><Logo size={28} /><b>Smart Energy</b></div>
        <QrCode text={url} size={170} />
        <div className="label-serial">{serial}</div>
        <div className="label-code">{code.match(/.{1,4}/g)?.join(" ")}</div>
        <div className="label-hint">Scannez pour relier le boîtier à votre maison</div>
      </div>
      <button className="btn primary block" onClick={() => window.print()}><Icon name="download" size={18} /> Imprimer l'étiquette</button>
      <p className="muted small">Ce code n'est plus affiché après fermeture. En cas de perte de l'étiquette, bloquez le boîtier et enregistrez-le à nouveau avec une nouvelle clé.</p>
    </div>
  );
}
