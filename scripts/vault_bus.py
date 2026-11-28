#!/usr/bin/env python3
"""Bus sesi lintas agent dan lintas chat.

Satu bot sering punya banyak chat/sesi jalan bersamaan, dan mereka tidak saling
melihat riwayat. Penyambungnya file ini: tiap sesi menulis baris status "buka"
saat mulai, membacanya sesi lain yang sedang jalan, mengunci note yang digarap,
lalu menutup dengan hasil + skor.

    python vault_bus.py --open --note "tujuan sesi"      # awal sesi
    python vault_bus.py --read                           # sesi aktif + klaim + 8 entri terakhir
    python vault_bus.py --read --untuk <profil>          # + entri serah-terima
    python vault_bus.py --claim "03-Referensi/x.md"      # kunci note (kode keluar 2 kalau bentrok)
    python vault_bus.py --release "03-Referensi/x.md"
    python vault_bus.py --close --note "hasil" --skor 80 # akhir sesi (juga otomatis dari vault_impact.py)
    python vault_bus.py --selftest

Entri bulanan diarsipkan ke `04-Sistem/data/bus-sesi-agent - YYYY-MM.md`; note
depan hanya memuat sesi aktif, klaim, dan ekor terakhir.
"""
import argparse
import datetime as dt
import glob
import json
import os
import sys

VAULT = os.environ.get("OBSIDIAN_VAULT_PATH", r"D:/obsidian/AsistenObsidian")
BUS = os.path.join(VAULT, "04-Sistem", "Bus Sesi Agent.md")
DATA = os.path.join(VAULT, "04-Sistem", "data")
KLAIM = os.path.join(VAULT, "04-Sistem", "bus_klaim.json")
TAIL = 8          # entri terakhir yang ditampilkan di note depan
AKTIF_JAM = 6     # sesi "buka" lebih tua dari ini dianggap sudah mati
TTL_KLAIM_JAM = 6

TEMPLATE = """# Bus Sesi Agent

> Log lintas agent dan lintas chat: tiap sesi menulis satu baris (status buka saat mulai, tutup berisi hasil saat selesai), sesi atau bot lain membacanya supaya kerja nyambung. Satu bot dengan banyak chat jalan bersamaan tetap saling lihat lewat file ini. Arsip bulanan: `04-Sistem/data/bus-sesi-agent - YYYY-MM.md`.

## Sesi aktif (buka, maks {aktif_jam} jam terakhir)

{aktif}

## Klaim note (sedang digarap sesi lain)

{klaim}

## {jumlah} entri terakhir

{isi}

## Cara pakai

- Awal sesi: `--open --note "<tujuan>"`, lalu baca blok di atas (fase ORIENT skill `vaultkeeper`).
- Sebelum menyunting note: `--claim "<path note>"`. Kode keluar 2 = sesi lain sedang pegang note itu; jangan lanjut tanpa sepakat.
- Akhir sesi: `--close` (otomatis oleh `scripts/vault_impact.py` di fase LAPOR, sekaligus melepas klaim sesi ini).
- Serah-terima ke bot lain: `--close --note "<kelanjutannya>" --untuk <profil>`.
- Arsip bulanan jangan diedit tangan; semua entri lewat skrip.

## Terkait

- [[Peta Vault dan Konvensi Penulisan]] - konvensi folder, nama file, dan cara nulis
- [[INDEX - Vault]] - orientasi satu layar
- [[Keputusan - Bus Sesi Lintas Agent]] - alasan dan opsi di balik bus ini
- [[vaultkeeper]] - skill yang memakai bus ini

Tags: #sistem #bus #agent
"""


def now():
    return dt.datetime.now()


def bulan(when=None):
    when = when or now()
    return os.path.join(DATA, f"bus-sesi-agent - {when:%Y-%m}.md")


def lingkungan():
    """Identitas sesi ini dari env Hermes (kosong kalau skrip dijalankan manual)."""
    profil = (os.environ.get("HERMES_SESSION_PROFILE") or os.environ.get("HERMES_PROFILE")
              or "default")
    aktor = (os.environ.get("HERMES_SESSION_ACTOR_NAME") or os.environ.get("HERMES_SESSION_USER_NAME")
             or "")
    sid = os.environ.get("HERMES_SESSION_ID") or ""
    chat = os.environ.get("HERMES_SESSION_CHAT_NAME") or ""
    ctipe = os.environ.get("HERMES_SESSION_CHAT_TYPE") or ""
    label = chat.split("/")[-1].strip() if chat else ""
    if ctipe and label:
        label = f"{ctipe} {label}"
    return {"profil": profil, "aktor": aktor, "sesi": sid[-8:] if sid else "", "chat": label[:34]}


