import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { gunKisa, oran, saat, tamTarih, yuzde, yuzdeI } from "@/lib/bicim";
import { oku, type Kupon, type KuponUstBilgi, type Secim } from "@/lib/veri";
import { Eksik, UyariEtiketleri, Uyarilar } from "./bilesenler";
import { KuponFormu } from "./kupon-formu";
import k from "./kuponlar.module.css";
import s from "./ortak.module.css";

const RISK_ADIM: Record<string, number> = { "düşük": 1, "orta": 2, "yüksek": 3, "çok yüksek": 4 };

function RiskGostergesi({ seviye }: { seviye?: string }) {
  const adim = seviye ? RISK_ADIM[seviye] ?? 0 : 0;
  return (
    <span className={k.risk} aria-label={`Risk: ${seviye ?? "—"}`}>
      <span className={k.riskMetin}>{seviye ?? "—"}</span>
      <span className={k.riskCubuk} aria-hidden>
        {[1, 2, 3, 4].map((i) => <span key={i} className={i <= adim ? k.riskDolu : k.riskBos} />)}
      </span>
    </span>
  );
}

/** Tek maç: satır (saat, maç, seçim, olasılık, oran) + tıklayınca açılan detay. */
function SecimSatiri({ x }: { x: Secim }) {
  return (
    <li className={k.secim}>
      <details>
        <summary className={k.satir}>
          <span className={k.zaman}>
            <span>{gunKisa(x.baslangic_tr)}</span>
            <span className={k.saat}>{saat(x.baslangic_tr)}</span>
          </span>
          <span className={k.macHucre}>
            <span className={k.mac}>{x.ev} – {x.deplasman}</span>
            <span className={k.macAlt}>
              <span className={s.lig}>{x.lig_kisa}</span>
              <UyariEtiketleri etiketler={x.uyari_etiketleri} />
            </span>
          </span>
          <span className={k.secimAdi}>{x.secim_gosterim ?? x.secim_adi}</span>
          <span className={k.sayi}>{yuzde(x.olasilik)}</span>
          <span className={k.sayi}>{oran(x.oran)}</span>
          <span className={k.ac} aria-hidden>Detay</span>
        </summary>
        <div className={k.detay}>
          <dl className={k.detayListe}>
            <div><dt>Oranın kaynağı</dt><dd>{x.bahisci} · marj {yuzde(x.bahisci_marji)}</dd></div>
            <div><dt>En yüksek oran</dt><dd>{oran(x.en_iyi_oran)} · {x.en_iyi_bahisci}</dd></div>
            <div>
              <dt>Model (ikincil)</dt>
              <dd>
                {x.model_ikincil
                  ? <>Dixon-Coles {yuzde(x.model_ikincil.dixon_coles)}{x.model_ikincil.elo !== null && <> · Elo {yuzde(x.model_ikincil.elo)}</>}</>
                  : "Yok"}
              </dd>
            </div>
          </dl>
          {x.model_ikincil && <p className={s.meta}>{x.model_ikincil.not}</p>}
          {x.uyarilar.length > 0 && <div className={k.detayUyari}><Uyarilar liste={x.uyarilar} /></div>}
          <p className={k.detayBag}><Link href={`/mac/${encodeURIComponent(x.olay_id)}`}>Maç sayfası →</Link></p>
        </div>
      </details>
    </li>
  );
}

