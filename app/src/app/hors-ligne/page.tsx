"use client";
/* Page montrée par le service worker quand le téléphone n'a pas de réseau. */
import { Logo } from "@/components/AppShell";

export default function HorsLigne() {
  return (
    <div className="offline">
      <div>
        <Logo size={64} />
        <h1>Pas de connexion</h1>
        <p>Votre boîtier continue de gérer la maison tout seul. Reconnectez-vous à Internet pour le piloter.</p>
        <button className="btn primary" onClick={() => location.reload()}>Réessayer</button>
      </div>
    </div>
  );
}