def baris(note, untuk="", skor=None, notes=0, status="", profil=None, aktor=None, sesi=None,
          chat=None, when=None):
    when = when or now()
    ik = lingkungan()
    profil = ik["profil"] if profil is None else profil
    aktor = ik["aktor"] if aktor is None else aktor
    sesi = ik["sesi"] if sesi is None else sesi
    chat = ik["chat"] if chat is None else chat
    s = f"- {when:%d %b %H:%M} · {profil}" + (f" ({aktor})" if aktor else "")
    if sesi:
        s += f" · sesi {sesi}"
    if chat:
        s += f" · {chat}"
    if status:
        s += f" · status {status}"
    if skor is not None:
        s += f" · skor {skor}%"
    if notes:
        s += f" · {notes} note"
    return s + f" · {note}" + (f" · untuk: {untuk}" if untuk else "")


def entri(bulan_terpilih=None):
    pola = os.path.join(DATA, f"bus-sesi-agent - {bulan_terpilih}.md") if bulan_terpilih \
        else os.path.join(DATA, "bus-sesi-agent - *.md")
    hasil = []
    for f in sorted(glob.glob(pola)):
        with open(f, encoding="utf-8", errors="replace") as fh:
            hasil += [l.rstrip("\n") for l in fh if l.startswith("- ")]
    return hasil


def _kapan(line):
    try:
        return dt.datetime.strptime(line.split("·")[0].replace("-", "").strip() + f" {now().year}",
                                     "%d %b %H:%M %Y")
    except Exception:
        return None


def sesi_aktif():
    """Sesi yang baris terakhirnya masih status buka dan belum basi."""
    akhir = {}
    for l in entri():
        if "sesi " not in l:
            continue
        akhir[l.split("sesi ")[1][:8]] = l
    batas = now() - dt.timedelta(hours=AKTIF_JAM)
    return sorted(l for l in akhir.values()
                  if "status buka" in l and (_kapan(l) is None or _kapan(l) >= batas))


