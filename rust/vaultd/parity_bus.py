#!/usr/bin/env python3
"""Uji paritas bus sesi: vaultctl (Rust) vs vault_bus.py (Python).

Keduanya menulis berkas yang sama di vault, jadi format baris, isi
`bus_klaim.json`, dan halaman depan `Bus Sesi Agent.md` wajib setara. Skrip ini
menjalankan urutan yang sama di dua vault sementara lalu membandingkan berkasnya
setelah cap waktu dinormalkan.

    python parity_bus.py            # keluar 1 kalau ada selisih
    VAULTCTL_BIN=... VAULT_BUS_PY=... python parity_bus.py
"""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

VAULTCTL = os.environ.get("VAULTCTL_BIN", "D:/tools/target/release/vaultctl.exe")
VAULT_BUS = os.environ.get("VAULT_BUS_PY", os.path.join(
    os.environ.get("HERMES_HOME", r"C:/Users/SMA N 4 Tegal/AppData/Local/hermes"),
    "skills", "note-taking", "vaultkeeper", "scripts", "vault_bus.py"))

ENV = {
    "HERMES_SESSION_PROFILE": "paritas",
    "HERMES_SESSION_ACTOR_NAME": "uji",
    "HERMES_SESSION_ID": "20261212_000000_deadbeef",
    "HERMES_SESSION_CHAT_NAME": "TamanBarmain Si Syadd / thread hashtag-paritas",
    "HERMES_SESSION_CHAT_TYPE": "thread",
}

BULAN = dt.datetime.now().strftime("%Y-%m")
STAMP = re.compile(r"- \d\d \w\w\w \d\d:\d\d")
TS = re.compile(r'"ts": "[^"]+"')


def jalan(cmd, vault, cwd=None):
    env = dict(os.environ, **ENV, OBSIDIAN_VAULT_PATH=vault)
    r = subprocess.run(cmd, env=env, cwd=cwd, capture_output=True, text=True, errors="replace")
    return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()


def jalur(vault):
    return {
        "arsip": os.path.join(vault, "04-Sistem", "data", f"bus-sesi-agent - {BULAN}.md"),
        "depan": os.path.join(vault, "04-Sistem", "Bus Sesi Agent.md"),
        "klaim": os.path.join(vault, "04-Sistem", "bus_klaim.json"),
    }


def baca(p):
    if not os.path.exists(p):
        return "<tidak ada>"
    with open(p, encoding="utf-8", errors="replace") as fh:
        return TS.sub('"ts": "TS"', STAMP.sub("- TS", fh.read()))


LANGKAH = [
    ("open", ["open", "--note", "sesi uji paritas"], ["--open", "--note", "sesi uji paritas"]),
    ("claim", ["claim", "03-Referensi/uji.md"], ["--claim", "03-Referensi/uji.md"]),
    ("claim_ulang", ["claim", "03-Referensi/uji.md"], ["--claim", "03-Referensi/uji.md"]),
    ("close", ["close", "--note", "selesai", "--skor", "55", "--notes", "2"],
     ["--close", "--note", "selesai", "--skor", "55", "--notes", "2"]),
    ("release", ["release", "03-Referensi/uji.md"], ["--release", "03-Referensi/uji.md"]),
]


def urutkan(vault, impl):
    """Urutan perintah yang sama untuk kedua implementasi."""
    py = impl == "python"
    vctl = [VAULTCTL, "--vault", vault]
    vbus = [sys.executable, VAULT_BUS]

    def run(rs_args, py_args):
        cmd = (vbus + py_args) if py else (vctl + rs_args)
        return jalan(cmd, vault)

    hasil = {}
    for nama, rs_args, py_args in LANGKAH:
        hasil[nama] = run(rs_args, py_args)[0]
        if nama == "claim":
            hasil["klaim_isi"] = baca(jalur(vault)["klaim"])
    return hasil


def main():
    for biner in (VAULTCTL, VAULT_BUS):
        if not os.path.exists(biner.replace("\\", "/")):
            print("tidak ada:", biner)
            return 1
    akar = tempfile.mkdtemp(prefix="parity_bus_")
    try:
        vaults = {impl: os.path.join(akar, impl) for impl in ("python", "rust")}
        for v in vaults.values():
            os.makedirs(os.path.join(v, "04-Sistem", "data"), exist_ok=True)
        hasil = {impl: urutkan(v, impl) for impl, v in vaults.items()}

        beda = []
        for langkah in ("open", "claim", "claim_ulang", "close", "release"):
            if hasil["python"][langkah] != hasil["rust"][langkah]:
                beda.append(f"kode keluar {langkah}: python={hasil['python'][langkah]} "
                            f"rust={hasil['rust'][langkah]}")
        if hasil["python"]["klaim_isi"] != hasil["rust"]["klaim_isi"]:
            beda.append("bus_klaim.json beda:\n  python: %s\n  rust  : %s"
                        % (hasil["python"]["klaim_isi"], hasil["rust"]["klaim_isi"]))
        for nama in ("arsip", "depan"):
            a = baca(jalur(vaults["python"])[nama])
            b = baca(jalur(vaults["rust"])[nama])
            if a != b:
                beda.append(f"{nama} beda")
                for i, (x, y) in enumerate(zip(a.splitlines(), b.splitlines())):
                    if x != y:
                        beda.append(f"  baris {i + 1}:\n    python: {x}\n    rust  : {y}")
                        break
                if len(a.splitlines()) != len(b.splitlines()):
                    beda.append(f"  jumlah baris: python {len(a.splitlines())} "
                                f"vs rust {len(b.splitlines())}")
        baris_arsip = len(baca(jalur(vaults["python"])["arsip"]).splitlines())
        if beda:
            print("PARITAS BUS: BEDA")
            for b in beda:
                print(" -", b)
            return 1
        print(f"PARITAS BUS: LULUS (arsip {baris_arsip} baris, klaim & halaman depan sama)")
        return 0
    finally:
        shutil.rmtree(akar, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
