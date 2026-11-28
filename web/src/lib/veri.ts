/**
 * JSON köprüsünü okur: Python tarafı (`python -m kupon.kopru`) SQLite'tan
 * `data/export/*.json` üretir; arayüz yalnızca bu dosyaları okur.
 * Sunucu tarafında çalışır; tarayıcıya dosya yolu ya da anahtar gitmez.
 */
import "server-only";
import { readFile } from "node:fs/promises";
import path from "node:path";

export const SEMA_SURUMU = 2;

export type Zarf<T> = {
  sema: number;
  ad: string;
  olusturulma: string;
  kaynak: string;
  satir_sayisi: number;
  veri: T[];
  ust_bilgi?: Record<string, unknown>;
};

export type Okuma<T> =
  | { durum: "tamam"; zarf: Zarf<T> }
  | { durum: "yok"; yol: string }
  | { durum: "hata"; yol: string; mesaj: string };

export function exportDizini(): string {
  return process.env.KUPON_EXPORT_DIZINI ?? path.resolve(process.cwd(), "..", "data", "export");
}

export async function oku<T>(ad: string): Promise<Okuma<T>> {
  const yol = path.join(exportDizini(), `${ad}.json`);
  let metin: string;
  try {
    metin = await readFile(yol, "utf-8");
  } catch (e) {
    if ((e as NodeJS.ErrnoException).code === "ENOENT") return { durum: "yok", yol };
    return { durum: "hata", yol, mesaj: String(e) };
  }
  try {
    const zarf = JSON.parse(metin) as Zarf<T>;
    if (zarf.sema !== SEMA_SURUMU) {
      return { durum: "hata", yol, mesaj: `Şema sürümü ${zarf.sema}, beklenen ${SEMA_SURUMU}` };
    }
    return { durum: "tamam", zarf };
  } catch (e) {
    return { durum: "hata", yol, mesaj: `JSON okunamadı: ${String(e)}` };
  }
}

export type Sezon = {
  sezon: string;
  mac: number;
  hukmen: number;
  takim: number;
  ilk_tarih: string;
  son_tarih: string;
  gol_ort: number | null;
  ev_galibiyet_yuzde: number | null;
  beraberlik_yuzde: number | null;
  dep_galibiyet_yuzde: number | null;
  ust25_yuzde: number | null;
  oran_kapsam_yuzde: number | null;
};

export type SonMac = {
  mac_id: string;
  sezon: string;
  tarih: string;
  saat_kaynak: string | null;
  ev_takim: string;
  dep_takim: string;
  ms_ev_gol: number;
  ms_dep_gol: number;
  ms_sonuc: "1" | "X" | "2";
  oran_ort_1: number | null;
  oran_ort_x: number | null;
  oran_ort_2: number | null;
  au25_ort_ust: number | null;
  au25_ort_alt: number | null;
  hukmen: number;
  sorunlar: string | null;
};
