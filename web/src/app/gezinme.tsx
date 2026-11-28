"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import s from "./ortak.module.css";

const BAGLANTILAR = [
  { href: "/", ad: "Kuponlar" },
  { href: "/maclar", ad: "Maçlar" },
  { href: "/oranlarim", ad: "Oranlarım" },
] as const;

/** Suspense yedeği: aynı bağlantılar, etkin sayfa vurgusu olmadan. */
export function GezinmeYedek() {
  return (
    <nav className={s.gezinme}>
      {BAGLANTILAR.map((b) => <Link key={b.href} href={b.href}>{b.ad}</Link>)}
    </nav>
  );
}

export function Gezinme() {
  const yol = usePathname();
  return (
    <nav className={s.gezinme}>
      {BAGLANTILAR.map((b) => {
        const aktif = b.href === "/" ? yol === "/" : yol.startsWith(b.href) || (b.href === "/maclar" && yol.startsWith("/mac/"));
        return (
          <Link key={b.href} href={b.href} className={aktif ? s.aktif : undefined} aria-current={aktif ? "page" : undefined}>
            {b.ad}
          </Link>
        );
      })}
    </nav>
  );
}
