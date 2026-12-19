# teshome-smart-api (Cloudflare Workers)

Un seul Worker sert :

- l'API (`/api/...`) : comptes, maisons, membres, boîtiers, appareils, règles, alertes, historique, journal ;
- la liaison des boîtiers (`/hub/connect`), un Durable Object par boîtier (voir `docs/protocole-cloud.md`) ;
- le site web (`app/out`, Next.js exporté en fichiers statiques).

Base D1 `teshome-smart-db` (`migrations/`), e-mails par Cloudflare Email Service (binding `EMAIL`).

## Développer

```bash
cd app && npm ci && npm run build        # site web → app/out
cd ../cloud && npm ci
cp .dev.vars.example .dev.vars           # secrets de développement (jamais dans Git)
npx wrangler d1 migrations apply teshome-smart-db --local
npm run dev                              # http://localhost:8787 ; le code de connexion s'affiche dans le terminal
```

Boîtier simulé (sans matériel) :

```bash
node scripts/simulateur-boitier.mjs init TH-DEV-0001     # affiche la commande d'enregistrement et le code du QR
node scripts/simulateur-boitier.mjs run  TH-DEV-0001     # touche c : coupure / retour du réseau
```

## Tester

```bash
npm run typecheck && npm test
```

Les tests d'intégration font tourner le vrai Worker dans Miniflare (D1 + Durable Object) : connexion,
isolation entre clients, rôles, réclamation du boîtier, signature du boîtier, alertes de coupure, commandes.

## Premier déploiement (à faire par Rachade)

L'app **Smart Energy** et son back-office sont servis par ce Worker sur `https://cloud.tes-home.com`
(la zone `tes-home.com` doit être sur le même compte Cloudflare ; le DNS et le certificat sont créés au déploiement).

1. `npx wrangler d1 create teshome-smart-db` puis copier l'identifiant dans `wrangler.jsonc`.
2. `npx wrangler d1 migrations apply teshome-smart-db --remote`
3. `openssl rand -hex 32 | npx wrangler secret put OTP_PEPPER`
4. Activer Cloudflare Email Service pour `tes-home.com` (expéditeur `MAIL_FROM`).
5. Back-office (Zero Trust), propre à Smart Energy et séparé du back-office principal de TES-HOME :
   1. Zero Trust > Access > Applications > Add an application > Self-hosted.
   2. Nom « Smart Energy back-office », domaines : `cloud.tes-home.com/admin` et `cloud.tes-home.com/api/admin`.
   3. Règle Allow : les e-mails de l'équipe Smart Energy seulement (pas un groupe « toute l'équipe TES-HOME »).
   4. Copier l'« Application Audience (AUD) Tag » dans `ACCESS_AUD` et l'adresse de l'équipe
      (`<équipe>.cloudflareaccess.com`, sans `https://`) dans `ACCESS_TEAM_DOMAIN` (`wrangler.jsonc`).
   5. `npx wrangler secret put ADMIN_EMAILS` : les mêmes e-mails, séparés par des virgules.
   Le Worker revérifie le jeton Access (signature, audience, émetteur, expiration) **et** l'e-mail sur cette liste,
   pour les pages `/admin` comme pour l'API. Un réglage manquant ferme le back-office au lieu de l'ouvrir.
6. `cd ../app && npm ci && npm run build`, puis dans `cloud` : `npm run deploy`.

Pour ajouter quelqu'un à l'équipe : l'ajouter à la règle Access **et** à `ADMIN_EMAILS`.

## Sécurité

| Risque | Parade |
| --- | --- |
| Vol de session | Jeton aléatoire 256 bits, cookie `__Host-` HttpOnly Secure SameSite=Strict, empreinte seule en base, 30 jours |
| Deviner un code de connexion | 6 chiffres, 10 min, 5 essais, 5 demandes par heure et par e-mail, 20 par IP ; code haché avec un secret |
| CSRF | SameSite=Strict, JSON obligatoire, contrôle de l'en-tête Origin |
| Accès à la maison d'un autre client | Rôle vérifié à chaque requête ; une maison étrangère répond 404 |
| Installateur qui garde l'accès | Accès installateur limité à 30 jours au plus, supprimé à expiration |
| Faux boîtier | Signature ECDSA P-256 d'un nonce aléatoire ; clé privée jamais hors du boîtier ; révocation |
| Réclamer le boîtier d'un voisin | Code secret du QR code (empreinte seule en base), un seul propriétaire, 10 essais par heure |
| Boîtier qui inonde le cloud | Messages validés (schéma strict), 16 Ko, 60 messages / 10 s |
| Back-office exposé | Cloudflare Access (Zero Trust) + jeton Access revérifié dans le Worker + liste `ADMIN_EMAILS` ; pages et API ; fermé si non configuré |
| QR code du boîtier | Code de 100 bits tiré au hasard dans le navigateur de l'atelier ; le serveur n'en garde que l'empreinte, l'étiquette ne peut pas être réaffichée |
| Traçabilité | Journal de chaque commande et changement (qui, quoi, quand, IP) |
| Données personnelles | Historique gardé 90 jours, suppression du compte depuis l'app |
| Fuite de secrets | Secrets Cloudflare uniquement, Gitleaks sur chaque PR |
