/* Appels à l'API TES-HOME. Le cookie de session (HttpOnly) part tout seul ; rien n'est gardé dans le navigateur. */

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    public detail?: string,
  ) {
    super(code);
  }
}

/** Ce que l'API sait faire faire à chaque rôle (même liste que cloud/src/lib/access.ts). */
export const can = {
  editRules: (role?: string) => role === "owner" || role === "installer",
  editDevices: (role?: string) => role === "owner" || role === "installer",
  manageMembers: (role?: string) => role === "owner",
};

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown } = {}): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method: opts.method ?? (opts.body === undefined ? "GET" : "POST"),
    headers: opts.body === undefined ? {} : { "content-type": "application/json" },
    body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
    credentials: "same-origin",
  });
  const data = res.headers.get("content-type")?.includes("json") ? await res.json() : null;
  if (!res.ok) {
    if (res.status === 401 && typeof window !== "undefined" && !location.pathname.startsWith("/connexion")) {
      // Après la connexion, on revient sur la page demandée (ex. QR code du boîtier scanné).
      location.replace(`/connexion/?next=${encodeURIComponent(location.pathname + location.search)}`);
    }
    throw new ApiError(res.status, data?.error ?? "erreur", data?.detail);
  }
  return data as T;
}

/** Messages d'erreur compréhensibles pour le client. */
export function errorText(e: unknown): string {
  if (!(e instanceof ApiError)) return "Problème de connexion. Réessayez.";
  const m: Record<string, string> = {
    invalid_code: "Code incorrect ou expiré.",
    too_many_requests: "Trop d'essais. Patientez un peu.",
    hub_offline: "Le boîtier n'est pas connecté.",
    timeout: "Le boîtier n'a pas répondu.",
    invalid_serial_or_code: "Numéro de série ou code incorrect.",
    hub_already_claimed: "Ce boîtier est déjà relié à une maison.",
    home_has_hub: "Cette maison a déjà un boîtier.",
    forbidden: "Vous n'avez pas le droit de faire cela.",
    last_owner: "Il faut au moins un propriétaire.",
    unknown_devices: "Une règle vise un appareil qui n'existe plus.",
    invalid_body: "Valeurs incorrectes.",
    vbat_no_measure: "Le boîtier ne mesure pas encore la tension de la batterie.",
    vbat_out_of_range: "Valeur refusée : elle s'écarte de plus de 5 % de la mesure du boîtier. Vérifiez la lecture du multimètre.",
    no_hub: "Aucun boîtier relié à cette maison.",
  };
  return m[e.code] ?? `Erreur (${e.code}).`;
}

export const PRIORITIES: Record<number, string> = {
  1: "Essentiel",
  2: "Confort",
  3: "Gros consommateur",
  4: "Climatisation",
};

export interface Home {
  id: string;
  name: string;
  role: "owner" | "member" | "installer";
  hub_serial: string | null;
  hub_online: number | null;
}

export interface Device {
  id: string;
  hub_device_id: number;
  name: string;
  kind: "zigbee" | "tuya_wifi";
  model: string | null;
  priority: number;
  surplus_load: number;
  is_on: number | null;
  reachable: number;
}

export interface Latest {
  ts: number;
  valid: boolean;
  soc: number | null;
  /** D'où vient le pourcentage : convertisseur ou tension de la batterie. */
  soc_src?: "inverter" | "voltage" | null;
  /** Tension de la batterie mesurée par le boîtier. */
  battery_v?: number | null;
  grid: boolean | null;
  pv_w: number | null;
  load_w: number | null;
  battery_w: number | null;
}

