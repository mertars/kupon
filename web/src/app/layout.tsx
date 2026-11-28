import type { Metadata } from "next";
import "@fontsource/ibm-plex-sans/400.css";
import "@fontsource/ibm-plex-sans/500.css";
import "@fontsource/ibm-plex-sans/600.css";
import "@fontsource/barlow-condensed/600.css";
import "@fontsource/barlow-condensed/700.css";
import "./globals.css";
import { Suspense } from "react";
import { Gezinme, GezinmeYedek } from "./gezinme";
import s from "./ortak.module.css";

export const metadata: Metadata = {
  title: "Kupon",
  description: "Süper Lig ve Şampiyonlar Ligi: piyasa olasılıkları ve kupon hesabı",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="tr">
      <body>
        <header className={s.manset}>
          <div className={s.mansetIc}>
            <span className={s.logo}>KUPON</span>
            <Suspense fallback={<GezinmeYedek />}>
              <Gezinme />
            </Suspense>
            <span className={s.mansetNot}>Süper Lig · Şampiyonlar Ligi · piyasa olasılıkları</span>
          </div>
        </header>
        <main className={s.sayfa}>{children}</main>
        <footer className={s.altBilgi}>
          Olasılıklar bahis piyasasının marjsız (Shin) olasılıklarıdır; tahmindir. Kayıp her zaman mümkündür.
        </footer>
      </body>
    </html>
  );
}
