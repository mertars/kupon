#!/usr/bin/env bash
# Kupon — tek komutla kur, güncelle, arayüzü aç (macOS).
#
#   ./kupon.sh           GitHub'daki "veri" dalından son JSON'ları indirir (git) ve arayüzü açar
#   ./kupon.sh --hizli   indirme yapmadan yalnızca arayüzü açar
#   ./kupon.sh --yerel   veriyi bu bilgisayarda üretir (football-data.co.uk + The Odds API; .env anahtarı)
#
# Veri her gün GitHub Actions'ta üretilir (.github/workflows/guncelle.yml).
# macOS'un varsayılan bash 3.2 sürümüyle uyumludur.
set -euo pipefail

KOK="$(cd "$(dirname "$0")" && pwd)"
cd "$KOK"

PY_MIN="3.11"
NODE_MIN=20
PORT="${KUPON_PORT:-3000}"
VENV="$KOK/py/.venv"
VPY="$VENV/bin/python"
HIZLI=0
YEREL=0
VERI_YENI=0   # bu çalıştırmada geçmiş veri yeni indirildiyse 1 (aynı veri tekrar güncellenmez)

case "${1:-}" in
  "") ;;
  --hizli) HIZLI=1 ;;
  --yerel) YEREL=1 ;;
  -h|--yardim|--help) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
  *) echo "Bilinmeyen seçenek: $1 (kullanım: ./kupon.sh [--hizli | --yerel])" >&2; exit 2 ;;
esac

adim() { printf '\n==> %s\n' "$*"; }
bilgi() { printf '    %s\n' "$*"; }
dur() { printf '\nHATA: %s\n' "$*" >&2; exit 1; }

ozet_al() {  # dosya içeriğinin özeti (kurulumun güncel olup olmadığını anlamak için)
  if command -v shasum >/dev/null 2>&1; then shasum -a 256 "$@" | shasum -a 256 | cut -d' ' -f1
  else sha256sum "$@" | sha256sum | cut -d' ' -f1; fi
}

# ---------------------------------------------------------------- gereksinimler
python_bul() {
  local aday
  for aday in python3.14 python3.13 python3.12 python3.11 python3; do
    if command -v "$aday" >/dev/null 2>&1 && \
       "$aday" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
      command -v "$aday"; return 0
    fi
  done
  return 1
}

gereksinimleri_denetle() {
  adim "Gereksinimler"
  local eksik=0
  if PY="$(python_bul)"; then
    bilgi "Python: $("$PY" --version 2>&1) ($PY)"
  else
    bilgi "Python $PY_MIN veya üstü bulunamadı. Kurmak için: brew install python@3.12"
    bilgi "  (Homebrew yoksa: https://brew.sh ya da https://www.python.org/downloads/macos/)"
    eksik=1
  fi
  if command -v node >/dev/null 2>&1 && command -v npm >/dev/null 2>&1; then
    local surum
    surum="$(node -p 'process.versions.node.split(".")[0]')"
    if [ "$surum" -ge "$NODE_MIN" ]; then
      bilgi "Node.js: $(node -v)"
    else
      bilgi "Node.js $(node -v) eski; $NODE_MIN veya üstü gerekli. Güncellemek için: brew install node"
      eksik=1
    fi
  else
    bilgi "Node.js bulunamadı ($NODE_MIN veya üstü gerekli). Kurmak için: brew install node"
    bilgi "  (ya da https://nodejs.org)"
    eksik=1
  fi
  if ! command -v git >/dev/null 2>&1; then
    bilgi "git bulunamadı. Kurmak için: xcode-select --install"
    eksik=1
  fi
  [ "$eksik" -eq 0 ] || dur "Eksikleri kurup ./kupon.sh komutunu tekrar çalıştır."
}

# ---------------------------------------------------------------- kurulum (gerekirse)
python_kur() {
  local isaret="$VENV/.kupon_kurulum" ozet
  ozet="$(ozet_al py/pyproject.toml)"
  if [ -x "$VPY" ] && [ -f "$isaret" ] && [ "$(cat "$isaret")" = "$ozet" ]; then
    return 0
  fi
  adim "Python ortamı kuruluyor (py/.venv)"
  [ -x "$VPY" ] || "$PY" -m venv "$VENV"
  calistir_ozetle '^$' "$VPY" -m pip install -q --upgrade pip
  calistir_ozetle '^$' "$VPY" -m pip install -q -e "py[dev]"
  printf '%s' "$ozet" > "$isaret"
  bilgi "Tamam."
}

