import type { Metadata, Viewport } from "next";
import { AppShell } from "@/components/AppShell";
import { Runtime } from "@/components/Runtime";
import "./globals.css";

export const metadata: Metadata = {
  title: "Smart Energy",
  description: "L'énergie de votre maison pendant les coupures de courant.",
  applicationName: "Smart Energy",
  manifest: "/manifest.webmanifest",
  icons: { icon: "/icons/icon.svg", apple: "/icons/apple-touch-icon.png" },
  appleWebApp: { capable: true, title: "Smart Energy", statusBarStyle: "default" },
  other: { "apple-mobile-web-app-capable": "yes" },
  formatDetection: { telephone: false },
};

// viewport-fit=cover : l'app va jusque sous l'encoche et la barre du bas, les marges de sécurité sont gérées en CSS.
export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f2f2f7" },
    { media: "(prefers-color-scheme: dark)", color: "#000000" },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <body>
        <Runtime />
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
