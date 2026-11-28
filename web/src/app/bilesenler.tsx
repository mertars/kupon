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
      <p className={s.meta}>
        Üretmek için: <code>{komut}</code>
      </p>
    </div>
  );
}

/** Tam uyarı metinleri (detay bölümlerinde). */
export function Uyarilar({ liste }: { liste: string[] }) {
  if (!liste.length) return null;
  return (
    <ul className={s.uyarilar}>
      {liste.map((u) => <li key={u}>{u}</li>)}
    </ul>
  );
}

/** Satırda gösterilen kısa uyarı etiketleri ("Az veri" gibi); metinler Python'dan gelir. */
export function UyariEtiketleri({ etiketler }: { etiketler?: string[] }) {
  if (!etiketler?.length) return null;
  return (
    <span className={s.etiketler}>
      {etiketler.map((e) => <span key={e} className={s.uyariEtiketi}>{e}</span>)}
    </span>
  );
}

export type Cubuk = { etiket: string; olasilik: number; oran?: number };

export function OlasilikCubuklari({ cubuklar }: { cubuklar: Cubuk[] }) {
  return (
    <div className={s.cubuklar}>
      {cubuklar.map((c) => (
        <div key={c.etiket} style={{ display: "contents" }}>
          <span className={s.cubukEtiket}>{c.etiket}</span>
          <span className={s.cubukIz} title={`${c.etiket}: ${yuzde(c.olasilik)}`}>
            <span className={s.cubukDolu} style={{ width: genislik(c.olasilik) }} />
          </span>
          <span className={s.cubukDeger}>{yuzde(c.olasilik)}</span>
          <span className={s.cubukOran}>{c.oran !== undefined ? oran(c.oran) : ""}</span>
        </div>
      ))}
    </div>
  );
}
