"use server";
/**
 * Sunucu işlemleri. Uygulama yalnızca yerelde (127.0.0.1) çalışır; giriş yok.
 * Her girdi katı biçimde doğrulanır, Python'a dizi argüman olarak geçirilir.
 * Hesabı Python yapar; burada hiçbir sayı hesaplanmaz.
 */
import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { refresh } from "next/cache";
import { komutMetni, pythonCalistir } from "@/lib/python";
import { kokDizin } from "@/lib/veri";

/** `degerler`: gönderilen alanlar; React form sıfırlamasından sonra kutular bunlarla yeniden dolar. */
export type IslemDurumu = {
  durum: "bos" | "tamam" | "hata"; mesaj?: string; komut?: string; degerler?: Record<string, string | string[]>;
};

const GUN = /^\d{4}-\d{2}-\d{2}$/;
const ORAN = /^\d{1,3}([.,]\d{1,3})?(\/\d{1,3}([.,]\d{1,3})?){0,2}$/;
const KUPON_ID = /^K\d{1,2}$/;
const SET_ID = /^\d{8}T\d{6}Z$/;

function sonSatirlar(metin: string, n = 4): string {
  return metin.trim().split("\n").slice(-n).join("\n");
}

export async function kuponOner(_: IslemDurumu, fd: FormData): Promise<IslemDurumu> {
  const kupon = String(fd.get("kupon") ?? "");
  const mac = String(fd.get("mac") ?? "");
  const bas = String(fd.get("bas") ?? "");
  const bit = String(fd.get("bit") ?? "");
  const degerler = { kupon, mac, bas, bit };
  if (!/^[1-6]$/.test(kupon) || !/^[1-8]$/.test(mac)) return { durum: "hata", mesaj: "Kupon 1–6, maç 1–8 olmalı.", degerler };
  if (!GUN.test(bas) || !GUN.test(bit)) return { durum: "hata", mesaj: "Tarihler YYYY-AA-GG biçiminde olmalı.", degerler };
  if (bas > bit) return { durum: "hata", mesaj: "Başlangıç tarihi bitişten sonra olamaz.", degerler };
  // Kaynak JSON: arayüzün gösterdiği maçlarla aynı veri; SQLite gerekmez (Mac'te veri "veri" dalından gelir).
  const args = ["kupon.oneri", "oner", "--kupon", kupon, "--mac", mac, "--bas", bas, "--bit", bit, "--kaynak", "json"];
  const r = await pythonCalistir(args);
  if (!r.ok) return { durum: "hata", mesaj: sonSatirlar(r.stderr) || "Komut başarısız oldu.", komut: r.komut, degerler };
  refresh();
  return { durum: "tamam", mesaj: "Kuponlar yeniden oluşturuldu.", komut: r.komut, degerler };
}

export async function oranlariHesapla(_: IslemDurumu, fd: FormData): Promise<IslemDurumu> {
  const setId = String(fd.get("set") ?? "");
  const kuponId = String(fd.get("kupon") ?? "");
  const oranlar = fd.getAll("oran").map((x) => String(x).trim());
  const degerler = { oran: oranlar };
  if (!SET_ID.test(setId) || !KUPON_ID.test(kuponId)) return { durum: "hata", mesaj: "Geçersiz kupon.", degerler };
  if (oranlar.length === 0 || oranlar.length > 8) return { durum: "hata", mesaj: "Oran sayısı geçersiz.", degerler };
  const hatali = oranlar.filter((o) => !ORAN.test(o));
  if (hatali.length) {
    return { durum: "hata", mesaj: `Oranı şöyle yaz: 1,85 ya da 1,85/3,40/4,10. Hatalı: ${hatali.map((o) => o || "(boş)").join(", ")}`, degerler };
  }
  const elleKomut = komutMetni(["kupon.oneri", "oranlarim", kuponId, ...oranlar]);
  const girdiDizini = path.join(kokDizin(), "data", "girdi");
  const dosya = path.join(girdiDizini, "oranlarim.json");
  try {
    await mkdir(girdiDizini, { recursive: true });
    await writeFile(dosya, JSON.stringify({ [kuponId]: oranlar }, null, 1), "utf-8");
  } catch (e) {
    return { durum: "hata", mesaj: `Girdi dosyası yazılamadı (${String(e)}). Komutu elle çalıştır.`, komut: elleKomut, degerler };
  }
  const r = await pythonCalistir(["kupon.oneri", "oranlarim", "--dosya", dosya, "--set", setId]);
  if (!r.ok) return { durum: "hata", mesaj: sonSatirlar(r.stderr) || "Komut başarısız oldu.", komut: elleKomut, degerler };
  refresh();
  return { durum: "tamam", mesaj: "Hesaplandı.", komut: elleKomut, degerler };
}
