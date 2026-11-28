/**
 * JSON köprüsü: Python tarafı `data/export/*.json` dosyalarını üretir,
 * arayüz yalnızca bunları okur. Arayüzde sayı hesaplanmaz; her sayı JSON'dan gelir.
 */
import "server-only";
import { readFile } from "node:fs/promises";
import path from "node:path";

export const SEMA_SURUMU = 2;

export type Zarf<T, U = Record<string, unknown>> = {
  sema: number;
  ad: string;
  olusturulma: string;
  kaynak: string;
  satir_sayisi: number;
  veri: T[];
  ust_bilgi?: U;
};

export type Okuma<T, U = Record<string, unknown>> =
  | { durum: "tamam"; zarf: Zarf<T, U> }
  | { durum: "yok"; yol: string }
  | { durum: "hata"; yol: string; mesaj: string };

export function kokDizin(): string {
  return path.resolve(process.cwd(), "..");
}

export function exportDizini(): string {
  return process.env.KUPON_EXPORT_DIZINI ?? path.join(kokDizin(), "data", "export");
}

export async function oku<T, U = Record<string, unknown>>(ad: string): Promise<Okuma<T, U>> {
  const yol = path.join(exportDizini(), `${ad}.json`);
  let metin: string;
  try {
    metin = await readFile(yol, "utf-8");
  } catch (e) {
    if ((e as NodeJS.ErrnoException).code === "ENOENT") return { durum: "yok", yol };
    return { durum: "hata", yol, mesaj: String(e) };
  }
  try {
    const zarf = JSON.parse(metin) as Zarf<T, U>;
    if (zarf.sema !== SEMA_SURUMU) {
      return { durum: "hata", yol, mesaj: `Şema sürümü ${zarf.sema}, beklenen ${SEMA_SURUMU}` };
    }
    return { durum: "tamam", zarf };
  } catch (e) {
    return { durum: "hata", yol, mesaj: `JSON okunamadı: ${String(e)}` };
  }
}

// ------------------------------------------------------------------ eski sayfa (sezonlar)

export type Sezon = {
  sezon: string;
  mac: number;
  hukmen: number;
  takim: number;
  gol_ort: number | null;
  ev_galibiyet_yuzde: number | null;
  beraberlik_yuzde: number | null;
  dep_galibiyet_yuzde: number | null;
  ust25_yuzde: number | null;
  oran_kapsam_yuzde: number | null;
};

// ------------------------------------------------------------------ kuponlar.json

export type ModelIkincilSecim = { dixon_coles: number; elo: number | null; not: string } | null;

export type Secim = {
  olay_id: string;
  lig: string;
  lig_adi: string;
  lig_kisa: string;
  baslangic_tr: string;
  ev: string;
  deplasman: string;
  pazar: "1x2" | "au";
  secim: string;
  secim_adi: string;
  /** "MS 1 · Fenerbahçe" gibi okunur ad (eski JSON'larda yok) */
  secim_gosterim?: string;
  olasilik: number;
  oran: number;
  bahisci: string;
  bahisci_marji: number;
  en_iyi_oran: number;
  en_iyi_bahisci: string;
  oran_kaynagi: string;
  oran_cekim_zamani_utc: string;
  model_ikincil: ModelIkincilSecim;
  uyarilar: string[];
  /** Satırda gösterilecek kısa etiketler ("Az veri" gibi) */
  uyari_etiketleri?: string[];
};

export type Kupon = {
  kupon_id: string;
  profil: string;
  profil_adi: string;
  profil_bandi: [number, number];
  secimler: Secim[];
  birlesik_olasilik?: number;
  kaybetme_olasiligi?: number;
  birlesik_oran?: number;
  adil_oran?: number;
  beklenen_getiri?: number;
  en_iyi_oranlarla_birlesik_oran?: number;
  en_iyi_oranlarla_beklenen_getiri?: number;
  risk_seviyesi?: string;
  uyarilar: string[];
  uyari_etiketleri?: string[];
};

export type KuponUstBilgi = {
  set_id: string;
  istek: { kupon_sayisi: number; mac_sayisi: number; baslangic: string; bitis: string };
  aday_mac_sayisi: number;
  kurallar: {
    profiller: Record<string, { ad: string; p_min: number; p_max: number }>;
    risk_esikleri: [number, string][];
  };
  notlar: string[];
};

// ------------------------------------------------------------------ mac_detaylari.json

export type Bahisci = { bahisci: string; ad: string; oranlar: Record<string, number>; marj: number; guncelleme: string | null };

export type Pazar = {
  referans: string;
  referans_adi: string;
  referans_guncelleme: string | null;
  marj: number;
  bahisci_sayisi: number;
  bahisciler: Bahisci[];
  secenekler: Record<string, { olasilik: number; oran: number; en_iyi_oran: number; en_iyi_bahisci: string }>;
};

export type FormSatiri = {
  tarih: string;
  sezon: string;
  saha: "İç" | "Dış";
  rakip: string;
  skor: string;
  sonuc: "G" | "B" | "M";
  hukmen: boolean;
  eski: boolean;
};

export type IkiliSatir = { tarih: string; sezon: string; ev: string; dep: string; skor: string; hukmen: boolean };

export type MacDetay = {
  olay_id: string;
  lig: string;
  lig_adi: string;
  lig_kisa: string;
  baslangic_tr: string;
  gun: string;
  ev: string;
  dep: string;
  ev_id: string | null;
  dep_id: string | null;
  oran_kaynagi: string;
  oran_cekim_zamani_utc: string;
  pazarlar: { "1x2"?: Pazar; au?: Pazar };
  model_ikincil: {
    dixon_coles: Record<"1" | "X" | "2" | "UST" | "ALT" | "beklenen_gol_ev" | "beklenen_gol_dep", number>;
    elo: Record<"1" | "X" | "2" | "puan_ev" | "puan_dep", number>;
    egitim: { dc_mac: number; son_mac_tarihi: string; ev_mac_4yil: number; dep_mac_4yil: number };
    not: string;
  } | null;
  form: { ev: FormSatiri[]; dep: FormSatiri[] } | null;
  ikili: IkiliSatir[] | null;
  uyarilar: string[];
  uyari_etiketleri?: string[];
};

export type MacUstBilgi = {
  aciklama: string; notlar: string[]; ligler: Record<string, string>; gunler: string[]; son_cekim_utc: string | null;
};

// ------------------------------------------------------------------ oranlarim.json

export type Bacak = {
  mac: string;
  secim_adi: string;
  piyasa_olasiligi: number;
  adil_oran: number;
  senin_oranin: number;
  senin_oraninin_ima_ettigi: number;
  referans_oran: number;
  referans_bahisci: string;
  referansa_gore_oran_farki: number;
  beklenen_getiri: number;
  sitenin_marji: number | null;
};

export type OranSonucu = {
  kupon_id: string;
  profil_adi: string;
  bacaklar: Bacak[];
  birlesik_olasilik: number;
  adil_birlesik_oran: number;
  senin_birlesik_oranin: number;
  referans_birlesik_oran: number;
  beklenen_getiri: number;
  referans_beklenen_getiri: number;
  marj_kaybi: number;
  referansa_gore_birlesik_oran_farki: number;
  referansa_gore_ek_kayip: number;
  notlar: string[];
};
