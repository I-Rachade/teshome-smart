"use client";
/* Installation sur l'écran d'accueil (Android, Chrome, Edge) ; sur iPhone, l'app explique « Partager → Sur l'écran d'accueil ». */
import { useSyncExternalStore } from "react";

type InstallEvent = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> };
let deferred: InstallEvent | null = null;
const ls = new Set<() => void>();
if (typeof window !== "undefined") {
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferred = e as InstallEvent;
    ls.forEach((l) => l());
  });
  window.addEventListener("appinstalled", () => {
    deferred = null;
    ls.forEach((l) => l());
  });
}

export function useInstall() {
  const ev = useSyncExternalStore(
    (l) => {
      ls.add(l);
      return () => ls.delete(l);
    },
    () => deferred,
    () => null,
  );
  const standalone = typeof window !== "undefined" && (matchMedia("(display-mode: standalone)").matches || (navigator as { standalone?: boolean }).standalone === true);
  const ios = typeof navigator !== "undefined" && /iphone|ipad|ipod/i.test(navigator.userAgent);
  return {
    installed: standalone,
    canPrompt: !!ev,
    ios,
    prompt: async () => {
      if (!deferred) return;
      await deferred.prompt();
      deferred = null;
      ls.forEach((l) => l());
    },
  };
}
