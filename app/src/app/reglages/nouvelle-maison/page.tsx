"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Field, Page, toast } from "@/components/ui";
import { api, errorText } from "@/lib/api";
import { refresh, setHomeId } from "@/lib/store";

export default function NouvelleMaison() {
  const router = useRouter();
  const [name, setName] = useState("");
  async function create(e: React.FormEvent) {
    e.preventDefault();
    try {
      const r = await api<{ id: string }>("/homes", { body: { name } });
      await refresh("/homes");
      setHomeId(r.id);
      toast("Maison ajoutée.");
      router.replace("/reglages/boitier/");
    } catch (x) {
      toast(errorText(x), "err");
    }
  }
  return (
    <Page title="Nouvelle maison" back="/">
      <form onSubmit={create}>
        <Field label="Nom">
          <input required maxLength={80} autoFocus placeholder="Ex. Villa Kpalimé" value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <button className="btn primary block" disabled={!name.trim()}>
          Ajouter
        </button>
      </form>
    </Page>
  );
}
