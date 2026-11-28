import type { Okuma } from "@/lib/veri";
import { genislik, oran, yuzde } from "@/lib/bicim";
import s from "./ortak.module.css";

export function Eksik({ okuma, komut }: { okuma: Exclude<Okuma<unknown, unknown>, { durum: "tamam" }>; komut: string }) {
  return (
    <div className={s.eksik}>
      <p>
        {okuma.durum === "yok" ? "Veri dosyası yok: " : "Veri okunamadı: "}
        <code>{okuma.yol}</code>
        {okuma.durum === "hata" && <> — {okuma.mesaj}</>}
      </p>
      <p className={s.kucuk}>
        Üretmek için: <code>{komut}</code>
      </p>
    </div>
  );
}

export function Uyarilar({ liste }: { liste: string[] }) {
  if (!liste.length) return null;
  return (
    <ul className={s.uyarilar}>
      {liste.map((u) => (
        <li key={u}>{u}</li>
      ))}
    </ul>
  );
}

export type Cubuk = { etiket: string; olasilik: number; oran?: number; ek?: string };

export function OlasilikCubuklari({ cubuklar }: { cubuklar: Cubuk[] }) {
  return (
    <div className={s.cubuklar} role="table">
      {cubuklar.map((c) => (
        <div key={c.etiket} role="row" style={{ display: "contents" }}>
          <span className={s.cubukEtiket} role="cell">{c.etiket}</span>
          <span className={s.cubukIz} role="cell" title={`${c.etiket}: ${yuzde(c.olasilik)}`}>
            <span className={s.cubukDolu} style={{ display: "block", width: genislik(c.olasilik) }} />
          </span>
          <span className={s.cubukDeger} role="cell">{yuzde(c.olasilik)}</span>
          <span className={s.cubukOran} role="cell">{c.oran !== undefined ? `oran ${oran(c.oran)}` : c.ek ?? ""}</span>
        </div>
      ))}
    </div>
  );
}
