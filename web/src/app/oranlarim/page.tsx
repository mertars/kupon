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
      <h2 className={s.baslik}>Sonuç · {r.kupon_id} {r.profil_adi}</h2>
      <dl className={o.ozet}>
        <div><dt>Senin birleşik oranın</dt><dd className={o.buyuk}>{oran(r.senin_birlesik_oranin)}</dd></div>
        <div><dt>Referans birleşik oran</dt><dd className={o.buyuk}>{oran(r.referans_birlesik_oran)}</dd></div>
        <div><dt>Adil oran (marjsız)</dt><dd className={o.buyuk}>{oran(r.adil_birlesik_oran)}</dd></div>
        <div><dt>Birleşik olasılık</dt><dd className={o.buyuk}>{yuzde(r.birlesik_olasilik)}</dd></div>
        <div className={negatif ? o.negatif : undefined}>
          <dt>Beklenen getiri (senin oranınla)</dt><dd className={o.buyuk}>{yuzdeI(r.beklenen_getiri)}</dd>
        </div>
        <div><dt>Beklenen getiri (referansla)</dt><dd className={o.buyuk}>{yuzdeI(r.referans_beklenen_getiri)}</dd></div>
        <div className={o.negatif}><dt>Marj kaybı</dt><dd className={o.buyuk}>{yuzde(r.marj_kaybi)}</dd></div>
        <div><dt>Referansa göre fazladan kayıp</dt><dd className={o.buyuk}>{yuzde(r.referansa_gore_ek_kayip)}</dd></div>
      </dl>
      {negatif && (
        <p className={o.negatifNot}>
          Beklenen getiri negatif: bu oranlarla kupon uzun vadede ortalamada kaybettirir. Marj kaybının{" "}
          {yuzde(r.referansa_gore_ek_kayip)} kadarı, aynı kuponu referans bahisçide oynamaya göre fazladan.
        </p>
      )}
      <table className={`${s.tablo} ${o.bacaklar}`}>
        <thead>
          <tr>
            <th>Maç</th><th>Seçim</th>
            <th className={s.sag}>Piyasa olasılığı</th><th className={s.sag}>Adil oran</th>
            <th className={s.sag}>Senin oranın</th><th className={s.sag}>İma ettiği</th>
            <th className={s.sag}>Referans</th><th className={s.sag}>Referansa göre</th>
            <th className={s.sag}>Beklenen getiri</th><th className={s.sag}>Sitenin marjı</th>
          </tr>
        </thead>
        <tbody>
          {r.bacaklar.map((b) => (
            <tr key={b.mac}>
              <td className={s.koyu}>{b.mac}</td>
              <td>{b.secim_adi}</td>
              <td className={s.sag}>{yuzde(b.piyasa_olasiligi)}</td>
              <td className={s.sag}>{oran(b.adil_oran)}</td>
              <td className={`${s.sag} ${s.koyu}`}>{oran(b.senin_oranin)}</td>
              <td className={s.sag}>{yuzde(b.senin_oraninin_ima_ettigi)}</td>
              <td className={s.sag}>{oran(b.referans_oran)} <span className={s.soluk}>{b.referans_bahisci}</span></td>
              <td className={s.sag}>{yuzdeI(b.referansa_gore_oran_farki)}</td>
              <td className={`${s.sag} ${b.beklenen_getiri < 0 ? o.negatifMetin : ""}`}>{yuzdeI(b.beklenen_getiri)}</td>
              <td className={s.sag}>{b.sitenin_marji === null ? "—" : yuzde(b.sitenin_marji)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <ul className={o.notlar}>{r.notlar.map((n) => <li key={n}>{n}</li>)}</ul>
    </section>
  );
}

async function Icerik({ arama }: { arama: Promise<Record<string, string | string[] | undefined>> }) {
  await connection();
  const a = await arama;
  const kr = await oku<Kupon, KuponUstBilgi>("kuponlar");
  if (kr.durum !== "tamam") return <Eksik okuma={kr} komut="py/.venv/bin/python -m kupon.oneri oner --kupon 3 --mac 3" />;
  const setId = kr.zarf.ust_bilgi!.set_id;
  const kuponlar = kr.zarf.veri.filter((k) => k.secimler.length > 0);
  if (!kuponlar.length) return <p className={s.soluk}>Seçim içeren kupon yok. Önce Kuponlar sayfasında kupon oluştur.</p>;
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
        <span className={s.meta}>Kupon seti {tamTarih(kr.zarf.olusturulma)}</span>
      </nav>
      <OranFormu
        key={`${setId}-${kupon.kupon_id}`}
        setId={setId}
        kuponId={kupon.kupon_id}
        secimler={kupon.secimler.map((x, i) => ({
          olay_id: x.olay_id,
          mac: `${x.ev} – ${x.deplasman}`,
          secim_adi: x.secim_adi,
          referans: oran(x.oran),
          onceki: sonuc ? oran(sonuc.bacaklar[i]?.senin_oranin) : undefined,
        }))}
      />
      {sonuc ? <Sonuc r={sonuc} /> : (
        <p className={`${s.meta} ${o.bosSonuc}`}>Bu kupon için henüz oran girilmedi.</p>
      )}
    </>
  );
}

export default function Sayfa({ searchParams }: PageProps<"/oranlarim">) {
  return (
    <>
      <h1 className={s.baslik}>Oranlarım</h1>
      <p className={s.meta} style={{ marginBottom: 10 }}>
        Kuponu oynayacağın sitedeki oranları gir; birleşik oran, beklenen getiri ve marj kaybı piyasa (Shin) olasılığıyla hesaplanır.
        Hiçbir siteden otomatik oran çekilmez.
      </p>
      <Suspense fallback={<p className={s.meta}>Yükleniyor…</p>}>
        <Icerik arama={searchParams} />
      </Suspense>
    </>
  );
}
