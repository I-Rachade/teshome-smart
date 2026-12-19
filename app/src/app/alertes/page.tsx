"use client";
import { useEffect } from "react";
import { useHome } from "@/components/AppShell";
import { type IconName } from "@/components/Icon";
import { Empty, Page, Row, Section, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { ago } from "@/lib/energy";
import { useApi } from "@/lib/store";

interface Alert {
  id: string;
  kind: string;
  message: string;
  created_at: number;
  read_at: number | null;
}

const KIND: Record<string, { icon: IconName; tint: string }> = {
  grid_lost: { icon: "bolt", tint: "#e5372b" },
  grid_back: { icon: "bolt", tint: "#34c759" },
  low_battery: { icon: "battery", tint: "#ff9f0a" },
  hub_offline: { icon: "wifi", tint: "#8e8e93" },
  hub_online: { icon: "wifi", tint: "#34c759" },
  rule: { icon: "rules", tint: "#0a84ff" },
};

function dayLabel(ts: number) {
  const d = new Date(ts);
  const today = new Date();
  const y = new Date(Date.now() - 86_400_000);
  if (d.toDateString() === today.toDateString()) return "Aujourd'hui";
  if (d.toDateString() === y.toDateString()) return "Hier";
  return d.toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" });
}

export default function Alertes() {
  const home = useHome()!;
  const path = `/homes/${home.id}/alerts`;
  const { data, reload } = useApi<{ alerts: Alert[] }>(path, 15_000);

  // Ouvrir l'onglet marque les alertes comme lues (le point rouge disparaît au prochain passage).
  useEffect(() => {
    if (data?.alerts.some((a) => !a.read_at)) {
      const t = setTimeout(() => api(`${path}/read`, { body: {} }).then(reload).catch(() => {}), 1500);
      return () => clearTimeout(t);
    }
  }, [data, path, reload]);

  const days = new Map<string, Alert[]>();
  for (const a of data?.alerts ?? []) {
    const k = dayLabel(a.created_at);
    days.set(k, [...(days.get(k) ?? []), a]);
  }

  return (
    <Page title="Alertes">
      {!data ? (
        <Skeleton h={200} r={12} />
      ) : data.alerts.length === 0 ? (
        <Empty icon="bell" title="Aucune alerte" text="Vous serez prévenu ici et par e-mail en cas de coupure, de batterie faible ou si le boîtier ne répond plus." />
      ) : (
        [...days].map(([day, list]) => (
          <Section key={day} title={day}>
            {list.map((a) => {
              const k = KIND[a.kind] ?? KIND.rule!;
              return (
                <Row
                  key={a.id}
                  icon={k.icon}
                  tint={k.tint}
                  title={<span style={{ fontWeight: a.read_at ? 400 : 600 }}>{a.message}</span>}
                  subtitle={`${new Date(a.created_at).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })} · ${ago(a.created_at)}`}
                />
              );
            })}
          </Section>
        ))
      )}
    </Page>
  );
}
