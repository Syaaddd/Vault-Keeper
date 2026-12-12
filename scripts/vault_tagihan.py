#!/usr/bin/env python3
"""Tagihan kepatuhan vault harian: satu pesan siap kirim, dipakai cron `no_agent`.

Sumber utama: layanan lokal vaultd (GET /api/panel). Kalau layanan mati, angka dasar
diambil dari vault_lint.py supaya laporan tetap terkirim bersama peringatan.

    python vault_tagihan.py            # cetak pesan
    python vault_tagihan.py --json     # data ringkas sebagai JSON
    python vault_tagihan.py --selftest

Pesan ini TIDAK mengirim sendiri: cron dengan no_agent=true yang mengantarkannya.
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import urllib.request

VAULT = os.environ.get("OBSIDIAN_VAULT_PATH", "D:/obsidian/AsistenObsidian")
PORT = os.environ.get("VAULTD_PORT", "8787")
BUS = os.path.join(VAULT, "04-Sistem", "Bus Sesi Agent.md")
DATA = os.path.join(VAULT, "04-Sistem", "data")
LINT = os.path.join(VAULT, "04-Sistem", "scripts", "vault_lint.py")
LIMIT = 1900  # pagu karakter pesan Discord
BULAN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def ambil_panel():
    try:
        with urllib.request.urlopen("http://127.0.0.1:%s/api/panel" % PORT, timeout=6) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def lint_ringkas():
    """Cadangan saat vaultd mati: baca baris ringkas vault_lint.py tanpa regex."""
    r = subprocess.run([sys.executable, LINT, "--vault", VAULT],
                       capture_output=True, text=True, errors="replace")
    for baris in (r.stdout or "").splitlines():
        if not baris.startswith("note:"):
            continue
        out = {}
        for bagian in baris.split("|"):
            kunci, _, nilai = bagian.partition(":")
            angka = nilai.strip().split()[0] if nilai.strip() else ""
            if kunci.strip() and angka.isdigit():
                out[kunci.strip()] = int(angka)
        return out
    return {}


def berkas_bus():
    hasil = [BUS]
    if os.path.isdir(DATA):
        for f in sorted(os.listdir(DATA)):
            if f.lower().startswith("bus-sesi-agent") and f.lower().endswith(".md"):
                hasil.append(os.path.join(DATA, f))
    return hasil


def entri_bus():
    """(profil, sesi, status, waktu) dari halaman depan + arsip bulanan bus."""
    baris = []
    for p in berkas_bus():
        if os.path.exists(p):
            baris += open(p, encoding="utf-8", errors="replace").read().splitlines()
    hasil = []
    for ln in baris:
        t = ln.strip()
        if not t.startswith("- "):
            continue
        bagi = [x.strip() for x in t[2:].split("·")]
        if len(bagi) < 4:
            continue
        status = [x[7:].strip() for x in bagi if x.startswith("status ")]
        if not status:
            continue
        hasil.append((bagi[1].split("(")[0].strip(), bagi[2].replace("sesi", "").strip(),
                      status[0], bagi[0]))
    return hasil


def waktu(teks, tahun):
    p = teks.split()
    if len(p) != 3:
        return None
    try:
        jam, menit = [int(x) for x in p[2].split(":")]
        return dt.datetime(tahun, BULAN.index(p[1]) + 1, int(p[0]), jam, menit)
    except (ValueError, IndexError):
        return None


def roster(ent, hari):
    """Profil yang muncul di bus dalam N hari terakhir, plus waktu terakhir per profil."""
    tahun = dt.datetime.now().year
    batas = dt.datetime.now() - dt.timedelta(days=hari)
    terakhir = {}
    for profil, _sesi, _status, w in ent:
        t = waktu(w, tahun)
        if t and (profil not in terakhir or t > terakhir[profil]):
            terakhir[profil] = t
    return {p: t for p, t in terakhir.items() if t >= batas}, terakhir


def render(pan, lint, ent, sekarang=None):
    sekarang = sekarang or dt.datetime.now()
    L = ["**Tagihan kepatuhan vault · %s**" % sekarang.strftime("%d %b %Y %H:%M")]
    aktif24 = set()

    if pan:
        h = pan["health"]
        L.append("Layanan vaultd: hidup · %d note · pindai %s ms · klien WS %s · uptime %d m"
                 % (pan["utang"]["notes"], h["scan_ms"], h["clients_ws"], h["uptime_s"] // 60))
        patuh = pan["bus"]["patuh"]
        aktif24 = {p["profil"] for p in patuh}
        L.append("")
        L.append("**Bus 24 jam terakhir**")
        if patuh:
            for p in patuh:
                L.append("• %s · buka %d, tutup %d" % (p["profil"], p["buka"], p["tutup"]))
        else:
            L.append("• tidak ada entri bus 24 jam terakhir")
        belum = [p for p in patuh if p["belum_lapor"]]
        if belum:
            L.append("• belum lapor: " + ", ".join("%s (%d sesi)" % (p["profil"], p["belum_lapor"]) for p in belum))
        else:
            L.append("• belum lapor: tidak ada")
        u = pan["utang"]
        L.append("")
        L.append("**Utang vault** · link mati %d (%d rujukan) · nirlink %d · note %d · %.1f MB"
                 % (u["dead_targets"], u["dead_refs"], u["orphans"], u["notes"], u["bytes"] / 1048576))
        s = pan["skor"]
        if s["skor"] is not None:
            L.append("**Skor pengaruh terakhir** · %d%% (%s %d%% ke %d%%, %d laporan)"
                     % (s["skor"], s["arah"], s["pertama"], s["skor"], s["jumlah"]))
        g = pan["git"]
        L.append("**HEAD** · %s · berkas berubah %s" % (g["head"] or "-", g["dirty"]))
    else:
        L.append("**Layanan vaultd MATI** · angka di bawah dari vault_lint.py langsung; "
                 "jalankan `start-vaultd.cmd` (log: %%LOCALAPPDATA%%/vaultd/vaultd.log).")
        if lint:
            L.append("")
            L.append("**Utang vault** · link mati %s · nirlink %s · note %s · sampah %s"
                     % (lint.get("link mati", "?"), lint.get("nirlink", "?"),
                        lint.get("note", "?"), lint.get("sampah", "?")))

    L.append("")
    L.append("**Profil belum menyapa bus 24 jam** (aktif 7 hari terakhir)")
    tujuh, _ = roster(ent, 7)
    bolos = {p: t for p, t in tujuh.items() if p not in aktif24}
    if bolos:
        for p, t in sorted(bolos.items(), key=lambda x: x[1]):
            L.append("• %s · terakhir %s" % (p, t.strftime("%d %b %H:%M")))
    else:
        L.append("• tidak ada")

    L.append("")
    L.append("Catatan: kepatuhan di sini proksi dari entri bus (siapa membuka/menutup sesi), "
             "bukan penilaian kualitas kerja. Sumber: `/api/panel` vaultd"
             + ("" if pan else " + `vault_lint.py`") + ".")
    teks = "\n".join(L)
    return teks if len(teks) <= LIMIT else teks[:LIMIT - 40] + "\n… (dipotong pada batas pesan)"


def selftest():
    pan = {
        "health": {"notes": 693, "scan_ms": 271, "clients_ws": 1, "uptime_s": 3600},
        "skor": {"skor": 80, "arah": "naik", "pertama": 50, "jumlah": 10},
        "bus": {"patuh": [{"profil": "default", "buka": 2, "tutup": 4, "belum_lapor": 1},
                          {"profil": "jobs-hunter---agus", "buka": 1, "tutup": 1, "belum_lapor": 0}]},
        "utang": {"notes": 693, "bytes": 13931665, "dead_targets": 80, "dead_refs": 80, "orphans": 20},
        "git": {"head": "abc1234", "dirty": 3, "log": []},
    }
    hari = dt.datetime.now()
    ent = [("default", "abc", "buka", hari.strftime("%d %b %H:%M")),
           ("default", "abc", "tutup", hari.strftime("%d %b %H:%M")),
           ("minecraft-developer", "def", "tutup", (hari - dt.timedelta(days=2)).strftime("%d %b %H:%M"))]
    t = render(pan, {}, ent, sekarang=hari)
    assert "Tagihan kepatuhan vault" in t and "belum lapor: default (1 sesi)" in t, t
    assert "minecraft-developer" in t and "Skor pengaruh terakhir** · 80%" in t, t
    assert len(t) <= LIMIT, len(t)
    t2 = render(None, {"note": 693, "link mati": 80, "nirlink": 20, "sampah": 0}, ent, sekarang=hari)
    assert "vaultd MATI" in t2 and "nirlink 20" in t2, t2
    print("selftest lulus")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    pan = ambil_panel()
    lint = {} if pan else lint_ringkas()
    ent = entri_bus()
    teks = render(pan, lint, ent)
    if a.json:
        tujuh, terakhir = roster(ent, 7)
        print(json.dumps({"vaultd": bool(pan), "bus_entri": len(ent),
                          "profil_7_hari": {p: t.isoformat() for p, t in tujuh.items()},
                          "pesan_panjang": len(teks)}, ensure_ascii=False))
    else:
        print(teks)
    return 0


if __name__ == "__main__":
    sys.exit(main())
