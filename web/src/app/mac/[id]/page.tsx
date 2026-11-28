import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { gunUzun, kisaTarih, oran, saat, sayi, tamTarih, yuzde } from "@/lib/bicim";
import { oku, type FormSatiri, type MacDetay, type MacUstBilgi, type Pazar } from "@/lib/veri";
import { Eksik, OlasilikCubuklari, UyariEtiketleri, Uyarilar } from "../../bilesenler";
import s from "../../ortak.module.css";
import d from "./mac.module.css";

const SONUC_ADI: Record<string, string> = { G: "Galibiyet", B: "Beraberlik", M: "Mağlubiyet" };

function PazarBolumu({ baslik, pazar, secimler, etiketler }: {
  baslik: string; pazar?: Pazar; secimler: string[]; etiketler: Record<string, string>;
}) {
  return (
    <section className={d.bolum}>
      <h2 className={s.baslik}>{baslik}</h2>
      {!pazar ? <p className={s.aciklama}>Bu pazar için oran yok.</p> : (
        <>
          <OlasilikCubuklari
            cubuklar={secimler.map((k) => ({ etiket: etiketler[k], olasilik: pazar.secenekler[k].olasilik, oran: pazar.secenekler[k].oran }))}
          />
          <p className={`${s.meta} ${d.alt}`}>
            Yüzde: piyasanın marjsız olasılığı · sağdaki sayı: oran · referans {pazar.referans_adi}, marj {yuzde(pazar.marj)}
          </p>
          <details className={s.acilir}>
            <summary>Bahisçi oranları ({pazar.bahisciler.length})</summary>
            <table className={`${s.tablo} ${d.bahisciTablo}`}>
              <thead>
                <tr>
                  <th>Bahisçi</th>
                  {secimler.map((k) => <th key={k} className={s.sag}>{k === "UST" ? "Üst" : k === "ALT" ? "Alt" : k}</th>)}
                  <th className={s.sag}>Marj</th>
                </tr>
              </thead>
              <tbody>
                {pazar.bahisciler.map((b) => (
                  <tr key={b.bahisci}>
                    <td>{b.ad}{b.ad === pazar.referans_adi && <span className={d.referans}> · referans</span>}</td>
                    {secimler.map((k) => (
                      <td key={k} className={`${s.sag} ${pazar.secenekler[k].en_iyi_bahisci === b.ad ? d.enIyi : ""}`}>
                        {oran(b.oranlar[k])}
                      </td>
                    ))}
                    <td className={s.sag}>{yuzde(b.marj)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className={s.meta}>Altı çizili: o sonuç için en yüksek oran. Düşük marj üstte.</p>
          </details>
        </>
      )}
    </section>
  );
}

function FormTablosu({ takim, satirlar }: { takim: string; satirlar: FormSatiri[] }) {
  return (
    <div>
      <h3 className={d.altBaslik}>{takim}</h3>
      {satirlar.length === 0 ? <p className={s.aciklama}>Veri yok.</p> : (
        <table className={s.tablo}>
          <tbody>
            {satirlar.map((f) => (
              <tr key={f.tarih}>
                <td className={s.soluk}>{kisaTarih(f.tarih)}</td>
                <td>{f.rakip} <span className={s.soluk}>({f.saha === "İç" ? "iç saha" : "deplasman"})</span></td>
                <td className={`${s.sag} ${s.koyu}`}>{f.skor}</td>
                <td className={s.sag}>
                  <span className={`${d.sonuc} ${d["s" + f.sonuc]}`} title={SONUC_ADI[f.sonuc]}>{f.sonuc}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

async function Detay({ parametre }: { parametre: Promise<{ id: string }> }) {
  await connection();
  const { id } = await parametre;
  const olayId = decodeURIComponent(id);
  const r = await oku<MacDetay, MacUstBilgi>("mac_detaylari");
  if (r.durum !== "tamam") return <Eksik okuma={r} komut="./kupon.sh" />;
  const m = r.zarf.veri.find((x) => x.olay_id === olayId);
  if (!m) {
    return (
      <div className={s.eksik}>
        <p>Bu maç güncel listede yok (oynanmış ya da oranlar yeniden çekilmiş olabilir).</p>
        <p><Link href="/maclar">Maçlar listesine dön</Link></p>
      </div>
    );
  }
  const mdl = m.model_ikincil;
  const etiket1x2 = { "1": `1 · ${m.ev}`, X: "X · Beraberlik", "2": `2 · ${m.dep}` };
  const etiketAu = { UST: "2,5 Üst", ALT: "2,5 Alt" };
  return (
    <>
      <header className={d.skorBasligi}>
        <p className={d.ligSatiri}>
          <span className={s.lig}>{m.lig_adi}</span>
          <span>{gunUzun(m.baslangic_tr)} · {saat(m.baslangic_tr)}</span>
        </p>
        <h1 className={d.takimlar}>{m.ev} <span className={d.karsi}>–</span> {m.dep}</h1>
        <p className={s.meta}>
          Oranlar {tamTarih(m.oran_cekim_zamani_utc)} · kaynak {m.oran_kaynagi === "oddsapi" ? "The Odds API" : "football-data.co.uk"}
        </p>
      </header>

      <div className={d.izgara}>
        <PazarBolumu baslik="Maç sonucu" pazar={m.pazarlar["1x2"]} secimler={["1", "X", "2"]} etiketler={etiket1x2} />
        <PazarBolumu baslik="2,5 gol alt / üst" pazar={m.pazarlar.au} secimler={["UST", "ALT"]} etiketler={etiketAu} />
      </div>

      {m.uyarilar.length > 0 && (
        <section className={d.bolum}>
          <h2 className={s.baslik}>Veri uyarıları</h2>
          <p className={d.etiketSatiri}><UyariEtiketleri etiketler={m.uyari_etiketleri} /></p>
          <Uyarilar liste={m.uyarilar} />
        </section>
      )}

      <section className={d.bolum}>
        <h2 className={s.baslik}>Model · ikincil bilgi</h2>
        {mdl ? (
          <>
            <table className={`${s.tablo} ${d.modelTablo}`}>
              <thead>
                <tr><th></th><th className={s.sag}>1</th><th className={s.sag}>X</th><th className={s.sag}>2</th><th className={s.sag}>2,5 Üst</th><th className={s.sag}>2,5 Alt</th></tr>
              </thead>
              <tbody>
                <tr>
                  <td className={s.koyu}>Piyasa</td>
                  {(["1", "X", "2"] as const).map((k) => <td key={k} className={`${s.sag} ${s.koyu}`}>{yuzde(m.pazarlar["1x2"]?.secenekler[k].olasilik)}</td>)}
                  {(["UST", "ALT"] as const).map((k) => <td key={k} className={`${s.sag} ${s.koyu}`}>{yuzde(m.pazarlar.au?.secenekler[k].olasilik)}</td>)}
                </tr>
                <tr>
                  <td>Dixon-Coles</td>
                  {(["1", "X", "2", "UST", "ALT"] as const).map((k) => <td key={k} className={s.sag}>{yuzde(mdl.dixon_coles[k])}</td>)}
                </tr>
                <tr>
                  <td>Elo</td>
                  {(["1", "X", "2"] as const).map((k) => <td key={k} className={s.sag}>{yuzde(mdl.elo[k])}</td>)}
                  <td className={s.sag}><span className={s.soluk}>—</span></td><td className={s.sag}><span className={s.soluk}>—</span></td>
                </tr>
              </tbody>
            </table>
            <p className={d.modelNot}>{mdl.not}</p>
            <p className={s.meta}>
              Beklenen gol: {oran(mdl.dixon_coles.beklenen_gol_ev)} – {oran(mdl.dixon_coles.beklenen_gol_dep)} ·
              Elo puanı: {sayi(mdl.elo.puan_ev)} – {sayi(mdl.elo.puan_dep)}
            </p>
          </>
        ) : (
          <p className={s.aciklama}>{m.lig === "super_lig" ? "Model bilgisi yok (takım adı eşleşmedi)." : "Şampiyonlar Ligi için model yok."}</p>
        )}
      </section>

      {m.form ? (
        <>
          <section className={d.bolum}>
            <h2 className={s.baslik}>Son 5 lig maçı</h2>
            <div className={d.izgara}>
              <FormTablosu takim={m.ev} satirlar={m.form.ev} />
              <FormTablosu takim={m.dep} satirlar={m.form.dep} />
            </div>
          </section>
          <section className={d.bolum}>
            <h2 className={s.baslik}>Aralarındaki son maçlar</h2>
            {m.ikili && m.ikili.length ? (
              <table className={`${s.tablo} ${d.ikili}`}>
                <tbody>
                  {m.ikili.map((i) => (
                    <tr key={i.tarih}>
                      <td className={s.soluk}>{kisaTarih(i.tarih)}</td>
                      <td className={s.sag}>{i.ev}</td>
                      <td className={`${s.orta} ${s.koyu}`}>{i.skor}</td>
                      <td>{i.dep}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : <p className={s.aciklama}>Kayıtlı karşılaşma yok.</p>}
          </section>
        </>
      ) : (
        <section className={d.bolum}>
          <h2 className={s.baslik}>Form ve geçmiş</h2>
          <p className={s.aciklama}>
            {m.lig === "super_lig" ? "Takım adı eşleşmediği için gösterilemiyor." : "Şampiyonlar Ligi için geçmiş maç verisi yok."}
          </p>
        </section>
      )}
    </>
  );
}

export default function Sayfa({ params }: PageProps<"/mac/[id]">) {
  return (
    <>
      <p className={d.geri}><Link href="/maclar">← Maçlar</Link></p>
      <Suspense fallback={<p className={s.meta}>Yükleniyor…</p>}>
        <Detay parametre={params} />
      </Suspense>
    </>
  );
}
