export interface Env {
  DB: D1Database;
  HUBS: DurableObjectNamespace;
  ASSETS: Fetcher;
  EMAIL?: SendEmail;
  APP_ORIGIN: string;
  MAIL_FROM: string;
  /** ex. "tes-home.cloudflareaccess.com" : équipe Cloudflare Access qui protège /api/admin. */
  ACCESS_TEAM_DOMAIN: string;
  /** Audience (AUD) de l'application Access /api/admin. */
  ACCESS_AUD: string;
  TELEMETRY_RETENTION_DAYS: string;
  /** Secret : sert à hacher les codes de connexion. */
  OTP_PEPPER: string;
  /** Développement local seulement : "1" écrit le code de connexion dans le journal au lieu de l'envoyer. */
  DEV_LOG_CODES?: string;
  /** Secret : e-mails de l'équipe SMART autorisés dans le back-office, séparés par des virgules. */
  ADMIN_EMAILS?: string;
}
