-- Base D1 teshome-smart-db : comptes, maisons, boîtiers, appareils, règles, alertes, journal.
-- Les identifiants sont des chaînes aléatoires (jamais des numéros qui se suivent) pour qu'on ne puisse pas les deviner.
-- Les codes, jetons et clés de réclamation ne sont jamais stockés en clair : seulement leur empreinte.

CREATE TABLE users (
  id            TEXT PRIMARY KEY,
  email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
  name          TEXT,
  created_at    INTEGER NOT NULL,
  deleted_at    INTEGER
);

-- Codes de connexion à 6 chiffres envoyés par e-mail.
CREATE TABLE login_codes (
  email       TEXT PRIMARY KEY COLLATE NOCASE,
  code_hash   TEXT NOT NULL,
  expires_at  INTEGER NOT NULL,
  attempts    INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE sessions (
  token_hash  TEXT PRIMARY KEY,
  user_id     TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at  INTEGER NOT NULL,
  expires_at  INTEGER NOT NULL,
  user_agent  TEXT
);
CREATE INDEX sessions_user ON sessions(user_id);

-- Compteurs de limites d'essais (connexion, réclamation de boîtier...), par fenêtre de temps.
CREATE TABLE rate_limits (
  key         TEXT PRIMARY KEY,
  count       INTEGER NOT NULL,
  window_end  INTEGER NOT NULL
);

CREATE TABLE homes (
  id          TEXT PRIMARY KEY,
  name        TEXT NOT NULL,
  timezone    TEXT NOT NULL DEFAULT 'Africa/Lome',
  battery_wh  INTEGER,
  created_at  INTEGER NOT NULL
);

-- Rôles : owner (propriétaire), member (famille : commande sans changer les règles),
-- installer (installateur TES-HOME, accès limité dans le temps).
CREATE TABLE home_members (
  home_id     TEXT NOT NULL REFERENCES homes(id) ON DELETE CASCADE,
  user_id     TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role        TEXT NOT NULL CHECK (role IN ('owner', 'member', 'installer')),
  expires_at  INTEGER,
  notify      INTEGER NOT NULL DEFAULT 1,
  created_at  INTEGER NOT NULL,
  PRIMARY KEY (home_id, user_id)
);
CREATE INDEX home_members_user ON home_members(user_id);

-- Boîtiers. Enregistrés en usine (clé publique ECDSA P-256 du boîtier), puis réclamés par le client
-- avec le code imprimé dans le QR code du boîtier.
CREATE TABLE hubs (
  serial            TEXT PRIMARY KEY,
  public_key        TEXT NOT NULL,
  claim_code_hash   TEXT NOT NULL,
  home_id           TEXT REFERENCES homes(id) ON DELETE SET NULL,
  firmware          TEXT,
  online            INTEGER NOT NULL DEFAULT 0,
  last_seen_at      INTEGER,
  revoked_at        INTEGER,
  created_at        INTEGER NOT NULL
);
CREATE INDEX hubs_home ON hubs(home_id);

-- Appareils pilotés par le boîtier (Tuya Zigbee, Tuya WiFi).
CREATE TABLE devices (
  id            TEXT PRIMARY KEY,
  home_id       TEXT NOT NULL REFERENCES homes(id) ON DELETE CASCADE,
  hub_device_id INTEGER NOT NULL,
  name          TEXT NOT NULL,
  kind          TEXT NOT NULL CHECK (kind IN ('zigbee', 'tuya_wifi')),
  model         TEXT,
  priority      INTEGER NOT NULL DEFAULT 2 CHECK (priority BETWEEN 1 AND 4),
  surplus_load  INTEGER NOT NULL DEFAULT 0,
  is_on         INTEGER,
  reachable     INTEGER NOT NULL DEFAULT 1,
  updated_at    INTEGER NOT NULL,
  UNIQUE (home_id, hub_device_id)
);

-- Une ligne par maison : la règle standard et les règles du client, en JSON validé par l'API.
CREATE TABLE rule_sets (
  home_id     TEXT PRIMARY KEY REFERENCES homes(id) ON DELETE CASCADE,
  version     INTEGER NOT NULL,
  body        TEXT NOT NULL,
  updated_by  TEXT,
  updated_at  INTEGER NOT NULL
);

-- Dernière mesure et historique (une mesure par minute au plus).
CREATE TABLE telemetry (
  home_id     TEXT NOT NULL REFERENCES homes(id) ON DELETE CASCADE,
  ts          INTEGER NOT NULL,
  soc         INTEGER,
  grid        INTEGER,
  pv_w        INTEGER,
  load_w      INTEGER,
  battery_w   INTEGER,
  PRIMARY KEY (home_id, ts)
);

CREATE TABLE alerts (
  id          TEXT PRIMARY KEY,
  home_id     TEXT NOT NULL REFERENCES homes(id) ON DELETE CASCADE,
  kind        TEXT NOT NULL,
  message     TEXT NOT NULL,
  created_at  INTEGER NOT NULL,
  read_at     INTEGER
);
CREATE INDEX alerts_home ON alerts(home_id, created_at DESC);

-- Journal de toutes les commandes et changements : qui, quoi, quand, d'où.
CREATE TABLE audit_log (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  ts          INTEGER NOT NULL,
  actor       TEXT NOT NULL,
  home_id     TEXT,
  action      TEXT NOT NULL,
  detail      TEXT,
  ip          TEXT
);
CREATE INDEX audit_home ON audit_log(home_id, ts DESC);

-- Profils Felicity (registres Modbus par famille de modèles), envoyés aux boîtiers.
CREATE TABLE felicity_profiles (
  name        TEXT PRIMARY KEY,
  body        TEXT NOT NULL,
  updated_at  INTEGER NOT NULL
);
