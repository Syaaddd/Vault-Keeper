#!/usr/bin/env python3
"""Uji tahap 4 di vault sementara: riwayat JSONL, pindai berkala, WebSocket.

Vault uji dibikin sendiri (3 note + 1 link mati), jadi vault asli tidak disentuh.
Urutan: start vaultd -> /api/health -> WS dapat snapshot awal -> tambah note ->
tunggu pindai berkala -> WS dapat dorongan baru + /api/history nambah satu baris.

    python probe_tahap4.py          # keluar 1 kalau ada yang gagal
"""
import base64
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
PORT = int(os.environ.get("PORT", "8799"))


def ws_connect(host, port, path="/ws", timeout=10):
    s = socket.create_connection((host, port), timeout=timeout)
    key = base64.b64encode(os.urandom(16)).decode()
    s.sendall(("GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\n"
               "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
               "Sec-WebSocket-Version: 13\r\n\r\n" % (path, host, port, key)).encode())
    buf = b""
    while b"\r\n\r\n" not in buf:
        buf += s.recv(4096)
    head, rest = buf.split(b"\r\n\r\n", 1)
    assert b"101" in head.split(b"\r\n")[0], head[:120]
    return s, rest


def ws_read(s, rest=b"", timeout=20):
    """Baca satu frame teks dari server (frame server tidak di-mask)."""
    s.settimeout(timeout)
    buf = rest

    def butuh(n):
        nonlocal buf
        while len(buf) < n:
            potong = s.recv(65536)
            if not potong:
                raise EOFError("koneksi ditutup server")
            buf += potong

    butuh(2)
    ln = buf[1] & 0x7F
    buf = buf[2:]
    if ln == 126:
        butuh(2)
        ln, buf = int.from_bytes(buf[:2], "big"), buf[2:]
    elif ln == 127:
        butuh(8)
        ln, buf = int.from_bytes(buf[:8], "big"), buf[8:]
    butuh(ln)
    payload, buf = buf[:ln], buf[ln:]
    return payload.decode("utf-8", "replace"), buf


def get(path, timeout=10):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (PORT, path), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def siapkan_vault(akar):
    for nama, isi in {
        "Catatan A.md": "# A\n\n> ringkas\n\nlihat [[Catatan B]] dan [[Tidak Ada Ini]]\n\nTags: #uji\n",
        "Catatan B.md": "# B\n\n> ringkas\n\nlihat [[Catatan A]]\n\nTags: #uji\n",
        "Catatan C.md": "# C\n\n> ringkas\n\nsendiri\n\nTags: #uji\n",
    }.items():
        with open(os.path.join(akar, nama), "w", encoding="utf-8") as fh:
            fh.write(isi)
    os.makedirs(os.path.join(akar, "04-Sistem", "data"), exist_ok=True)


def main():
    if not os.path.exists(BIN.replace("\\", "/")):
        print("tidak ada biner:", BIN)
        return 1
    akar = tempfile.mkdtemp(prefix="probe_tahap4_")
    gagal = []
    proc = None
    try:
        siapkan_vault(akar)
        env = dict(os.environ, VAULT_PATH=akar, VAULTD_PORT=str(PORT), VAULTD_RESCAN_S="2")
        proc = subprocess.Popen([BIN], env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        # tunggu port terbuka
        for _ in range(50):
            try:
                socket.create_connection(("127.0.0.1", PORT), timeout=1).close()
                break
            except OSError:
                time.sleep(0.2)
        else:
            print("layanan tidak naik; keluaran:", proc.stdout.read() if proc.stdout else "")
            return 1

        h = get("/api/health")
        if h["notes"] != 3:
            gagal.append("health notes: %s (harus 3)" % h["notes"])
        m = get("/api/metrics")
        if m["dead_targets"] != 1 or m["dead_refs"] != 1:
            gagal.append("metrics link mati: %s target / %s rujukan (harus 1/1)"
                         % (m["dead_targets"], m["dead_refs"]))
        if m["orphans"] != 1:
            gagal.append("metrics nirlink: %s (harus 1, Catatan C)" % m["orphans"])

        s, rest = ws_connect("127.0.0.1", PORT)
        awal, rest = ws_read(s, rest)
        snap = json.loads(awal)
        if snap.get("notes") != 3:
            gagal.append("WS snapshot awal bukan 3 note: %s" % snap.get("notes"))

        # ubah vault -> pindai berkala harus menambah baris riwayat dan menyiarkannya
        with open(os.path.join(akar, "Catatan D.md"), "w", encoding="utf-8") as fh:
            fh.write("# D\n\n> ringkas\n\n[[Catatan A]]\n\nTags: #uji\n")
        dorong, rest = ws_read(s, rest, timeout=25)
        if json.loads(dorong).get("notes") != 4:
            gagal.append("WS dorongan tidak melaporkan 4 note: %s" % dorong[:120])

        hist = get("/api/history?n=50")
        if hist["count"] < 2:
            gagal.append("riwayat hanya %d baris (harus >= 2)" % hist["count"])
        else:
            akhir = hist["rows"][-1]
            if akhir["notes"] != 4:
                gagal.append("baris riwayat terakhir bukan 4 note: %s" % akhir)

        # pindai berkala dengan angka sama tidak boleh menambah baris
        time.sleep(5)
        lagi = get("/api/history?n=50")
        if lagi["count"] != hist["count"]:
            gagal.append("riwayat nambah walau angka sama: %d -> %d"
                         % (hist["count"], lagi["count"]))

        s.close()
        h2 = get("/api/health")
        if h2["clients_ws"] != 0:
            gagal.append("clients_ws setelah tutup: %s (harus 0)" % h2["clients_ws"])

        print("health:", {k: h2[k] for k in ("notes", "clients_ws", "scan_ms")})
        print("riwayat:", hist["count"], "baris | terakhir:", hist["rows"][-1] if hist["rows"] else "-")
        if gagal:
            print("PROBE TAHAP 4: GAGAL")
            for g in gagal:
                print(" -", g)
            return 1
        print("PROBE TAHAP 4: LULUS (riwayat, pindai berkala, WebSocket)")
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
