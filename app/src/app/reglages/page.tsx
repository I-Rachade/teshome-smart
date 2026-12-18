"use client";
import { useState } from "react";
import { useHome } from "@/components/AppShell";
import { Field, Page, Row, Section, Sheet, Switch, toast } from "@/components/ui";
import { api, can, errorText } from "@/lib/api";
import { type Dashboard } from "@/lib/energy";
import { useInstall } from "@/lib/install";
import { refresh, setHomeId, useApi } from "@/lib/store";

const ROLE = { owner: "Propriétaire", member: "Famille", installer: "Installateur" };

export default function Reglages() {
  const home = useHome()!;
  const { data: d } = useApi<Dashboard>(`/homes/${home.id}`);
  const me = useApi<{ user: { id: string; email: string } }>("/me").data?.user;
  const members = useApi<{ members: { id: string; notify: number }[] }>(`/homes/${home.id}/members`).data?.members;
  const notify = members?.find((m) => m.id === me?.id)?.notify === 1;
  const install = useInstall();
  const [sheet, setSheet] = useState<null | "home" | "ios" | "delete">(null);
  const owner = can.manageMembers(home.role);

  async function setNotify(v: boolean) {
    try {
      await api(`/homes/${home.id}/notify`, { method: "PUT", body: { notify: v } });
      await refresh(`/homes/${home.id}/members`);
      toast(v ? "Vous recevrez les alertes par e-mail." : "Alertes par e-mail coupées.");
    } catch (e) {
      toast(errorText(e), "err");
    }
  }

  return (
    <Page title="Réglages">
      <Section title={home.name}>
        <Row icon="home" title="Maison" subtitle={d?.home.battery_wh ? `Batterie de ${(d.home.battery_wh / 1000).toLocaleString("fr-FR")} kWh` : "Capacité de batterie à indiquer"} onClick={owner ? () => setSheet("home") : undefined} chevron={owner} />
        <Row icon="box" tint="#5e5ce6" title="Boîtier TES-HOME" subtitle={d?.hub ? `${d.hub.serial} · ${d.hub.online ? "en ligne" : "hors ligne"}` : "Pas encore relié"} href="/reglages/boitier/" />
        <Row icon="users" tint="#0a84ff" title="Accès" subtitle={`Vous : ${ROLE[home.role]}`} href="/reglages/acces/" />
      </Section>

      <Section title="Notifications" footer="Coupure, retour du courant, batterie faible et boîtier hors ligne. Les notifications sur le téléphone arrivent avec l'app Android et iPhone.">
        <Row icon="bell" tint="#e5372b" title="Alertes par e-mail" right={<Switch label="Alertes par e-mail" on={notify} disabled={!members} onChange={setNotify} />} />
      </Section>

      {!install.installed && (
        <Section title="Application" footer="Elle s'ouvre en plein écran, sans barre de navigateur, comme une app.">
          <Row
            icon="download"
            tint="#34c759"
            title="Ajouter à l'écran d'accueil"
            onClick={() => (install.canPrompt ? install.prompt() : setSheet("ios"))}
            chevron
          />
        </Section>
      )}

      <Section title="Compte">
        <Row icon="user" tint="#8e8e93" title={me?.email ?? "…"} />
        <Row
          icon="logout"
          tint="#8e8e93"
          title="Se déconnecter"
          onClick={async () => {
            await api("/auth/logout", { body: {} }).catch(() => {});
            setHomeId(null);
            location.replace("/connexion/");
          }}
        />
        <Row icon="trash" tint="#e5372b" title="Supprimer mon compte" danger onClick={() => setSheet("delete")} />
      </Section>
      <p className="note" style={{ textAlign: "center" }}>Smart Energy par TES-HOME</p>

      <Sheet open={sheet === "home"} onClose={() => setSheet(null)} title="Maison">
        {sheet === "home" && d && <HomeForm id={home.id} name={d.home.name} wh={d.home.battery_wh} onDone={() => setSheet(null)} />}
      </Sheet>
      <Sheet open={sheet === "ios"} onClose={() => setSheet(null)} title="Sur l'écran d'accueil">
        <ol className="rule-text" style={{ paddingLeft: 20, lineHeight: 1.8 }}>
          {install.ios ? (
            <>
              <li>Touchez <b>Partager</b> en bas de Safari.</li>
              <li>Choisissez <b>Sur l'écran d'accueil</b>.</li>
              <li>Touchez <b>Ajouter</b>.</li>
            </>
          ) : (
            <>
              <li>Ouvrez le menu du navigateur (⋮).</li>
              <li>Choisissez <b>Installer l'application</b> ou <b>Ajouter à l'écran d'accueil</b>.</li>
            </>
          )}
        </ol>
      </Sheet>
      <Sheet open={sheet === "delete"} onClose={() => setSheet(null)} title="Supprimer le compte">
        <p className="rule-text">Vos accès et vos sessions sont supprimés, ainsi que les maisons dont vous êtes le seul propriétaire et leur historique. C'est définitif.</p>
        <button
          className="btn danger block mt"
          onClick={async () => {
            try {
              await api("/me", { method: "DELETE" });
              setHomeId(null);
              location.replace("/connexion/");
            } catch (e) {
              toast(errorText(e), "err");
            }
          }}
        >
          Supprimer définitivement
        </button>
      </Sheet>
    </Page>
  );
}

function HomeForm({ id, name: n0, wh, onDone }: { id: string; name: string; wh: number | null; onDone: () => void }) {
  const [name, setName] = useState(n0);
  const [kwh, setKwh] = useState(wh ? String(wh / 1000) : "");
  async function save() {
    try {
      const v = Number(kwh.replace(",", "."));
      await api(`/homes/${id}`, { method: "PATCH", body: { name, ...(kwh ? { battery_wh: Math.round(v * 1000) } : {}) } });
      await Promise.all([refresh(`/homes/${id}`), refresh("/homes")]);
      toast("Maison enregistrée.");
      onDone();
    } catch (e) {
      toast(errorText(e), "err");
    }
  }
  return (
    <>
      <Field label="Nom">
        <input value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
      </Field>
      <Field label="Capacité de la batterie (kWh)">
        <input inputMode="decimal" placeholder="Ex. 10" value={kwh} onChange={(e) => setKwh(e.target.value)} />
      </Field>
      <p className="note" style={{ margin: "-6px 4px 16px" }}>Sert à calculer l'autonomie restante pendant une coupure.</p>
      <button className="btn primary block" disabled={!name.trim()} onClick={save}>
        Enregistrer
      </button>
    </>
  );
}