function KuponKarti({ kupon }: { kupon: Kupon }) {
  const negatif = (kupon.beklenen_getiri ?? 0) < 0;
  return (
    <article className={k.kart}>
      <header className={k.kartBaslik}>
        <span className={k.kuponNo}>{kupon.kupon_id}</span>
        <span className={k.profil}>{kupon.profil_adi}</span>
        <UyariEtiketleri etiketler={kupon.uyari_etiketleri} />
      </header>

      {kupon.secimler.length === 0 ? (
        <p className={s.aciklama}>Bu tarih aralığında uygun maç yok.</p>
      ) : (
        <>
          <dl className={k.ozet}>
            <div>
              <dt>Birleşik oran</dt>
              <dd className={k.buyuk}>{oran(kupon.birlesik_oran)}</dd>
            </div>
            <div>
              <dt>Tutma şansı</dt>
              <dd className={k.buyuk}>{yuzde(kupon.birlesik_olasilik)}</dd>
              <dd className={k.ozetAlt}>kaybetme {yuzde(kupon.kaybetme_olasiligi)}</dd>
            </div>
            <div className={negatif ? k.negatif : undefined}>
              <dt>Beklenen getiri</dt>
              <dd className={k.buyuk}>{yuzdeI(kupon.beklenen_getiri)}</dd>
              {negatif && <dd className={k.ozetAlt}>Marj yüzünden ortalamada kayıp.</dd>}
            </div>
            <div>
              <dt>Risk</dt>
              <dd className={k.buyuk}><RiskGostergesi seviye={kupon.risk_seviyesi} /></dd>
            </div>
          </dl>

          <div className={`${k.satir} ${k.basliklar}`} aria-hidden>
            <span>Tarih</span><span>Maç</span><span>Seçim</span>
            <span className={k.sagda}>Olasılık</span><span className={k.sagda}>Oran</span><span />
          </div>
          <ol className={k.secimler}>
            {kupon.secimler.map((x) => <SecimSatiri key={x.olay_id} x={x} />)}
          </ol>
        </>
      )}

      <details className={`${s.acilir} ${k.kuponDetay}`}>
        <summary>Kupon detayı</summary>
        <dl className={k.detayListe}>
          <div><dt>Kaybetme olasılığı</dt><dd>{yuzde(kupon.kaybetme_olasiligi)}</dd></div>
          <div><dt>Adil oran (marjsız)</dt><dd>{oran(kupon.adil_oran)}</dd></div>
          <div>
            <dt>Farklı sitelerin en yüksek oranlarıyla</dt>
            <dd>oran {oran(kupon.en_iyi_oranlarla_birlesik_oran)} · beklenen getiri {yuzdeI(kupon.en_iyi_oranlarla_beklenen_getiri)}</dd>
          </div>
          <div>
            <dt>Profil</dt>
            <dd>
              seçim olasılığı {yuzde(kupon.profil_bandi[0])}
              {kupon.profil_bandi[1] < 1 ? `–${yuzde(kupon.profil_bandi[1])}` : " ve üstü"}
            </dd>
          </div>
        </dl>
        <p className={s.meta}>En yüksek oranlar çekim anına ait ve Avrupa sitelerinden; Misli&apos;de geçerli değil.</p>
        {kupon.uyarilar.length > 0 && <div className={k.detayUyari}><Uyarilar liste={kupon.uyarilar} /></div>}
      </details>
    </article>
  );
}

async function Kuponlar() {
  await connection(); // her istekte dosyadan okunur
  const r = await oku<Kupon, KuponUstBilgi>("kuponlar");
  if (r.durum !== "tamam") {
    return (
      <>
        <KuponFormu kupon={3} mac={3} bas="" bit="" />
        <Eksik okuma={r} komut="py/.venv/bin/python -m kupon.oneri oner --kupon 3 --mac 3" />
      </>
    );
  }
  const u = r.zarf.ust_bilgi!;
  return (
    <>
      <section className={k.formBolum}>
        <KuponFormu kupon={u.istek.kupon_sayisi} mac={u.istek.mac_sayisi} bas={u.istek.baslangic} bit={u.istek.bitis} />
        <p className={s.meta}>{u.aday_mac_sayisi} aday maç · oluşturulma {tamTarih(r.zarf.olusturulma)}</p>
      </section>
      <div className={k.kartlar}>
        {r.zarf.veri.map((kp) => <KuponKarti key={kp.kupon_id} kupon={kp} />)}
      </div>
      <details className={`${s.acilir} ${k.notlar}`}>
        <summary>Nasıl okunur</summary>
        <ul>
          {u.notlar.map((n) => <li key={n}>{n}</li>)}
          <li>
            Profil, seçimlerin piyasa olasılığına göre:{" "}
            {Object.values(u.kurallar.profiller).map((p, i) => (
              <span key={p.ad}>{i > 0 && " · "}{p.ad} {yuzde(p.p_min)}{p.p_max < 1 ? `–${yuzde(p.p_max)}` : "+"}</span>
            ))}.
            {" "}Risk, tutma şansına göre:{" "}
            {u.kurallar.risk_esikleri.map(([e, ad], i) => (
              <span key={ad}>{i > 0 && " · "}{ad} {e > 0 ? `≥ ${yuzde(e)}` : `< ${yuzde(u.kurallar.risk_esikleri[i - 1]?.[0])}`}</span>
            ))}.
          </li>
        </ul>
      </details>
    </>
  );
}

export default function Sayfa() {
  return (
    <>
      <h1 className={s.sayfaBasligi}>Kuponlar</h1>
      <Suspense fallback={<p className={s.meta}>Yükleniyor…</p>}>
        <Kuponlar />
      </Suspense>
    </>
  );
}
