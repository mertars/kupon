import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { gunUzun, oran, saat, tamTarih, yuzde } from "@/lib/bicim";
import { oku, type MacDetay, type MacUstBilgi } from "@/lib/veri";
import { Eksik, UyariEtiketleri } from "../bilesenler";
import s from "../ortak.module.css";
import m from "./maclar.module.css";

type Filtre = { lig?: string; gun?: string };

function filtreBaglantisi(f: Filtre, degisim: Filtre): string {
  const p = new URLSearchParams();
  const yeni = { ...f, ...degisim };
  if (yeni.lig) p.set("lig", yeni.lig);
  if (yeni.gun) p.set("gun", yeni.gun);
  const q = p.toString();
  return q ? `/maclar?${q}` : "/maclar";
}

function Hucre({ olasilik, oranDegeri }: { olasilik?: number; oranDegeri?: number }) {
  if (olasilik === undefined) return <td className={s.sag}><span className={s.soluk}>—</span></td>;
  return (
    <td className={s.sag}>
      <span className={m.olasilik}>{yuzde(olasilik)}</span>
      <span className={m.oran}>{oran(oranDegeri)}</span>
    </td>
  );
}

async function Liste({ arama }: { arama: Promise<Record<string, string | string[] | undefined>> }) {
  await connection();
  const a = await arama;
  const f: Filtre = {
    lig: typeof a.lig === "string" ? a.lig : undefined,
    gun: typeof a.gun === "string" ? a.gun : undefined,
  };
  const r = await oku<MacDetay, MacUstBilgi>("mac_detaylari");
  if (r.durum !== "tamam") return <Eksik okuma={r} komut="./kupon.sh" />;
  const u = r.zarf.ust_bilgi!;
  const maclar = r.zarf.veri.filter((x) => (!f.lig || x.lig === f.lig) && (!f.gun || x.gun === f.gun));
  const gunler = u.gunler.filter((g) => maclar.some((x) => x.gun === g));

  return (
    <>
      <div className={m.filtreler}>
        <div className={m.filtreGrup}>
          <span className={m.filtreAd}>Lig</span>
          <Link href={filtreBaglantisi(f, { lig: undefined })} className={!f.lig ? m.secili : undefined}>Tümü</Link>
          {Object.entries(u.ligler).map(([k, ad]) => (
            <Link key={k} href={filtreBaglantisi(f, { lig: k })} className={f.lig === k ? m.secili : undefined}>{ad}</Link>
          ))}
        </div>
        <div className={m.filtreGrup}>
          <span className={m.filtreAd}>Gün</span>
          <Link href={filtreBaglantisi(f, { gun: undefined })} className={!f.gun ? m.secili : undefined}>Tümü</Link>
          {u.gunler.map((g) => (
            <Link key={g} href={filtreBaglantisi(f, { gun: g })} className={f.gun === g ? m.secili : undefined}>
              {g.slice(8, 10)}.{g.slice(5, 7)}
            </Link>
          ))}
        </div>
      </div>
      <p className={s.meta}>
        {maclar.length} maç · oranlar {u.son_cekim_utc ? tamTarih(u.son_cekim_utc) : "—"} itibarıyla · yüzde: piyasanın marjsız olasılığı, altındaki sayı: oran
      </p>

      {maclar.length === 0 && <p className={s.aciklama}>Bu filtreyle maç yok.</p>}

      {gunler.map((g) => (
        <section key={g} className={m.gun}>
          <h2 className={s.baslik}>{gunUzun(`${g}T12:00:00+03:00`)}</h2>
          <table className={`${s.tablo} ${m.sabit}`}>
            <colgroup>
              <col style={{ width: 70 }} /><col />
              <col style={{ width: 92 }} /><col style={{ width: 92 }} /><col style={{ width: 92 }} />
              <col style={{ width: 92 }} /><col style={{ width: 92 }} />
            </colgroup>
            <thead>
              <tr>
                <th>Saat</th><th>Maç</th>
                <th className={s.sag}>1</th><th className={s.sag}>X</th><th className={s.sag}>2</th>
                <th className={s.sag}>2,5 Üst</th><th className={s.sag}>2,5 Alt</th>
              </tr>
            </thead>
            <tbody>
              {maclar.filter((x) => x.gun === g).map((x) => {
                const p = x.pazarlar["1x2"]?.secenekler;
                const au = x.pazarlar.au?.secenekler;
                return (
                  <tr key={x.olay_id}>
                    <td className={m.saat}>{saat(x.baslangic_tr)}</td>
                    <td>
                      <Link href={`/mac/${encodeURIComponent(x.olay_id)}`} className={m.mac}>{x.ev} – {x.dep}</Link>
                      <span className={m.macAlt}>
                        <span className={s.lig}>{x.lig_kisa}</span>
                        <UyariEtiketleri etiketler={x.uyari_etiketleri} />
                      </span>
                    </td>
                    <Hucre olasilik={p?.["1"].olasilik} oranDegeri={p?.["1"].oran} />
                    <Hucre olasilik={p?.X.olasilik} oranDegeri={p?.X.oran} />
                    <Hucre olasilik={p?.["2"].olasilik} oranDegeri={p?.["2"].oran} />
                    <Hucre olasilik={au?.UST.olasilik} oranDegeri={au?.UST.oran} />
                    <Hucre olasilik={au?.ALT.olasilik} oranDegeri={au?.ALT.oran} />
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>
      ))}
    </>
  );
}

export default function Sayfa({ searchParams }: PageProps<"/maclar">) {
  return (
    <>
      <h1 className={s.sayfaBasligi}>Maçlar</h1>
      <Suspense fallback={<p className={s.meta}>Yükleniyor…</p>}>
        <Liste arama={searchParams} />
      </Suspense>
    </>
  );
}