web_kur() {
  local isaret="web/node_modules/.kupon_kurulum" ozet
  ozet="$(ozet_al web/package.json web/package-lock.json)"
  if [ -d web/node_modules ] && [ -f "$isaret" ] && [ "$(cat "$isaret")" = "$ozet" ]; then
    return 0
  fi
  adim "Web paketleri kuruluyor (web/node_modules)"
  (cd web && npm ci --no-audit --no-fund --loglevel=error)
  printf '%s' "$ozet" > "$isaret"
  bilgi "Tamam."
}

anahtar_var() {
  [ -f .env ] && grep -Eq '^ODDS_API_KEY=.+' .env
}

env_olustur() {
  [ -f .env ] && return 0
  adim ".env oluşturuluyor"
  cp .env.example .env
  chmod 600 .env
  bilgi "The Odds API anahtarı (ücretsiz: https://the-odds-api.com/#get-access)."
  bilgi "Yazarken ekranda görünmez. Boş bırakırsan Süper Lig oranları yedek kaynaktan alınır,"
  bilgi "Şampiyonlar Ligi gelmez; sonra .env dosyasına ODDS_API_KEY=... olarak yazabilirsin."
  local anahtar="" satir gecici
  printf '    ODDS_API_KEY: '
  IFS= read -r -s anahtar || true
  printf '\n'
  anahtar="$(printf '%s' "$anahtar" | tr -d '[:space:]')"
  if [ -n "$anahtar" ]; then
    gecici="$(mktemp "$KOK/.env.XXXXXX")"
    # Yalnızca bash yerleşik komutlarıyla yazılır: anahtar ekrana ve işlem listesine düşmez.
    while IFS= read -r satir || [ -n "$satir" ]; do
      case "$satir" in
        ODDS_API_KEY=*) printf 'ODDS_API_KEY=%s\n' "$anahtar" ;;
        *) printf '%s\n' "$satir" ;;
      esac
    done < .env > "$gecici"
    chmod 600 "$gecici"
    mv "$gecici" .env
    bilgi "Anahtar .env dosyasına yazıldı."
  else
    bilgi "Anahtar girilmedi."
  fi
  anahtar=""
}

