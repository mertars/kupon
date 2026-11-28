/** Türkçe biçimleme. Yalnızca gösterim: değerler JSON'dan gelir, burada hesaplanmaz. */

const yuzdeBicim = new Intl.NumberFormat("tr-TR", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });
const yuzdeIsaretli = new Intl.NumberFormat("tr-TR", {
  style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1, signDisplay: "exceptZero",
});
const oranBicim = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const sayiBicim = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 0 });
const saatBicim = new Intl.DateTimeFormat("tr-TR", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Istanbul" });
const gunAyBicim = new Intl.DateTimeFormat("tr-TR", { day: "2-digit", month: "2-digit", timeZone: "Europe/Istanbul" });
const gunKisaBicim = new Intl.DateTimeFormat("tr-TR", { weekday: "short", day: "numeric", month: "short", timeZone: "Europe/Istanbul" });
const gunUzunBicim = new Intl.DateTimeFormat("tr-TR", {
  weekday: "long", day: "numeric", month: "long", timeZone: "Europe/Istanbul",
});
const tamTarihBicim = new Intl.DateTimeFormat("tr-TR", {
  day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Istanbul",
});
const kisaTarihBicim = new Intl.DateTimeFormat("tr-TR", { day: "2-digit", month: "2-digit", year: "2-digit", timeZone: "UTC" });

const bos = "—";
const yok = (x: unknown) => x === null || x === undefined || (typeof x === "number" && Number.isNaN(x));

export const yuzde = (x?: number | null) => (yok(x) ? bos : yuzdeBicim.format(x as number));
export const yuzdeI = (x?: number | null) => (yok(x) ? bos : yuzdeIsaretli.format(x as number));
export const oran = (x?: number | null) => (yok(x) ? bos : oranBicim.format(x as number));
export const sayi = (x?: number | null) => (yok(x) ? bos : sayiBicim.format(x as number));
export const saat = (iso: string) => saatBicim.format(new Date(iso));
export const gunAy = (iso: string) => gunAyBicim.format(new Date(iso));
/** "Paz 30 Kas" */
export const gunKisa = (iso: string) => gunKisaBicim.format(new Date(iso));
export const gunUzun = (iso: string) => gunUzunBicim.format(new Date(iso));
export const tamTarih = (iso: string) => tamTarihBicim.format(new Date(iso));
/** "2026-11-22" gibi takvim günü (saat dilimi kaydırmadan) */
export const kisaTarih = (gun: string) => kisaTarihBicim.format(new Date(`${gun}T00:00:00Z`));

/** Yüzde puanı olarak bir genişlik (çubuklar için); sayı yeniden hesaplanmaz, yalnızca CSS'e taşınır. */
export const genislik = (p: number) => `${Math.max(0, Math.min(1, p)) * 100}%`;
