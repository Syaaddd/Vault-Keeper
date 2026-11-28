#!/usr/bin/env python3
"""Bus sesi lintas agent.

Tiap sesi bot menulis satu baris ke bus ini dan bot lain membacanya di awal
sesi, jadi kerja antar bot nyambung tanpa harus saling kirim chat.

    python vault_bus.py --read                    # 8 entri terakhir
    python vault_bus.py --read --untuk bagas      # + entri yang menyebut profil ini
    python vault_bus.py --write --note "..."      # tulis entri (skrip impact sudah otomatis menulis)
    python vault_bus.py --write --note "..." --untuk developer-wahyu --skor 90
    python vault_bus.py --selftest

Entri bulanan diarsipkan ke `04-Sistem/data/bus-sesi-agent - YYYY-MM.md`; note
depan cuma menampilkan ekor terakhir supaya sekali baca sudah kelihatan.
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys

VAULT = os.environ.get("OBSIDIAN_VAULT_PATH", r"D:/obsidian/AsistenObsidian")
BUS = os.path.join(VAULT, "04-Sistem", "Bus Sesi Agent.md")
DATA = os.path.join(VAULT, "04-Sistem", "data")
TAIL = 8  # entri yang ditampilkan di note depan

TEMPLATE = """# Bus Sesi Agent

> Log lintas agent: tiap sesi bot menulis satu baris di sini, dan bot lain membacanya di awal sesi supaya kerja nyambung antar bot. Arsip bulanan: `04-Sistem/data/bus-sesi-agent - YYYY-MM.md`.

## {jumlah} sesi terakhir lintas agent

{isi}

## Cara pakai

- Awal sesi: baca blok di atas (fase ORIENT skill `vaultkeeper`). Jangan buka arsip bulanan kecuali butuh riwayat lama.
- Akhir sesi: `scripts/vault_impact.py` menulis satu baris ke sini otomatis; tidak perlu tulis tangan.
- Serah-terima kerja: `python scripts/vault_bus.py --write --note "<apa yang perlu dilanjutkan>" --untuk <profil>`. Entri itu ikut muncul di `--read --untuk <profil>` milik bot tujuan.
- Arsip bulanan jangan diedit tangan; entri baru selalu lewat skrip.

## Terkait

- [[Peta Vault dan Konvensi Penulisan]] - konvensi folder, nama file, dan cara nulis
- [[INDEX - Vault]] - orientasi satu layar
- [[vaultkeeper]] - skill yang memakai bus ini

Tags: #sistem #bus #agent
"""


def now():
    return dt.datetime.now()


def bulan(when=None):
    when = when or now()
    return os.path.join(DATA, f"bus-sesi-agent - {when:%Y-%m}.md")


def lingkungan():
    profil = (os.environ.get("HERMES_SESSION_PROFILE") or os.environ.get("HERMES_PROFILE")
              or os.environ.get("HERMES_PROFILE_NAME") or "default")
    aktor = os.environ.get("HERMES_SESSION_ACTOR_NAME") or os.environ.get("HERMES_SESSION_USER_NAME") or "-"
    return profil, aktor


def baris(note, untuk="", skor=None, notes=0, profil=None, aktor=None, when=None):
    when = when or now()
    profil = profil or lingkungan()[0]
    aktor = aktor or lingkungan()[1]
    who = f" ({aktor})" if aktor and aktor != "-" else ""
    s = f"- {when:%d %b %H:%M} · {profil}{who}"
    if skor is not None:
        s += f" · skor {skor}%"
    if notes:
        s += f" · {notes} note"
    s += f" · {note}"
    if untuk:
        s += f" · untuk: {untuk}"
    return s


def entri(bulan_terpilih=None):
    pola = os.path.join(DATA, f"bus-sesi-agent - {bulan_terpilih}.md") if bulan_terpilih \
        else os.path.join(DATA, "bus-sesi-agent - *.md")
    hasil = []
    for f in sorted(glob.glob(pola)):
        with open(f, encoding="utf-8", errors="replace") as fh:
            hasil += [l.rstrip("\n") for l in fh if l.startswith("- ")]
    return hasil


def segarkan_depan():
    items = entri()[-TAIL:]
    isi = "\n".join(items) if items else "- belum ada sesi tercatat"
    os.makedirs(os.path.dirname(BUS), exist_ok=True)
    with open(BUS, "w", encoding="utf-8") as fh:
        fh.write(TEMPLATE.format(jumlah=len(items), isi=isi))


def tulis(note, untuk="", skor=None, notes=0, profil=None, aktor=None):
    os.makedirs(DATA, exist_ok=True)
    f = bulan()
    if not os.path.exists(f):
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(f"# Bus Sesi Agent - {now():%Y-%m}\n\n"
                     "> Arsip entri bus sesi lintas agent bulan ini. Ditulis otomatis oleh "
                     "`scripts/vault_bus.py` dan `scripts/vault_impact.py`.\n\n")
    line = baris(note, untuk, skor, notes, profil, aktor)
    with open(f, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    segarkan_depan()
    return line


def baca(n=TAIL, untuk=None, json_out=False):
    items = entri()
    ekor = items[-n:]
    khusus = []
    if untuk:
        khusus = [l for l in items if f"untuk: {untuk}" in l.lower()]
    if json_out:
        print(json.dumps({"ekor": ekor, "untuk": khusus}, ensure_ascii=False, indent=1))
        return ekor, khusus
    print(f"# Bus sesi ({len(items)} entri total)")
    print(f"\n## {len(ekor)} entri terakhir")
    print("\n".join(ekor) if ekor else "- belum ada sesi tercatat")
    if untuk:
        print(f"\n## Untuk {untuk} ({len(khusus)})")
        print("\n".join(khusus) if khusus else "- tidak ada")
    return ekor, khusus


def selftest():
    m = {"note": "uji", "broken": 1}
    line = baris("uji tulis", untuk="eko", skor=42, notes=3, profil="tester", aktor="unit",
                 when=dt.datetime(2026, 11, 26, 10, 0))
    assert line.startswith("- 26 Nov 10:00 · tester (unit) · skor 42% · 3 note · uji tulis · untuk: eko"), line
    assert baris("x", profil="p", aktor="a", when=dt.datetime(2026, 11, 26, 10, 0)).count("·") == 2
    print("selftest lulus")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--read", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--note", default="")
    ap.add_argument("--untuk", default="")
    ap.add_argument("--skor", type=int)
    ap.add_argument("--notes", type=int, default=0)
    ap.add_argument("-n", type=int, default=TAIL)
    ap.add_argument("--profil", default="")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.write:
        line = tulis(a.note or "sesi tanpa catatan", a.untuk, a.skor, a.notes, a.profil or None)
        print("bus:", line)
        return 0
    baca(a.n, a.untuk or None, a.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
