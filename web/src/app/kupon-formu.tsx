"use client";
import { useActionState } from "react";
import { kuponOner, type IslemDurumu } from "./islemler";
import s from "./ortak.module.css";

type Props = { kupon: number; mac: number; bas: string; bit: string };

export function KuponFormu({ kupon, mac, bas, bit }: Props) {
  const [durum, eylem, bekliyor] = useActionState<IslemDurumu, FormData>(kuponOner, { durum: "bos" });
  // Hata durumunda React formu sıfırlar; gönderilen değerler korunur.
  const d = durum.durum === "hata" ? (durum.degerler as Record<string, string> | undefined) : undefined;
  return (
    <div>
      <form action={eylem} className={s.form}>
        <label className={s.alan}>
          <span>Kupon</span>
          <select name="kupon" defaultValue={d?.kupon ?? String(kupon)}>
            {[1, 2, 3, 4, 5, 6].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </label>
        <label className={s.alan}>
          <span>Maç / kupon</span>
          <select name="mac" defaultValue={d?.mac ?? String(mac)}>
            {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </label>
        <label className={s.alan}>
          <span>Başlangıç</span>
          <input type="date" name="bas" defaultValue={d?.bas ?? bas} required />
        </label>
        <label className={s.alan}>
          <span>Bitiş</span>
          <input type="date" name="bit" defaultValue={d?.bit ?? bit} required />
        </label>
        <button className={s.dugme} type="submit" disabled={bekliyor}>
          {bekliyor ? "Hesaplanıyor…" : "Kuponları oluştur"}
        </button>
        {durum.durum === "tamam" && <span className={s.durum}>{durum.mesaj}</span>}
      </form>
      {durum.durum === "hata" && (
        <div className={s.eksik}>
          <p className={s.durumHata}>{durum.mesaj}</p>
          {durum.komut && <p className={s.komut}>Elle çalıştır: <code>{durum.komut}</code></p>}
        </div>
      )}
    </div>
  );
}
