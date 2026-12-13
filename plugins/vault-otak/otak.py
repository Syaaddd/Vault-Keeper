"""Simpan otak: tiap giliran chat yang layak dicatat ditulis ke kotak masuk vault.

Tujuan: pertanyaan dan pengetahuan baru yang muncul saat chat tidak hilang, tapi
masuk ke vault sebagai bahan berpikir agent di sesi berikutnya.

Hanya menulis berkas markdown di vault. Tidak memanggil LLM, tidak menyentuh note
lain, tidak pernah melempar error ke agent (pemanggilnya membungkus try/except dan
Hermes sendiri sudah menelan error hook).
"""

from __future__ import annotations

import hashlib
import os
import re
from datetime import datetime
from pathlib import Path

# --- tempat dan penamaan -------------------------------------------------------

VAULT_ENV = ("OBSIDIAN_VAULT_PATH", "VAULT_PATH", "VAULT")

# Nama folder 06-Memory untuk tiap profil. Profil tak dikenal -> nama folder dibersihkan
# dari profilnya sendiri (mis. "remotion-content-creator-budi" -> "Budi").
PROFIL_FOLDER = {
    "default": "MINJU",
    "research---bagas": "Bagas",
    "jobs-hunter---agus": "Agus",
    "developer-wahyu": "Wahyu",
    "remotion-content-creator-budi": "Budi",
    "minecraft-developer-eko-s-assistant": "Eko",
}

MAKS_TANYA = 700
MAKS_JAWAB = 1800
MAKS_BERKAS = 512 * 1024

SAPAAN = re.compile(
    r"^(hai|hi|halo|hallo|hey|hello|p|ping|tes|test|ok|oke|sip|mantap|thanks|thx|"
    r"makasih|terima kasih|selamat pagi|selamat siang|selamat malam|malam|pagi)\b",
    re.IGNORECASE,
)

RAHASIA = [
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9\-]{10,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\b(api[_-]?key|apikey|password|passwd|token|secret|bearer)\b\s*[:=]\s*\S{12,}"),
    re.compile(r"(?i)\bAQ\.[A-Za-z0-9_\-]{20,}"),
]


def vault_path() -> Path:
    for k in VAULT_ENV:
        v = os.environ.get(k)
        if v:
            return Path(v)
    return Path("D:/obsidian/AsistenObsidian")


def profil() -> str:
    return (
        os.environ.get("HERMES_SESSION_PROFILE")
        or os.environ.get("HERMES_PROFILE")
        or os.environ.get("HERMES_PROFILE_NAME")
        or "default"
    )


def folder_agent(p: str) -> str:
    if p in PROFIL_FOLDER:
        return PROFIL_FOLDER[p]
    bersih = re.sub(r"[^A-Za-z0-9]+", " ", p).split()
    return bersih[-1].capitalize() if bersih else "Lain"


def berkas_kotak_masuk(vault: Path, folder: str, kini: datetime | None = None) -> Path:
    kini = kini or datetime.now()
    return vault / "06-Memory" / folder / f"Otak - kotak masuk {kini:%Y-%m}.md"


# --- penyaring isi ------------------------------------------------------------


def potong(teks: str, batas: int) -> str:
    teks = (teks or "").strip()
    if len(teks) <= batas:
        return teks
    potong_awal = teks[:batas]
    spasi = potong_awal.rfind(" ")
    if spasi > batas * 0.6:
        potong_awal = potong_awal[:spasi]
    return potong_awal.rstrip() + " …[dipotong]"


def sunting_rahasia(teks: str) -> tuple[str, int]:
    """Ganti pola yang mirip kredensial. Balikan (teks, jumlah yang disunting)."""
    n = 0
    for pola in RAHASIA:
        teks, k = pola.subn("[rahasia disunting]", teks)
        n += k
    return teks, n


def layak(tanya: str, jawab: str) -> bool:
    t = (tanya or "").strip()
    j = (jawab or "").strip()
    if len(t) < 12 or len(j) < 40:
        return False
    if len(t) < 25 and SAPAAN.match(t):
        return False
    return True


def sidik(tanya: str, jawab: str) -> str:
    h = hashlib.sha1((tanya + "\x00" + jawab).encode("utf-8", "replace")).hexdigest()
    return h[:12]


def entri(tanya: str, jawab: str, platform: str = "", kini: datetime | None = None) -> str:
    kini = kini or datetime.now()
    t, r1 = sunting_rahasia(potong(tanya, MAKS_TANYA))
    j, r2 = sunting_rahasia(potong(jawab, MAKS_JAWAB))
    kepala = f"## {kini:%d %b %Y %H:%M}"
    if platform:
        kepala += f" · {platform}"
    kepala += f" <!-- h:{sidik(tanya, jawab)} -->"
    baris = [kepala, "", f"**Tanya:** {t}", "", f"**Jawab:** {j}", ""]
    if r1 + r2:
        baris.insert(1, "")
        baris.insert(1, f"> {r1 + r2} pola mirip kredensial disunting sebelum disimpan.")
    return "\n".join(baris) + "\n"


# --- penulisan ----------------------------------------------------------------


def sudah_ada(path: Path, h: str) -> bool:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            for blok in fh.read(65536).splitlines():
                if h in blok:
                    return True
    except FileNotFoundError:
        return False
    except OSError:
        return True  # tidak bisa dibaca -> jangan menulis, lebih aman
    return False


def simpan(tanya: str, jawab: str, platform: str = "", kini: datetime | None = None,
           vault: str | Path | None = None, profil_nama: str | None = None) -> dict:
    """Balikan {'aksi': 'tulis'|'lewat', 'alasan': ..., 'path': ...}."""
    if not layak(tanya, jawab):
        return {"aksi": "lewat", "alasan": "tidak layak (pendek atau cuma sapaan)"}
    vault = Path(vault or vault_path())
    folder = folder_agent(profil_nama or profil())
    path = berkas_kotak_masuk(vault, folder, kini)
    h = sidik(tanya, jawab)
    if sudah_ada(path, h):
        return {"aksi": "lewat", "alasan": "sudah ada", "path": str(path)}
    try:
        if path.exists() and path.stat().st_size > MAKS_BERKAS:
            return {"aksi": "lewat", "alasan": "berkas penuh", "path": str(path)}
        path.parent.mkdir(parents=True, exist_ok=True)
        baru = not path.exists()
        with open(path, "a", encoding="utf-8", newline="\n") as fh:
            if baru:
                fh.write(
                    f"# Otak - kotak masuk {kini or datetime.now():%Y-%m}\n\n"
                    "> Kotak masuk otomatis: pertanyaan dan pengetahuan baru dari chat, "
                    "disimpan mentah supaya bisa diserap jadi note nyata.\n\n"
                    "## Terkait\n\n- [[INDEX - Vault]]\n- [[MOC - Knowledge Base]]\n- [[Memory Kerja MINJU]]\n\n"
                    "---\n\n"
                )
            fh.write(entri(tanya, jawab, platform, kini))
    except OSError as e:
        return {"aksi": "lewat", "alasan": f"gagal tulis: {e}", "path": str(path)}
    return {"aksi": "tulis", "path": str(path), "folder": folder}
