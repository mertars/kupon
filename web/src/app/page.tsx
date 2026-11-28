import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { gunAy, oran, saat, tamTarih, yuzde, yuzdeI } from "@/lib/bicim";
import { oku, type Kupon, type KuponUstBilgi } from "@/lib/veri";
import { Eksik, Uyarilar } from "./bilesenler";
import { KuponFormu } from "./kupon-formu";
import k from "./kuponlar.module.css";
import s from "./ortak.module.css";

const RISK_ADIM: Record<string, number> = { "düşük": 1, "orta": 2, "yüksek": 3, "çok yüksek": 4 };

function RiskGostergesi({ seviye }: { seviye?: string }) {
  const adim = seviye ? RISK_ADIM[seviye] ?? 0 : 0;
  return (
    <span className={k.risk} aria-label={`Risk seviyesi: ${seviye ?? "—"}`}>
      <span className={k.riskCubuk}>
        {[1, 2, 3, 4].map((i) => <span key={i} className={i <= adim ? k.riskDolu : k.riskBos} />)}
      </span>
      <span className={k.riskMetin}>{seviye ?? "—"}</span>
    </span>
  );
}

function KuponKarti({ kupon }: { kupon: Kupon }) {
  const negatif = (kupon.beklenen_getiri ?? 0) < 0;
  return (
    <article className={k.kart}>
      <header className={k.kartBaslik}>
        <span className={k.kuponNo}>{kupon.kupon_id}</span>
        <span className={k.profil}>{kupon.profil_adi}</span>
        <span className={k.bant}>
          seçim olasılığı {yuzde(kupon.profil_bandi[0])}
          {kupon.profil_bandi[1] < 1 ? `–${yuzde(kupon.profil_bandi[1])}` : " ve üstü"}
        </span>
      </header>

      {kupon.secimler.length === 0 ? (
        <p className={s.soluk}>Bu aralıkta uygun maç yok.</p>
      ) : (
        <ol className={k.secimler}>
          {kupon.secimler.map((x) => (
            <li key={x.olay_id} className={k.secim}>
              <div className={k.secimUst}>
                <span className={k.zaman}>{gunAy(x.baslangic_tr)} {saat(x.baslangic_tr)}</span>
                <span className={s.etiket}>{x.lig_kisa}</span>
                <Link href={`/mac/${encodeURIComponent(x.olay_id)}`} className={k.mac}>
                  {x.ev} – {x.deplasman}
                </Link>
              </div>
              <div className={k.secimAlt}>
                <span className={k.secimAdi}>{x.secim_adi}</span>
                <span className={k.olasilik}>{yuzde(x.olasilik)}</span>
                <span className={k.oran}>{oran(x.oran)}</span>
                <span className={k.bahisci}>{x.bahisci} · marj {yuzde(x.bahisci_marji)}</span>
              </div>
              {x.model_ikincil && (
                <div className={k.model}>
                  Model (ikincil): Dixon-Coles {yuzde(x.model_ikincil.dixon_coles)}
                  {x.model_ikincil.elo !== null && <> · Elo {yuzde(x.model_ikincil.elo)}</>}
                </div>
              )}
              <Uyarilar liste={x.uyarilar} />
            </li>
          ))}
        </ol>
      )}

      {kupon.secimler.length > 0 && (
        <dl className={k.ozet}>
          <div>
            <dt>Birleşik olasılık</dt>
            <dd className={k.buyuk}>{yuzde(kupon.birlesik_olasilik)}</dd>
          </div>
          <div>
            <dt>Kaybetme olasılığı</dt>
            <dd className={k.buyuk}>{yuzde(kupon.kaybetme_olasiligi)}</dd>
          </div>
          <div>
            <dt>Birleşik oran</dt>
            <dd className={k.buyuk}>{oran(kupon.birlesik_oran)}</dd>
          </div>
          <div>
            <dt>Adil oran (marjsız)</dt>
            <dd>{oran(kupon.adil_oran)}</dd>
          </div>
          <div className={negatif ? k.negatif : undefined}>
            <dt>Beklenen getiri</dt>
            <dd className={k.buyuk}>{yuzdeI(kupon.beklenen_getiri)}</dd>
          </div>
          <div>
            <dt>Risk</dt>
            <dd><RiskGostergesi seviye={kupon.risk_seviyesi} /></dd>
          </div>
        </dl>
      )}
      {negatif && (
        <p className={k.negatifNot}>
          Beklenen getiri negatif: bahisçi marjı nedeniyle bu kupon uzun vadede ortalamada kaybettirir.
        </p>
      )}
      {kupon.secimler.length > 0 && (
        <p className={k.enIyiNot}>
          Her maçta farklı sitelerin en yüksek oranlarıyla: birleşik oran {oran(kupon.en_iyi_oranlarla_birlesik_oran)},
          beklenen getiri {yuzdeI(kupon.en_iyi_oranlarla_beklenen_getiri)}. Bu oranlar çekim anına ait ve Avrupa sitelerinden;
          Misli&apos;de geçerli değil (kendi oranınla hesap: Oranlarım).
        </p>
      )}
      <Uyarilar liste={kupon.uyarilar} />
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
        <p className={s.meta}>
          {u.istek.kupon_sayisi}×{u.istek.mac_sayisi} · {u.aday_mac_sayisi} aday maç · oluşturulma {tamTarih(r.zarf.olusturulma)}
        </p>
      </section>
      <div className={k.kartlar}>
        {r.zarf.veri.map((kp) => <KuponKarti key={kp.kupon_id} kupon={kp} />)}
      </div>
      <section className={k.notlar}>
        <h2 className={s.baslik}>Nasıl okunur</h2>
        <ul>
          {u.notlar.map((n) => <li key={n}>{n}</li>)}
          <li>
            Profil, seçimlerin piyasa olasılığına göre:{" "}
            {Object.values(u.kurallar.profiller).map((p, i) => (
              <span key={p.ad}>{i > 0 && " · "}{p.ad} {yuzde(p.p_min)}{p.p_max < 1 ? `–${yuzde(p.p_max)}` : "+"}</span>
            ))}.
            {" "}Risk, birleşik olasılığa göre:{" "}
            {u.kurallar.risk_esikleri.map(([e, ad], i) => (
              <span key={ad}>{i > 0 && " · "}{ad} {e > 0 ? `≥ ${yuzde(e)}` : `< ${yuzde(u.kurallar.risk_esikleri[i - 1]?.[0])}`}</span>
            ))}.
          </li>
        </ul>
      </section>
    </>
  );
}

export default function Sayfa() {
  return (
    <>
      <div className={s.baslikSatiri}>
        <h1 className={s.baslik} style={{ flex: 1 }}>Kuponlar</h1>
      </div>
      <Suspense fallback={<p className={s.meta}>Yükleniyor…</p>}>
        <Kuponlar />
      </Suspense>
    </>
  );
}
