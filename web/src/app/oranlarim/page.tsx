import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { oran, tamTarih, yuzde, yuzdeI } from "@/lib/bicim";
import { oku, type Kupon, type KuponUstBilgi, type OranSonucu } from "@/lib/veri";
import { Eksik } from "../bilesenler";
import s from "../ortak.module.css";
import { OranFormu } from "./oran-formu";
import o from "./oranlarim.module.css";

function Sonuc({ r }: { r: OranSonucu }) {
  const negatif = r.beklenen_getiri < 0;
  return (
    <section className={o.sonuc}>
      <h2 className={s.baslik}>Sonuç</h2>
      <dl className={o.ozet}>
        <div>
          <dt>Senin birleşik oranın</dt>
          <dd className={o.buyuk}>{oran(r.senin_birlesik_oranin)}</dd>
          <dd className={o.ozetAlt}>referans {oran(r.referans_birlesik_oran)} · adil {oran(r.adil_birlesik_oran)}</dd>
        </div>
        <div>
          <dt>Tutma şansı</dt>
          <dd className={o.buyuk}>{yuzde(r.birlesik_olasilik)}</dd>
        </div>
        <div className={negatif ? o.negatif : undefined}>
          <dt>Beklenen getiri</dt>
          <dd className={o.buyuk}>{yuzdeI(r.beklenen_getiri)}</dd>
          <dd className={o.ozetAlt}>referans bahisçiyle {yuzdeI(r.referans_beklenen_getiri)}</dd>
        </div>
        <div>
          <dt>Marj kaybı</dt>
          <dd className={o.buyuk}>{yuzde(r.marj_kaybi)}</dd>
          <dd className={o.ozetAlt}>{yuzde(r.referansa_gore_ek_kayip)} kadarı referansa göre fazladan</dd>
        </div>
      </dl>
      {negatif && <p className={o.negatifNot}>Bu oranlarla uzun vadede ortalamada kayıp beklenir.</p>}

      <table className={`${s.tablo} ${o.bacaklar}`}>
        <thead>
          <tr>
            <th>Maç</th><th>Seçim</th>
            <th className={s.sag}>Senin oranın</th><th className={s.sag}>Adil oran</th><th className={s.sag}>Beklenen getiri</th>
          </tr>
        </thead>
        <tbody>
          {r.bacaklar.map((b) => (
            <tr key={b.mac}>
              <td className={s.koyu}>{b.mac}</td>
              <td>{b.secim_adi}</td>
              <td className={`${s.sag} ${o.sayi}`}>{oran(b.senin_oranin)}</td>
              <td className={`${s.sag} ${o.sayi}`}>{oran(b.adil_oran)}</td>
              <td className={`${s.sag} ${o.sayi} ${b.beklenen_getiri < 0 ? o.negatifMetin : ""}`}>{yuzdeI(b.beklenen_getiri)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <details className={`${s.acilir} ${o.ayrinti}`}>
        <summary>Ayrıntılar</summary>
        <table className={`${s.tablo} ${o.bacaklar}`}>
          <thead>
            <tr>
              <th>Maç</th><th className={s.sag}>Piyasa olasılığı</th><th className={s.sag}>Oranının ima ettiği</th>
              <th className={s.sag}>Referans oran</th><th className={s.sag}>Referansa göre</th><th className={s.sag}>Sitenin marjı</th>
            </tr>
          </thead>
          <tbody>
            {r.bacaklar.map((b) => (
              <tr key={b.mac}>
                <td>{b.mac}</td>
                <td className={s.sag}>{yuzde(b.piyasa_olasiligi)}</td>
                <td className={s.sag}>{yuzde(b.senin_oraninin_ima_ettigi)}</td>
                <td className={s.sag}>{oran(b.referans_oran)} <span className={s.soluk}>{b.referans_bahisci}</span></td>
                <td className={s.sag}>{yuzdeI(b.referansa_gore_oran_farki)}</td>
                <td className={s.sag}>{b.sitenin_marji === null ? "—" : yuzde(b.sitenin_marji)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <ul className={o.notlar}>{r.notlar.map((n) => <li key={n}>{n}</li>)}</ul>
      </details>
    </section>
  );
}

async function Icerik({ arama }: { arama: Promise<Record<string, string | string[] | undefined>> }) {
  await connection();
  const a = await arama;
  const kr = await oku<Kupon, KuponUstBilgi>("kuponlar");
  if (kr.durum !== "tamam") return <Eksik okuma={kr} komut="./kupon.sh" />;
  const setId = kr.zarf.ust_bilgi!.set_id;
  const kuponlar = kr.zarf.veri.filter((k) => k.secimler.length > 0);
  if (!kuponlar.length) return <p className={s.aciklama}>Seçim içeren kupon yok. Önce Kuponlar sayfasında kupon oluştur.</p>;
  const istenen = typeof a.kupon === "string" ? a.kupon : kuponlar[0].kupon_id;
  const kupon = kuponlar.find((k) => k.kupon_id === istenen) ?? kuponlar[0];

  const or = await oku<OranSonucu, { set_id: string }>("oranlarim");
  const sonuc = or.durum === "tamam" && or.zarf.ust_bilgi?.set_id === setId
    ? or.zarf.veri.find((x) => x.kupon_id === kupon.kupon_id)
    : undefined;

  return (
    <>
      <nav className={o.sekmeler}>
        {kuponlar.map((k) => (
          <Link key={k.kupon_id} href={`/oranlarim?kupon=${k.kupon_id}`} className={k.kupon_id === kupon.kupon_id ? o.secili : undefined}>
            <span className={o.sekmeNo}>{k.kupon_id}</span> {k.profil_adi}
          </Link>
        ))}
      </nav>
      <p className={s.meta}>Kupon seti {tamTarih(kr.zarf.olusturulma)}</p>
      <OranFormu
        key={`${setId}-${kupon.kupon_id}`}
        setId={setId}
        kuponId={kupon.kupon_id}
        secimler={kupon.secimler.map((x, i) => ({
          olay_id: x.olay_id,
          mac: `${x.ev} – ${x.deplasman}`,
          secim_adi: x.secim_gosterim ?? x.secim_adi,
          referans: oran(x.oran),
          onceki: sonuc ? oran(sonuc.bacaklar[i]?.senin_oranin) : undefined,
        }))}
      />
      {sonuc ? <Sonuc r={sonuc} /> : <p className={`${s.aciklama} ${o.bosSonuc}`}>Bu kupon için henüz oran girilmedi.</p>}
    </>
  );
}

export default function Sayfa({ searchParams }: PageProps<"/oranlarim">) {
  return (
    <>
      <h1 className={s.sayfaBasligi}>Oranlarım</h1>
      <p className={s.aciklama} style={{ marginBottom: 16 }}>
        Kuponu oynayacağın sitedeki oranları gir. Birleşik oran, beklenen getiri ve marj kaybı piyasa olasılığıyla hesaplanır.
      </p>
      <Suspense fallback={<p className={s.meta}>Yükleniyor…</p>}>
        <Icerik arama={searchParams} />
      </Suspense>
    </>
  );
}
