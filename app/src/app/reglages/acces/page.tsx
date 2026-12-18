"use client";
import { useState } from "react";
import { useHome } from "@/components/AppShell";
import { Field, Page, Row, Section, Segmented, Sheet, toast } from "@/components/ui";
import { api, can, errorText } from "@/lib/api";
import { refresh, useApi } from "@/lib/store";

interface Member {
  id: string;
  email: string;
  role: "owner" | "member" | "installer";
  expires_at: number | null;
}
const ROLE = { owner: "Propriétaire", member: "Famille", installer: "Installateur" };
const HINT = {
  member: "Allume et éteint les appareils, voit les alertes. Ne change pas les règles.",
  installer: "Installateur TES-HOME : règles, appareils et boîtier, pendant quelques jours seulement.",
  owner: "Tous les droits, y compris donner des accès et supprimer la maison.",
};

export default function Acces() {
  const home = useHome()!;
  const path = `/homes/${home.id}/members`;
  const { data } = useApi<{ members: Member[] }>(path);
  const owner = can.manageMembers(home.role);
  const [invite, setInvite] = useState(false);
  const [sel, setSel] = useState<Member | null>(null);

  return (
    <Page title="Accès" back="/reglages/">
      <Section footer="Chaque personne se connecte avec sa propre adresse e-mail.">
        {data?.members.map((m) => (
          <Row
            key={m.id}
            icon="user"
            tint={m.role === "owner" ? "#0f6b3f" : m.role === "installer" ? "#ff9f0a" : "#0a84ff"}
            title={m.email}
            subtitle={`${ROLE[m.role]}${m.expires_at ? ` · jusqu'au ${new Date(m.expires_at).toLocaleDateString("fr-FR")}` : ""}`}
            onClick={owner && m.role !== "owner" ? () => setSel(m) : undefined}
            chevron={owner && m.role !== "owner"}
          />
        ))}
      </Section>
      {owner && (
        <button className="btn tinted block" onClick={() => setInvite(true)}>
          Donner un accès
        </button>
      )}

      <Sheet open={invite} onClose={() => setInvite(false)} title="Donner un accès">
        {invite && <InviteForm homeId={home.id} onDone={() => setInvite(false)} />}
      </Sheet>
      <Sheet open={!!sel} onClose={() => setSel(null)} title={sel?.email}>
        <button
          className="btn danger block"
          onClick={async () => {
            try {
              await api(`${path}/${sel!.id}`, { method: "DELETE" });
              await refresh(path);
              setSel(null);
              toast("Accès retiré.");
            } catch (e) {
              toast(errorText(e), "err");
            }
          }}
        >
          Retirer l'accès
        </button>
      </Sheet>
    </Page>
  );
}

function InviteForm({ homeId, onDone }: { homeId: string; onDone: () => void }) {
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<"member" | "installer" | "owner">("member");
  const [days, setDays] = useState(7);
  async function send(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api(`/homes/${homeId}/members`, { body: role === "installer" ? { email, role, days } : { email, role } });
      await refresh(`/homes/${homeId}/members`);
      toast("Accès donné.");
      onDone();
    } catch (x) {
      toast(errorText(x), "err");
    }
  }
  return (
    <form onSubmit={send}>
      <Field label="Adresse e-mail">
        <input type="email" required inputMode="email" autoCapitalize="none" value={email} onChange={(e) => setEmail(e.target.value)} />
      </Field>
      <Segmented value={role} onChange={setRole} options={[{ value: "member", label: "Famille" }, { value: "installer", label: "Installateur" }, { value: "owner", label: "Propriétaire" }]} />
      <p className="note" style={{ margin: "8px 4px 16px" }}>{HINT[role]}</p>
      {role === "installer" && (
        <Field label="Nombre de jours (30 au plus)">
          <input type="number" min={1} max={30} value={days} onChange={(e) => setDays(Number(e.target.value))} />
        </Field>
      )}
      <button className="btn primary block">Donner l'accès</button>
    </form>
  );
}
