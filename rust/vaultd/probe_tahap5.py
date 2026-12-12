#!/usr/bin/env python3
"""Uji tahap 5 di vault sementara: GUI "/", GET /api/panel (skor, bus, kepatuhan, utang, git).

Vault uji dibikin sendiri (3 note + 1 link mati + bus + skor + klaim), vault asli tidak disentuh.
Vault uji bukan repo git, jadi panel git diuji hanya sampai "tidak error" (head None, log kosong).

    python probe_tahap5.py          # keluar 1 kalau ada yang gagal
"""
import calendar
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

BIN = os.environ.get("VAULTD_BIN", "D:/tools/target/release/vaultd.exe")
PORT = int(os.environ.get("PORT", "8801"))


def get(path, timeout=20):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (PORT, path), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def get_teks(path, timeout=20):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (PORT, path), timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def cap_waktu(detik_lalu):
    t = time.localtime(time.time() - detik_lalu)
    return "%02d %s %02d:%02d" % (t.tm_mday, calendar.month_abbr[t.tm_mon], t.tm_hour, t.tm_min)


def entri(status, sesi, detik_lalu, isi):
    return "- %s · default (CeO | Syadd) · sesi %s · thread uji · status %s · %s" % (
        cap_waktu(detik_lalu), sesi, status, isi)


def siapkan_vault(akar):
    for nama, isi in {
        "Catatan A.md": "# A\n\n> ringkas\n\nlihat [[Catatan B]] dan [[Tidak Ada Ini]]\n\nTags: #uji\n",
        "Catatan B.md": "# B\n\n> ringkas\n\nlihat [[Catatan A]]\n\nTags: #uji\n",
        "Catatan C.md": "# C\n\n> ringkas\n\nsendiri\n\nTags: #uji\n",
    }.items():
        with open(os.path.join(akar, nama), "w", encoding="utf-8") as fh:
            fh.write(isi)

    sistem = os.path.join(akar, "04-Sistem")
    data = os.path.join(sistem, "data")
    os.makedirs(data, exist_ok=True)

    # Halaman depan bus: 1 sesi aktif, 2 entri terakhir, satu sesi tanpa penutup.
    bus = "\n".join([
        "# Bus Sesi Agent",
        "",
        "## Sesi aktif (buka, maks 6 jam terakhir)",
        "",
        entri("buka", "aaaaaaaa", 600, "uji probe"),
        "",
        "## Klaim note (sedang digarap sesi lain)",
        "",
        "- tidak ada",
        "",
        "## 8 entri terakhir",
        "",
        entri("buka", "bbbbbbbb", 1800, "mulai kerja"),
        entri("tutup", "bbbbbbbb", 1200, "skor 70% · beres"),
        "",
        "## Cara pakai",
        "",
        "- tidak ikut dihitung",
        "",
        "Tags: #sistem",
        "",
    ])
    with open(os.path.join(sistem, "Bus Sesi Agent.md"), "w", encoding="utf-8") as fh:
        fh.write(bus)

    with open(os.path.join(sistem, "bus_klaim.json"), "w", encoding="utf-8") as fh:
        json.dump({"Catatan A.md": {"profil": "jobs-hunter---agus", "sesi": "cccccccc",
                                    "ts": "2026-12-13 05:00:00"}}, fh)

    with open(os.path.join(sistem, "vault_impact_state.json"), "w", encoding="utf-8") as fh:
        json.dump({"ts": "2026-12-13T05:00:00", "skor": 70, "note": 3, "broken": 1, "orphan": 1,
                   "history": [{"ts": "2026-12-12T05:00:00", "skor": 50, "note": 3, "anjuran": 0,
                                "broken": 1, "wajib": 0, "junk": 0, "big": 0, "orphan": 1},
                               {"ts": "2026-12-13T05:00:00", "skor": 70, "note": 3, "anjuran": 0,
                                "broken": 1, "wajib": 0, "junk": 0, "big": 0, "orphan": 1}]}, fh)


