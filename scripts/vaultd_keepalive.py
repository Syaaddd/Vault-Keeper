#!/usr/bin/env python3
"""Jaga vaultd tetap hidup: kalau /api/health tak menjawab, jalankan start-vaultd.cmd.

Dipakai cron `no_agent` tiap 30 menit: stdout kosong saat sehat = tidak ada kiriman
(pola watchdog). Kiriman hanya muncul kalau layanan dihidupkan atau tetap mati.
Keluar 1 kalau layanan tetap mati.

    python vaultd_keepalive.py            # cek, hidupkan kalau perlu (diam kalau sehat)
    python vaultd_keepalive.py --verbose  # paksa cetak status
    python vaultd_keepalive.py --selftest
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

PORT = os.environ.get("VAULTD_PORT", "8787")
START = os.environ.get("VAULTD_START", r"D:\tools\work\Vault-Keeper\rust\vaultd\start-vaultd.cmd")
LOG = os.path.join(os.environ.get("LOCALAPPDATA", ""), "vaultd", "vaultd.log")


def health(timeout=4):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%s/api/health" % PORT, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return None


def hidupkan():
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Start-Process -FilePath '%s' -WindowStyle Minimized" % START.replace("/", "\\")],
                   capture_output=True, text=True, errors="replace")


def ekor_log(n=6):
    try:
        return "".join(open(LOG, encoding="utf-8", errors="replace").read().splitlines(True)[-n:])
    except OSError:
        return "(log belum ada)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--verbose", action="store_true",
                    help="cetak juga saat layanan sehat (default: diam = tak ada kiriman cron)")
    a = ap.parse_args()
    if a.selftest:
        assert callable(health) and callable(hidupkan)
        print("selftest lulus")
        return 0
    h = health()
    if h:
        # diam saat sehat: cron no_agent tidak mengirim apa pun kalau stdout kosong
        if a.verbose:
            print("vaultd hidup · %s note · pindai %s ms" % (h["notes"], h["scan_ms"]))
        return 0
    print("vaultd tidak menjawab di %s · menghidupkan…" % PORT)
    hidupkan()
    for _ in range(20):
        time.sleep(1)
        h = health()
        if h:
            print("vaultd hidup lagi · %s note · uptime %s s" % (h["notes"], h["uptime_s"]))
            return 0
    print("vaultd masih mati sesudah 20 s. Ekor log:")
    print(ekor_log())
    return 1


if __name__ == "__main__":
    sys.exit(main())
