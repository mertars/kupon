"use client";
import { useActionState } from "react";
import { oranlariHesapla, type IslemDurumu } from "../islemler";
import s from "../ortak.module.css";
import o from "./oranlarim.module.css";

export type FormSecimi = { olay_id: string; mac: string; secim_adi: string; referans: string; onceki?: string };

export function OranFormu({ setId, kuponId, secimler }: { setId: string; kuponId: string; secimler: FormSecimi[] }) {
  const [durum, eylem, bekliyor] = useActionState<IslemDurumu, FormData>(oranlariHesapla, { durum: "bos" });
  return (
    <form action={eylem}>
      <input type="hidden" name="set" value={setId} />
      <input type="hidden" name="kupon" value={kuponId} />
      <table className={`${s.tablo} ${o.giris}`}>
        <thead>
          <tr>
            <th>Maç</th>
            <th>Seçim</th>
            <th className={s.sag}>Referans oran</th>
            <th>Senin oranın (Misli)</th>
          </tr>
        </thead>
        <tbody>
          {secimler.map((x, i) => (
            <tr key={x.olay_id}>
              <td className={s.koyu}>{x.mac}</td>
              <td>{x.secim_adi}</td>
              <td className={s.sag}>{x.referans}</td>
              <td>
                <input
                  className={o.oranKutusu} name="oran" inputMode="decimal" autoComplete="off" required
                  placeholder={`örn. ${x.referans}`} aria-label={`${x.mac} oranı`}
                  defaultValue={(durum.degerler?.oran as string[] | undefined)?.[i] ?? x.onceki ?? ""}
                  autoFocus={i === 0}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className={o.dugmeSatiri}>
        <button className={s.dugme} type="submit" disabled={bekliyor}>{bekliyor ? "Hesaplanıyor…" : "Hesapla"}</button>
        <span className={s.meta}>
          Ondalık virgül ya da nokta. Sitenin o pazardaki tüm oranlarını da yazabilirsin (1X2: 1,85/3,40/4,10 · A/Ü: üst/alt); o zaman sitenin marjı da hesaplanır.
        </span>
      </div>
      {durum.durum === "tamam" && <p className={s.durum}>{durum.mesaj}</p>}
      {durum.durum === "hata" && <p className={s.durumHata}>{durum.mesaj}</p>}
      {durum.komut && <p className={s.komut}>Aynı hesap komut satırında: <code>{durum.komut}</code></p>}
    </form>
  );
}
