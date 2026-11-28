/**
 * Python komutlarını çalıştırır (yalnızca sunucuda). Hesap Python'da yapılır,
 * sonuç data/export/*.json dosyasına yazılır; arayüz yalnızca onu okur.
 * Kabuk kullanılmaz: argümanlar dizi olarak geçirilir.
 */
import "server-only";
import { execFile } from "node:child_process";
import path from "node:path";
import { kokDizin } from "./veri";

export type CalismaSonucu = { ok: boolean; stdout: string; stderr: string; komut: string };

export function pythonYolu(): string {
  if (process.env.KUPON_PYTHON) return process.env.KUPON_PYTHON;
  return process.platform === "win32"
    ? path.join(kokDizin(), "py", ".venv", "Scripts", "python.exe")
    : path.join(kokDizin(), "py", ".venv", "bin", "python");
}

/** Kullanıcıya gösterilecek, elle çalıştırılabilir komut metni. */
export function komutMetni(args: string[]): string {
  const goster = args.map((a) => (/^[\w./:,=-]+$/.test(a) ? a : `'${a.replace(/'/g, "'\\''")}'`));
  return `py/.venv/bin/python -m ${goster.join(" ")}`;
}

export function pythonCalistir(args: string[], zamanAsimiMs = 180_000): Promise<CalismaSonucu> {
  const komut = komutMetni(args);
  return new Promise((coz) => {
    execFile(
      /*turbopackIgnore: true*/ pythonYolu(),
      ["-m", ...args],
      { cwd: kokDizin(), timeout: zamanAsimiMs, maxBuffer: 4 * 1024 * 1024,
        env: { ...process.env, PYTHONIOENCODING: "utf-8" } },
      (hata, stdout, stderr) => {
        coz({ ok: !hata, stdout: String(stdout), stderr: hata && !stderr ? String(hata.message) : String(stderr), komut });
      },
    );
  });
}
