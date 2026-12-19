// Construit le Worker une fois avant les tests d'intégration (même bundle que le déploiement).
import { execFileSync } from "node:child_process";
import { mkdirSync, existsSync, writeFileSync } from "node:fs";

export default function setup() {
  if (!existsSync("../app/out")) {
    mkdirSync("../app/out", { recursive: true });
    writeFileSync("../app/out/index.html", "<!doctype html><title>test</title>");
  }
  execFileSync("npx", ["wrangler", "deploy", "--dry-run", "--outdir", "dist"], {
    stdio: "ignore",
    env: { ...process.env, WRANGLER_SEND_METRICS: "false" },
  });
}
