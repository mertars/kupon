import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { gunUzun, kisaTarih, oran, saat, sayi, tamTarih, yuzde } from "@/lib/bicim";
import { oku, type FormSatiri, type MacDetay, type MacUstBilgi, type Pazar } from "@/lib/veri";
import { Eksik, OlasilikCubuklari, Uyarilar } from "../../bilesenler";
import s from "../../ortak.module.css";
import d from "./mac.module.css";

const ETIKET: Record<string, string> = { "1": "1", X: "X", "2": "2", UST: "2,5 üst", ALT: "2,5 alt" };

function PazarBolumu({ baslik, pazar, secimler }: { baslik: string; pazar?: Pazar; secimler: string[] }) {
  if (!pazar) {
    return (
      <section className={d.bolum}>
        <h2 className={s.baslik}>{baslik}</h2>
        <p className={s.soluk}>Bu pazar için oran yok.</p>
      </section>
    );
  }
  return (
    <section className={d.bolum}>
      <h2 className={s.baslik}>{baslik}</h2>
      <OlasilikCubuklari
        cubuklar={secimler.map((k) => ({ etiket: ETIKET[k], olasilik: pazar.secenekler[k].olasilik, oran: pazar.secenekler[k].oran }))}
      />
      <p className={`${s.meta} ${d.alt}`}>
        Piyasa, marjsız (Shin). Referans: {pazar.referans_adi} · marj {yuzde(pazar.marj)} · {pazar.bahisci_sayisi} bahisçi
      </p>
      <table className={`${s.tablo} ${d.bahisciTablo}`}>
        <thead>
          <tr>
            <th>Bahisçi</th>
            {secimler.map((k) => <th key={k} className={s.sag}>{ETIKET[k]}</th>)}
            <th className={s.sag}>Marj</th>
          </tr>
        </thead>
        <tbody>
          {pazar.bahisciler.map((b) => (
            <tr key={b.bahisci}>
              <td>
                {b.ad} {b.ad === pazar.referans_adi && <span className={s.etiket}>referans</span>}
              </td>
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
      <p className={s.meta}>Kalın oran: o sonuç için en yüksek oran. Marja göre sıralı (düşük marj üstte).</p>
    </section>
  );
}

function FormTablosu({ takim, satirlar }: { takim: string; satirlar: FormSatiri[] }) {
  return (
    <div>
      <h3 className={d.altBaslik}>{takim} · son {satirlar.length} lig maçı</h3>
      {satirlar.length === 0 ? <p className={s.soluk}>Veri yok.</p> : (
        <table className={s.tablo}>
          <tbody>
            {satirlar.map((f) => (
              <tr key={f.tarih}>
                <td className={s.soluk}>{kisaTarih(f.tarih)}</td>
                <td className={s.soluk}>{f.saha}</td>
                <td>{f.rakip}</td>
                <td className={s.sag}>{f.skor}</td>
                <td className={s.orta}><span className={`${d.sonuc} ${d["s" + f.sonuc]}`}>{f.sonuc}</span></td>
                <td className={s.kucuk}>
                  {f.hukmen && <span className={s.etiket}>hükmen</span>} {f.eski && <span className={s.etiket}>1 yıldan eski</span>}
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
  if (r.durum !== "tamam") return <Eksik okuma={r} komut="py/.venv/bin/python -m kupon.guncel cek" />;
  const m = r.zarf.veri.find((x) => x.olay_id === olayId);
  if (!m) {
    return (
      <div className={s.eksik}>
        <p>Bu maç güncel listede yok (oynanmış ya da oranlar yeniden çekilmiş olabilir).</p>
        <p className={s.kucuk}><Link href="/maclar">Maçlar listesine dön</Link></p>
      </div>
    );
  }
  const mdl = m.model_ikincil;
  return (
    <>
      <header className={d.skorBasligi}>
        <div className={d.ligSatiri}>
          <span className={s.etiket}>{m.lig_adi}</span>
          <span>{gunUzun(m.baslangic_tr)} · {saat(m.baslangic_tr)}</span>
          <span className={s.meta}>oranlar {tamTarih(m.oran_cekim_zamani_utc)} · kaynak {m.oran_kaynagi === "oddsapi" ? "The Odds API" : "football-data.co.uk"}</span>
        </div>
        <h1 className={d.takimlar}>
          <span>{m.ev}</span><span className={d.karsi}>–</span><span>{m.dep}</span>
        </h1>
      </header>

      <div className={d.izgara}>
        <PazarBolumu baslik="1 / X / 2" pazar={m.pazarlar["1x2"]} secimler={["1", "X", "2"]} />
        <PazarBolumu baslik="2,5 gol alt / üst" pazar={m.pazarlar.au} secimler={["UST", "ALT"]} />
      </div>

      <div className={d.izgara}>
        <section className={d.bolum}>
          <h2 className={s.baslik}>Veri uyarıları</h2>
          {m.uyarilar.length ? <Uyarilar liste={m.uyarilar} /> : <p className={s.soluk}>Uyarı yok.</p>}
        </section>
        <section className={d.bolum}>
          <h2 className={s.baslik}>Model <span className={d.ikincil}>ikincil bilgi</span></h2>
          {mdl ? (
            <>
              <table className={s.tablo}>
                <thead>
                  <tr><th></th><th className={s.sag}>1</th><th className={s.sag}>X</th><th className={s.sag}>2</th><th className={s.sag}>2,5 Ü</th><th className={s.sag}>2,5 A</th></tr>
                </thead>
                <tbody>
                  <tr>
                    <td>Piyasa</td>
                    {(["1", "X", "2"] as const).map((k) => <td key={k} className={s.sag}>{yuzde(m.pazarlar["1x2"]?.secenekler[k].olasilik)}</td>)}
                    {(["UST", "ALT"] as const).map((k) => <td key={k} className={s.sag}>{yuzde(m.pazarlar.au?.secenekler[k].olasilik)}</td>)}
                  </tr>
                  <tr className={s.soluk}>
                    <td>Dixon-Coles</td>
                    {(["1", "X", "2", "UST", "ALT"] as const).map((k) => <td key={k} className={s.sag}>{yuzde(mdl.dixon_coles[k])}</td>)}
                  </tr>
                  <tr className={s.soluk}>
                    <td>Elo</td>
                    {(["1", "X", "2"] as const).map((k) => <td key={k} className={s.sag}>{yuzde(mdl.elo[k])}</td>)}
                    <td className={s.sag}>—</td><td className={s.sag}>—</td>
                  </tr>
                </tbody>
              </table>
              <p className={s.meta}>
                Beklenen gol (DC): {oran(mdl.dixon_coles.beklenen_gol_ev)} – {oran(mdl.dixon_coles.beklenen_gol_dep)} ·
                Elo puanı: {sayi(mdl.elo.puan_ev)} – {sayi(mdl.elo.puan_dep)} ·
                eğitim: {sayi(mdl.egitim.dc_mac)} maç, son {kisaTarih(mdl.egitim.son_mac_tarihi)}
              </p>
              <p className={d.modelNot}>{mdl.not}</p>
            </>
          ) : (
            <p className={s.soluk}>{m.lig === "super_lig" ? "Model bilgisi yok (takım eşleşmedi)." : "Şampiyonlar Ligi için model yok."}</p>
          )}
        </section>
      </div>

      {!m.form && (
        <section className={d.bolum}>
          <h2 className={s.baslik}>Son form ve ikili geçmiş</h2>
          <p className={s.soluk}>
            {m.lig === "super_lig" ? "Takım adı eşleşmediği için geçmiş veri gösterilemiyor." : "Şampiyonlar Ligi için geçmiş maç verisi yok."}
          </p>
        </section>
      )}
      {m.form && <>
      <section className={d.bolum}>
        <h2 className={s.baslik}>Son form</h2>
        {m.form ? (
          <div className={d.izgara}>
            <FormTablosu takim={m.ev} satirlar={m.form.ev} />
            <FormTablosu takim={m.dep} satirlar={m.form.dep} />
          </div>
        ) : <p className={s.soluk}>Bu maç için geçmiş lig verisi yok.</p>}
      </section>

      <section className={d.bolum}>
        <h2 className={s.baslik}>İkili geçmiş · Süper Lig</h2>
        {m.ikili && m.ikili.length ? (
          <table className={`${s.tablo} ${d.ikili}`}>
            <tbody>
              {m.ikili.map((i) => (
                <tr key={i.tarih}>
                  <td className={s.soluk}>{kisaTarih(i.tarih)}</td>
                  <td className={s.soluk}>{i.sezon}</td>
                  <td className={s.sag}>{i.ev}</td>
                  <td className={`${s.orta} ${s.koyu}`}>{i.skor}</td>
                  <td>{i.dep}</td>
                  <td>{i.hukmen && <span className={s.etiket}>hükmen</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : <p className={s.soluk}>Kayıtlı karşılaşma yok.</p>}
      </section>
      </>}
    </>
  );
}

export default function Sayfa({ params }: PageProps<"/mac/[id]">) {
  return (
    <>
      <p className={s.meta}><Link href="/maclar">← Maçlar</Link></p>
      <Suspense fallback={<p className={s.meta}>Yükleniyor…</p>}>
        <Detay parametre={params} />
      </Suspense>
    </>
  );
}
