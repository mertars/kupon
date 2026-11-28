import { connection } from "next/server";
import { Suspense } from "react";
import { oku, type Okuma, type Sezon, type SonMac } from "@/lib/veri";
import s from "./sayfa.module.css";

const sayi = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 2, minimumFractionDigits: 2 });
const yuzde = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 1, minimumFractionDigits: 1 });
const tarihBicim = new Intl.DateTimeFormat("tr-TR", { day: "2-digit", month: "2-digit", year: "numeric" });

const o = (v: number | null) => (v == null ? "—" : sayi.format(v));
const y = (v: number | null) => (v == null ? "—" : yuzde.format(v));
const t = (v: string) => tarihBicim.format(new Date(`${v}T00:00:00`));

function Eksik({ okuma }: { okuma: Exclude<Okuma<unknown>, { durum: "tamam" }> }) {
  return (
    <p className={s.uyari}>
      {okuma.durum === "yok" ? "Veri dosyası yok: " : "Veri okunamadı: "}
      <code>{okuma.yol}</code>
      {okuma.durum === "hata" && <> — {okuma.mesaj}</>}
      <br />
      Üretmek için: <code>py/.venv/bin/python -m kupon.veri hepsi</code>
    </p>
  );
}

async function Sezonlar() {
  await connection(); // dosya her istekte okunur; Python yeniden ürettiğinde sayfa güncellenir
  const r = await oku<Sezon>("sezonlar");
  if (r.durum !== "tamam") return <Eksik okuma={r} />;
  const satirlar = [...r.zarf.veri].reverse();
  return (
    <>
      <p className={s.meta}>
        {r.zarf.satir_sayisi} sezon · üretim {new Date(r.zarf.olusturulma).toLocaleString("tr-TR")}
      </p>
      <table className={s.tablo}>
        <thead>
          <tr>
            <th>Sezon</th>
            <th className={s.sag}>Maç</th>
            <th className={s.sag}>Takım</th>
            <th className={s.sag}>Gol ort.</th>
            <th className={s.sag}>1 %</th>
            <th className={s.sag}>X %</th>
            <th className={s.sag}>2 %</th>
            <th className={s.sag}>2,5 üst %</th>
            <th className={s.sag}>Oran kapsamı %</th>
            <th className={s.sag}>Hükmen</th>
          </tr>
        </thead>
        <tbody>
          {satirlar.map((x) => (
            <tr key={x.sezon}>
              <td className={s.koyu}>{x.sezon}</td>
              <td className={s.sag}>{x.mac}</td>
              <td className={s.sag}>{x.takim}</td>
              <td className={s.sag}>{o(x.gol_ort)}</td>
              <td className={s.sag}>{y(x.ev_galibiyet_yuzde)}</td>
              <td className={s.sag}>{y(x.beraberlik_yuzde)}</td>
              <td className={s.sag}>{y(x.dep_galibiyet_yuzde)}</td>
              <td className={s.sag}>{y(x.ust25_yuzde)}</td>
              <td className={s.sag}>{y(x.oran_kapsam_yuzde)}</td>
              <td className={`${s.sag} ${x.hukmen ? s.isaret : ""}`}>{x.hukmen || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

async function SonMaclar() {
  await connection();
  const r = await oku<SonMac>("son_maclar");
  if (r.durum !== "tamam") return <Eksik okuma={r} />;
  return (
    <table className={s.tablo}>
      <thead>
        <tr>
          <th>Tarih</th>
          <th>Ev</th>
          <th className={s.orta}>Skor</th>
          <th>Deplasman</th>
          <th className={s.sag}>1</th>
          <th className={s.sag}>X</th>
          <th className={s.sag}>2</th>
          <th className={s.sag}>2,5 Ü</th>
          <th className={s.sag}>2,5 A</th>
        </tr>
      </thead>
      <tbody>
        {r.zarf.veri.slice(0, 18).map((m) => (
          <tr key={m.mac_id}>
            <td className={s.soluk}>{t(m.tarih)}</td>
            <td className={m.ms_sonuc === "1" ? s.koyu : ""}>{m.ev_takim}</td>
            <td className={`${s.orta} ${s.skor}`}>
              {m.ms_ev_gol}–{m.ms_dep_gol}
            </td>
            <td className={m.ms_sonuc === "2" ? s.koyu : ""}>{m.dep_takim}</td>
            <td className={s.sag}>{o(m.oran_ort_1)}</td>
            <td className={s.sag}>{o(m.oran_ort_x)}</td>
            <td className={s.sag}>{o(m.oran_ort_2)}</td>
            <td className={s.sag}>{o(m.au25_ort_ust)}</td>
            <td className={s.sag}>{o(m.au25_ort_alt)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function Sayfa() {
  return (
    <main className={s.sayfa}>
      <header className={s.ust}>
        <h1>KUPON</h1>
        <p className={s.soluk}>Veri katmanı · Süper Lig · köprü testi (arayüz henüz tasarlanmadı)</p>
      </header>

      <section className={s.bolum}>
        <h2>Son maçlar</h2>
        <p className={s.meta}>Oranlar: piyasa ortalaması (maç öncesi)</p>
        <Suspense fallback={<p className={s.meta}>Yükleniyor…</p>}>
          <SonMaclar />
        </Suspense>
      </section>

      <section className={s.bolum}>
        <h2>Sezonlar</h2>
        <Suspense fallback={<p className={s.meta}>Yükleniyor…</p>}>
          <Sezonlar />
        </Suspense>
      </section>
    </main>
  );
}