def baca_klaim():
    if not os.path.exists(KLAIM):
        return {}
    try:
        with open(KLAIM, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def simpan_klaim(d):
    with open(KLAIM, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=1)


def klaim_aktif():
    batas = now() - dt.timedelta(hours=TTL_KLAIM_JAM)
    hidup = {}
    for p, v in baca_klaim().items():
        try:
            if dt.datetime.fromisoformat(v["ts"]) >= batas:
                hidup[p] = v
        except Exception:
            hidup[p] = v
    return hidup


def _daftar_klaim():
    kl = klaim_aktif()
    return "\n".join(f"- {v.get('profil', '?')} / sesi {v.get('sesi', '?')} · {p}"
                     for p, v in sorted(kl.items())) if kl else "- tidak ada"


def segarkan_depan():
    aktif = sesi_aktif()
    isi = entri()[-TAIL:]
    os.makedirs(os.path.dirname(BUS), exist_ok=True)
    with open(BUS, "w", encoding="utf-8") as fh:
        fh.write(TEMPLATE.format(
            aktif_jam=AKTIF_JAM,
            aktif="\n".join(aktif) if aktif else "- tidak ada sesi lain berjalan",
            klaim=_daftar_klaim(),
            jumlah=len(isi),
            isi="\n".join(isi) if isi else "- belum ada sesi tercatat"))


def tulis(note, untuk="", skor=None, notes=0, status="tutup", profil=None, aku=None):
    aku = aku or lingkungan()
    os.makedirs(DATA, exist_ok=True)
    f = bulan()
    if not os.path.exists(f):
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(f"# Bus Sesi Agent - {now():%Y-%m}\n\n"
                     "> Arsip entri bus sesi lintas agent dan lintas chat bulan ini. Ditulis otomatis "
                     "oleh `scripts/vault_bus.py` dan `scripts/vault_impact.py`.\n\n")
    line = baris(note, untuk, skor, notes, status, profil or aku["profil"], aku["aktor"],
                 aku["sesi"], aku["chat"])
    with open(f, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    if status == "tutup" and aku["sesi"]:  # sesi selesai: lepas klaimnya sendiri
        lama = baca_klaim()
        sisa = {p: v for p, v in lama.items() if v.get("sesi") != aku["sesi"]}
        if len(sisa) != len(lama):
            simpan_klaim(sisa)
    segarkan_depan()
    return line


def klaim(path, aku=None):
    aku = aku or lingkungan()
    k = klaim_aktif()
    punya = k.get(path)
    if punya and punya.get("sesi") != aku["sesi"]:
        print("KLAIM BENTROK:", path)
        print(f"  dipegang {punya.get('profil')} sesi {punya.get('sesi')} sejak {punya.get('ts')}")
        print("  jangan sunting note itu; pilih note lain atau sepakati dulu lewat bus.")
        return 2
    k[path] = {"profil": aku["profil"], "sesi": aku["sesi"], "ts": now().isoformat(timespec="seconds")}
    simpan_klaim(k)
    segarkan_depan()
    print("klaim:", path, "oleh", aku["profil"], "sesi", aku["sesi"] or "-")
    return 0


def lepas(path, aku=None, paksa=False):
    aku = aku or lingkungan()
    k = baca_klaim()
    punya = k.get(path)
    if punya and not paksa and punya.get("sesi") != aku["sesi"]:
        print("klaim itu milik", punya.get("profil"), "sesi", punya.get("sesi"),
              "- pakai --paksa kalau memang sudah selesai")
        return 2
    k.pop(path, None)
    simpan_klaim(k)
    segarkan_depan()
    print("lepas:", path)
    return 0


def baca(n=TAIL, untuk=None, json_out=False):
    items = entri()
    aktif = sesi_aktif()
    ekor = items[-n:]
    khusus = [l for l in items if f"untuk: {untuk}".lower() in l.lower()] if untuk else []
    if json_out:
        print(json.dumps({"aktif": aktif, "klaim": klaim_aktif(), "ekor": ekor, "untuk": khusus},
                         ensure_ascii=False, indent=1))
        return ekor
    print(f"# Bus sesi ({len(items)} entri total)")
    print(f"\n## Sesi aktif ({len(aktif)})")
    print("\n".join(aktif) if aktif else "- tidak ada sesi lain berjalan")
    print("\n## Klaim note")
    print(_daftar_klaim())
    print(f"\n## {len(ekor)} entri terakhir")
    print("\n".join(ekor) if ekor else "- belum ada sesi tercatat")
    if untuk:
        print(f"\n## Untuk {untuk} ({len(khusus)})")
        print("\n".join(khusus) if khusus else "- tidak ada")
    return ekor


def selftest():
    w = dt.datetime(2026, 11, 28, 10, 0)
    assert baris("uji", untuk="eko", skor=42, notes=3, status="tutup", profil="tester", aktor="unit",
                 sesi="5b0638b0", chat="thread #minju-chat", when=w) == (
        "- 28 Nov 10:00 · tester (unit) · sesi 5b0638b0 · thread #minju-chat · status tutup"
        " · skor 42% · 3 note · uji · untuk: eko")
    assert baris("x", profil="p", aktor="", sesi="", chat="", when=w) == "- 28 Nov 10:00 · p · x"
    assert _kapan("- 28 Nov 10:00 · p · x").month == 11
    assert lingkungan()["profil"]
    print("selftest lulus")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--read", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--open", action="store_true", help="entri status buka (awal sesi)")
    ap.add_argument("--close", action="store_true", help="entri status tutup (akhir sesi)")
    ap.add_argument("--claim", metavar="PATH")
    ap.add_argument("--release", metavar="PATH")
    ap.add_argument("--paksa", action="store_true")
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
    if a.claim:
        return klaim(a.claim)
    if a.release:
        return lepas(a.release, paksa=a.paksa)
    if a.open or a.close:
        print("bus:", tulis(a.note or ("sesi dibuka" if a.open else "sesi ditutup"), a.untuk, a.skor,
                            a.notes, "buka" if a.open else "tutup", a.profil or None))
        return 0
    if a.write:
        print("bus:", tulis(a.note or "sesi tanpa catatan", a.untuk, a.skor, a.notes,
                            "tutup" if a.skor is not None else "", a.profil or None))
        return 0
    baca(a.n, a.untuk or None, a.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
