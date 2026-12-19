"use client";
/* Service worker (fichiers de l'app gardés sur le téléphone, page hors ligne) et bandeau « hors ligne ». */
import { useEffect, useState } from "react";

export function Runtime() {
  const [offline, setOffline] = useState(false);
  useEffect(() => {
    if ("serviceWorker" in navigator && location.protocol === "https:") {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
    const on = () => setOffline(!navigator.onLine);
    on();
    window.addEventListener("online", on);
    window.addEventListener("offline", on);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", on);
    };
  }, []);
  return offline ? <div className="offline-bar">Pas d'internet. Le boîtier continue d'appliquer vos règles.</div> : null;
}
