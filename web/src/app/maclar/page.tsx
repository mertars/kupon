import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { gunUzun, oran, saat, tamTarih, yuzde } from "@/lib/bicim";
import { oku, type MacDetay, type MacUstBilgi } from "@/lib/veri";
import { Eksik } from "../bilesenler";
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

async function Liste({ arama }: { arama: Promise<Record<string, string | string[] | undefined>> }) {
  await connection();
  const a = await arama;
  const f: Filtre = {
    lig: typeof a.lig === "string" ? a.lig : undefined,
    gun: typeof a.gun === "string" ? a.gun : undefined,
  };
  const r = await oku<MacDetay, MacUstBilgi>("mac_detaylari");
  if (r.durum !== "tamam") return <Eksik okuma={r} komut="py/.venv/bin/python -m kupon.guncel cek" />;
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
        <span className={s.meta}>
          {maclar.length} maç · oranların çekildiği an {u.son_cekim_utc ? tamTarih(u.son_cekim_utc) : "—"}
        </span>
      </div>

      {maclar.length === 0 && <p className={s.soluk}>Bu filtreyle maç yok.</p>}

      {gunler.map((g) => (
        <section key={g} className={m.gun}>
          <h2 className={s.baslik}>{gunUzun(`${g}T12:00:00+03:00`)}</h2>
          <table className={`${s.tablo} ${m.sabit}`}>
            <colgroup>
              <col style={{ width: 56 }} /><col style={{ width: 44 }} /><col />
              <col style={{ width: 96 }} /><col style={{ width: 96 }} /><col style={{ width: 96 }} />
              <col style={{ width: 96 }} /><col style={{ width: 96 }} />
              <col style={{ width: 150 }} /><col style={{ width: 64 }} /><col style={{ width: 68 }} />
            </colgroup>
            <thead>
              <tr>
                <th>Saat</th>
                <th>Lig</th>
                <th>Maç</th>
                <th className={s.sag}>1</th>
                <th className={s.sag}>X</th>
                <th className={s.sag}>2</th>
                <th className={s.sag}>2,5 Ü</th>
                <th className={s.sag}>2,5 A</th>
                <th>Referans</th>
                <th className={s.sag}>Marj</th>
                <th className={s.sag}>Uyarı</th>
              </tr>
            </thead>
            <tbody>
              {maclar.filter((x) => x.gun === g).map((x) => {
                const p = x.pazarlar["1x2"];
                const au = x.pazarlar.au;
                return (
                  <tr key={x.olay_id}>
                    <td className={s.soluk}>{saat(x.baslangic_tr)}</td>
                    <td><span className={s.etiket}>{x.lig_kisa}</span></td>
                    <td>
                      <Link href={`/mac/${encodeURIComponent(x.olay_id)}`} className={s.koyu}>{x.ev} – {x.dep}</Link>
                    </td>
                    {(["1", "X", "2"] as const).map((k) => (
                      <td key={k} className={s.sag}>
                        {p ? <>{yuzde(p.secenekler[k].olasilik)} <span className={m.oran}>{oran(p.secenekler[k].oran)}</span></> : "—"}
                      </td>
                    ))}
                    {(["UST", "ALT"] as const).map((k) => (
                      <td key={k} className={s.sag}>
                        {au ? <>{yuzde(au.secenekler[k].olasilik)} <span className={m.oran}>{oran(au.secenekler[k].oran)}</span></> : "—"}
                      </td>
                    ))}
                    <td className={s.kucuk}>{p?.referans_adi ?? "—"}</td>
                    <td className={s.sag}>{p ? yuzde(p.marj) : "—"}</td>
                    <td className={s.sag}>{x.uyarilar.length ? <span className={m.uyariSayisi}>{x.uyarilar.length}</span> : ""}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>
      ))}
      <p className={s.meta}>
        Yüzdeler piyasanın marjsız (Shin) olasılığı; yanındaki sayı referans bahisçinin oranı. Referans sırası: Pinnacle → Bet365 → bahisçi ortalaması.
      </p>
    </>
  );
}

export default function Sayfa({ searchParams }: PageProps<"/maclar">) {
  return (
    <>
      <h1 className={s.baslik}>Maçlar</h1>
      <Suspense fallback={<p className={s.meta}>Yükleniyor…</p>}>
        <Liste arama={searchParams} />
      </Suspense>
    </>
  );
}