def main():
    if not os.path.exists(BIN.replace("\\", "/")):
        print("tidak ada biner:", BIN)
        return 1
    akar = tempfile.mkdtemp(prefix="probe_tahap5_")
    gagal = []
    proc = None
    try:
        siapkan_vault(akar)
        env = dict(os.environ, VAULT_PATH=akar, VAULTD_PORT=str(PORT), VAULTD_RESCAN_S="0")
        proc = subprocess.Popen([BIN], env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        for _ in range(50):
            try:
                socket.create_connection(("127.0.0.1", PORT), timeout=1).close()
                break
            except OSError:
                time.sleep(0.2)
        else:
            print("layanan tidak naik; keluaran:", proc.stdout.read() if proc.stdout else "")
            return 1

        p = get("/api/panel")
        for k in ("health", "skor", "bus", "utang", "git"):
            if k not in p:
                gagal.append("panel tidak punya kunci %s" % k)
        s = p.get("skor", {})
        if s.get("skor") != 70:
            gagal.append("skor: %s (harus 70)" % s.get("skor"))
        if s.get("arah") != "naik":
            gagal.append("arah tren: %s (harus naik)" % s.get("arah"))
        if len(s.get("riwayat", [])) != 2:
            gagal.append("riwayat skor: %s baris (harus 2)" % len(s.get("riwayat", [])))
        b = p.get("bus", {})
        if len(b.get("aktif", [])) != 1:
            gagal.append("sesi aktif: %s (harus 1)" % b.get("aktif"))
        if len(b.get("entri", [])) != 2:
            gagal.append("entri bus: %s (harus 2)" % len(b.get("entri", [])))
        if len(b.get("klaim", [])) != 1 or b["klaim"][0]["path"] != "Catatan A.md":
            gagal.append("klaim: %s (harus Catatan A.md)" % b.get("klaim"))
        patuh = {x["profil"]: x for x in b.get("patuh", [])}
        d = patuh.get("default")
        if not d:
            gagal.append("kepatuhan tidak melaporkan profil default: %s" % b.get("patuh"))
        elif (d["buka"], d["tutup"], d["belum_lapor"]) != (2, 1, 1):
            gagal.append("kepatuhan default: buka %s tutup %s belum lapor %s (harus 2/1/1)"
                         % (d["buka"], d["tutup"], d["belum_lapor"]))
        u = p.get("utang", {})
        # Bus Sesi Agent.md ikut terhitung note (bukan link, tidak ada link masuk) -> 4 note, 2 nirlink.
        if (u.get("notes"), u.get("dead_targets"), u.get("orphans")) != (4, 1, 2):
            gagal.append("utang: notes %s link mati %s nirlink %s (harus 4/1/2)"
                         % (u.get("notes"), u.get("dead_targets"), u.get("orphans")))
        g = p.get("git", {})
        if set(g.keys()) != {"head", "log", "dirty"}:
            gagal.append("kunci git tidak sesuai: %s" % sorted(g.keys()))
        if g.get("head") is not None or g.get("log"):
            gagal.append("vault uji bukan repo git, seharusnya head None + log kosong: %s" % g)
        html = get_teks("/")
        if "api/panel" not in html or "Vault Monitor" not in html:
            gagal.append("halaman / bukan GUI yang diharapkan (%d byte)" % len(html))

        print("panel:", {k: type(p[k]).__name__ for k in p})
        print("skor:", s.get("skor"), s.get("arah"), "| bus aktif %d, entri %d, klaim %d | patuh %s"
              % (len(b.get("aktif", [])), len(b.get("entri", [])), len(b.get("klaim", [])), b.get("patuh")))
        print("utang:", {k: v for k, v in u.items() if k != "calon"}, "| git:", g, "| html %d byte" % len(html))
        if gagal:
            print("PROBE TAHAP 5: GAGAL")
            for x in gagal:
                print(" -", x)
            return 1
        print("PROBE TAHAP 5: LULUS (GUI /, /api/panel 5 panel)")
        return 0
    finally:
        if proc:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        shutil.rmtree(akar, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