veri_kur() {
  if [ -f data/kupon.sqlite ] && "$VPY" -c "
import sqlite3, sys
c = sqlite3.connect('data/kupon.sqlite')
sys.exit(0 if c.execute(\"SELECT COUNT(*) FROM sqlite_master WHERE name='maclar'\").fetchone()[0] else 1)
" 2>/dev/null; then
    return 0
  fi
  adim "Süper Lig geçmiş verisi indiriliyor ve birleştiriliyor (football-data.co.uk, ~1 dk)"
  calistir_ozetle 'İndirme|maclar:|Sorunlar' "$VPY" -m kupon.veri hepsi
  VERI_YENI=1
}

# ---------------------------------------------------------------- güncelleme
calistir_ozetle() {  # komutu çalıştırır; başarısızsa tüm çıktıyı gösterip durur, başarılıysa özet satırları
  local desen="$1"; shift
  local log
  log="$(mktemp)"
  if ! "$@" > "$log" 2>&1; then
    cat "$log" >&2; rm -f "$log"
    dur "Komut başarısız: $*"
  fi
  grep -E "$desen" "$log" | sed 's/^/    /' || true
  rm -f "$log"
}

kredi_satiri() {
  local cikti
  cikti="$("$VPY" -m kupon.guncel kredi)"
  printf '%s\n' "$cikti" | sed -n '1p'
}

guncelle() {
  if [ "$VERI_YENI" -eq 0 ]; then
    adim "Bu sezonun sonuçları güncelleniyor"
    calistir_ozetle 'İndirme|maclar:|Sorunlar' "$VPY" -m kupon.veri hepsi
  fi

  if anahtar_var; then
    adim "Oranlar güncelleniyor (The Odds API)"
    # Kredi sınırı kodda zorunlu: aşılacaksa çağrı yapılmaz, Süper Lig için yedek kaynak kullanılır.
    "$VPY" -m kupon.guncel cek
    bilgi "$(kredi_satiri)"
  else
    adim "Oranlar güncelleniyor (yedek: football-data.co.uk, yalnızca Süper Lig)"
    bilgi "ODDS_API_KEY yok; Şampiyonlar Ligi oranları gelmez."
    "$VPY" -m kupon.guncel yedek
  fi

  adim "Kuponlar oluşturuluyor (3×3, bugünden itibaren 3 gün)"
  calistir_ozetle 'aday maç|JSON:' "$VPY" -m kupon.oneri oner --kupon 3 --mac 3
}

# ---------------------------------------------------------------- "veri" dalı (varsayılan)
VERI_DOSYALARI="kuponlar.json mac_detaylari.json guncelleme.json"

veri_dalini_indir() {
  adim "Son veri indiriliyor (GitHub, \"veri\" dalı)"
  git rev-parse --git-dir >/dev/null 2>&1 || dur "Bu klasör bir git klonu değil (git clone ile indir)."
  mkdir -p data/export
  local hata f
  if hata="$(git fetch -q origin "+refs/heads/veri:refs/remotes/origin/veri" 2>&1)"; then
    for f in $VERI_DOSYALARI; do
      if git show "origin/veri:$f" > "data/export/$f.tmp" 2>/dev/null; then
        mv "data/export/$f.tmp" "data/export/$f"
      else
        rm -f "data/export/$f.tmp"
        bilgi "Uyarı: veri dalında $f yok."
      fi
    done
    "$VPY" - <<'PY' || true
import json
from kupon.ayarlar import EXPORT_DIZINI
try:
    g = json.loads((EXPORT_DIZINI / "guncelleme.json").read_text(encoding="utf-8"))
    k = json.loads((EXPORT_DIZINI / "kuponlar.json").read_text(encoding="utf-8"))
    u = g.get("ust_bilgi", {})
    print(f"    Veri üretimi: {g['olusturulma']} UTC · bu ay {u.get('bu_ay_kullanilan_kredi')} / {u.get('aylik_sinir')} kredi · "
          f"{k['ust_bilgi'].get('aday_mac_sayisi')} aday maç")
except Exception as e:
    print(f"    (durum okunamadı: {e})")
PY
  else
    bilgi "İndirilemedi: $(printf '%s' "$hata" | sed -n '1p')"
    if [ -f data/export/kuponlar.json ] && [ -f data/export/mac_detaylari.json ]; then
      bilgi "Eldeki (eski) veriyle devam ediliyor."
    else
      dur "Veri yok. \"veri\" dalı henüz oluşmadıysa GitHub'da Actions → \"Veriyi güncelle\" → Run workflow ile bir kez çalıştır."
    fi
  fi
}

# ---------------------------------------------------------------- arayüz
web_derle() {
  local kimlik="web/.next/BUILD_ID"
  if [ -f "$kimlik" ] && [ -z "$(find web/src web/package.json web/next.config.ts -newer "$kimlik" 2>/dev/null | head -1)" ]; then
    return 0
  fi
  adim "Arayüz derleniyor"
  (cd web && npm run build --silent >/dev/null) || dur "Derleme başarısız. Ayrıntı için: cd web && npm run build"
  bilgi "Tamam."
}

port_dolu() {
  (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null
}

baslat() {
  local p="$PORT" deneme=0
  while port_dolu "$p"; do
    p=$((p + 1)); deneme=$((deneme + 1))
    [ "$deneme" -lt 20 ] || dur "Boş port bulunamadı ($PORT–$p)."
  done
  local adres="http://127.0.0.1:$p"
  adim "Arayüz başlatılıyor: $adres"
  (cd web && exec ./node_modules/.bin/next start -H 127.0.0.1 -p "$p") &
  SUNUCU=$!
  trap 'kill "$SUNUCU" 2>/dev/null || true' EXIT INT TERM
  local i=0
  until curl -s -o /dev/null "$adres"; do
    i=$((i + 1))
    if [ "$i" -gt 60 ] || ! kill -0 "$SUNUCU" 2>/dev/null; then dur "Sunucu başlamadı."; fi
    sleep 0.5
  done
  if command -v open >/dev/null 2>&1; then
    open "$adres"
    bilgi "Tarayıcıda açıldı."
  else
    bilgi "Tarayıcıda aç: $adres"
  fi
  bilgi "Durdurmak için Ctrl+C."
  wait "$SUNUCU"
}

# ---------------------------------------------------------------- akış
gereksinimleri_denetle

if [ "$HIZLI" -eq 1 ]; then
  [ -x "$VPY" ] && [ -d web/node_modules ] || dur "Kurulum yok. Önce ./kupon.sh çalıştır."
  [ -f data/export/kuponlar.json ] || dur "Veri yok. Önce ./kupon.sh çalıştır."
  python_kur
  web_kur
  bilgi "Hızlı mod: veri indirilmedi."
elif [ "$YEREL" -eq 1 ]; then
  python_kur
  web_kur
  env_olustur
  veri_kur
  guncelle
else
  python_kur   # formlar (kupon oluştur, oranlarım) Python ile hesaplar; SQLite gerekmez
  web_kur
  veri_dalini_indir
fi

web_derle
baslat
