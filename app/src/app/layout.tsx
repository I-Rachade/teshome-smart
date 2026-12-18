import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TES-HOME SMART",
  description: "Gérez l'énergie de votre maison pendant les coupures de courant.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#0f5132" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <body>
        <header className="top">
          <a href="/" className="brand">
            TES-HOME <span>SMART</span>
          </a>
          <a href="/compte/" className="muted">
            Mon compte
          </a>
        </header>
        <main>{children}</main>
      </body>
    </html>
  );
}
