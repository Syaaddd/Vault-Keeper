#!/usr/bin/env python3
"""Sapu link mati sesuai aturan skill vaultkeeper fase TIDY.

Resolusi berurutan: nama persis (case-insensitive) -> `_Portal <stem>` -> bentuk
ternormalisasi -> satu-satunya kandidat berawalan sama (kunci minimal 6 aksara).
Bagian `|alias`, `#bagian`, dan `^blok` di dalam wikilink dijaga.

Aturan kanonik: link mati yang targetnya benar-benar belum ditulis DIBIARKAN (cukup
tercatat di `Vault Link Report.md`); skrip ini hanya memperbaiki nama target yang
sebenarnya sudah ada. `--unwrap` untuk membuang wikilink yang salah sintaks
(contoh `[[...slug]]` dari potongan kode Next.js).

    python sweep_links.py                  # usul perubahan (dry run)
    python sweep_links.py --apply          # tulis perubahan
    python sweep_links.py --apply --unwrap # sekalian buka wikilink salah sintaks
    python sweep_links.py --selftest
"""
import argparse
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vault_lint as vl  # noqa: E402  (aturan skip/generated/fenced-link dipakai bersama)

MIN_PREFIX = 6
UNWRAP = re.compile(r"^[a-z0-9_\-/]+$")  # target gaya slug kode, tanpa spasi


def normal(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^0-9a-zA-Z]+", "", s).lower()


def indeks(notes):
    stems, norm_map, portals = {}, {}, {}
    for rel, _full in notes:
        nama = os.path.basename(rel)[:-3]
        stems[nama.lower()] = nama
        norm_map.setdefault(normal(nama), []).append(nama)
        if nama.startswith("_Portal "):
            portals[normal(nama[len("_Portal "):])] = nama
    return stems, norm_map, portals


def pecah(target):
    """(target asli, bagian belakang '|...'/'#...'/'^...' yang harus dijaga)."""
    m = re.match(r"^([^|#^]*)(.*)$", target)
    return m.group(1).strip(), m.group(2)


def peta_link(vault):
    """`04-Sistem/link_map.txt`: nama lama -> nama baru (kurasi tangan, menang duluan)."""
    p = os.path.join(vault, "04-Sistem", "link_map.txt")
    out = {}
    if os.path.exists(p):
        for ln in open(p, encoding="utf-8"):
            ln = ln.split("#", 1)[0].strip()
            if not ln or "|" not in ln:
                continue
            lama, baru = [x.strip() for x in ln.split("|", 1)]
            if lama and baru:
                out[lama.lower()] = baru
    return out


def resolusi(stem, stems, norm_map, portals):
    kunci = stem.lower()
    if kunci in stems:
        return None  # sudah hidup
    if kunci in portals:
        return portals[kunci]
    n = normal(stem)
    if not n:
        return None
    kandidat = norm_map.get(n) or []
    if len(kandidat) == 1:
        return kandidat[0]
    if len(n) >= MIN_PREFIX:
        awalan = [nama for key, nama_lain in norm_map.items() if key.startswith(n)
                  for nama in nama_lain]
        if len(awalan) == 1:
            return awalan[0]
    return None


def sapu(vault, apply=False, unwrap=False):
    notes, assets, _junk = vl.scan(vault)
    vl.ASSETS_SEEN = assets
    stems, norm_map, portals = indeks(notes)
    peta = peta_link(vault)
    hidup = set(n.lower() for n in stems.values())
    perbaikan, dibuang, diabaikan, sisa = [], [], [], set()
    for rel, full in notes:
        if os.path.basename(rel) in vl.GENERATED:
            continue
        raw = open(full, encoding="utf-8", newline="").read()
        teks = vl.strip_boxes(raw)
        if "[[" not in teks:
            continue
        baru = raw
        for m in vl.WIKILINK.finditer(teks):
            target = m.group(1)
            stem, ekor = pecah(target)
            if not stem:
                continue
            if stem.split("/")[-1].lower() in hidup or stem.split("/")[-1].lower() in assets:
                continue
            pendek = stem.split("/")[-1]
            ganti = peta.get(pendek.lower())
            if ganti is None:
                ganti = resolusi(pendek, stems, norm_map, portals)
            elif ganti.lower() not in hidup:
                diabaikan.append((rel, pendek, ganti))
                ganti = None
            if ganti and ganti.lower() != stem.lower():
                lama, baru_link = m.group(0), "[[%s%s]]" % (ganti, ekor)
                if lama in baru:
                    baru = baru.replace(lama, baru_link, 1)
                    perbaikan.append((rel, lama, baru_link))
            elif not ganti and unwrap and UNWRAP.match(stem) and " " not in target and "/" not in stem:
                lama = m.group(0)
                if lama in baru:
                    baru = baru.replace(lama, "`%s`" % stem, 1)
                    dibuang.append((rel, lama))
            elif not ganti:
                sisa.add(stem)
        if baru != raw and apply:
            with open(full, "w", encoding="utf-8", newline="") as f:
                f.write(baru)
    return perbaikan, dibuang, diabaikan, sorted(sisa)


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "03-Referensi", "Database"))
        os.makedirs(os.path.join(tmp, "04-Sistem"))
        open(os.path.join(tmp, "03-Referensi", "Database", "pgvector - Vector Search di PostgreSQL.md"),
             "w", encoding="utf-8").write("# pgvector\n\n> ringkas\n\n## Terkait\n- [[X]]\n- [[Y]]\n- [[Z]]\n\nTags: #uji\n")
        open(os.path.join(tmp, "03-Referensi", "_Portal Database.md"), "w", encoding="utf-8").write(
            "# Portal\n\n> ringkas\n\n## Terkait\n- [[pgvector - Vector Search di PostgreSQL]]\n- [[B]]\n- [[C]]\n\nTags: #portal\n")
        open(os.path.join(tmp, "03-Referensi", "Catatan.md"), "w", encoding="utf-8").write(
            "# Catatan\n\n> ringkas\n\nLihat [[pgvector]], [[System  Design - High Level]], [[Salah]] dan [[page-a]].\n\n"
            "## Terkait\n- [[A]]\n- [[B]]\n- [[C]]\n\nTags: #uji\n")
        perbaikan, _dibuang, _diabaikan, sisa = sapu(tmp)
        assert ("03-Referensi/Catatan.md", "[[pgvector]]", "[[pgvector - Vector Search di PostgreSQL]]") in perbaikan, perbaikan
        assert "page-a" in sisa and "System  Design - High Level" in sisa, sisa
        open(os.path.join(tmp, "04-Sistem", "link_map.txt"), "w", encoding="utf-8").write(
            "# peta uji\nSystem  Design - High Level | pgvector - Vector Search di PostgreSQL\nSalah | Tidak Ada Note Ini\n")
        perbaikan, _dibuang, diabaikan, _sisa = sapu(tmp)
        assert any(b == "[[pgvector - Vector Search di PostgreSQL]]" for _r, _l, b in perbaikan), perbaikan
        assert diabaikan and diabaikan[0][1] == "Salah", diabaikan
        sapu(tmp, apply=True, unwrap=True)
        hasil = open(os.path.join(tmp, "03-Referensi", "Catatan.md"), encoding="utf-8").read()
        assert "[[pgvector - Vector Search di PostgreSQL]]" in hasil and "`page-a`" in hasil, hasil
        print("selftest lulus")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default=None)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--unwrap", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    vault = vl.vault_path(a.vault)
    perbaikan, dibuang, diabaikan, sisa = sapu(vault, a.apply, a.unwrap)
    print("vault: %s | mode: %s" % (vault, "TULIS" if a.apply else "dry run"))
    print("perbaikan target: %d" % len(perbaikan))
    for rel, lama, baru in perbaikan:
        print("  %s: %s -> %s" % (rel, lama, baru))
    if dibuang:
        print("wikilink salah sintaks dibuka jadi teks: %d" % len(dibuang))
        for rel, lama in dibuang:
            print("  %s: %s" % (rel, lama))
    if diabaikan:
        print("entri link_map.txt diabaikan (note tujuan tidak ada): %d" % len(diabaikan))
        for rel, lama, baru in diabaikan:
            print("  %s: %s -> %s" % (rel, lama, baru))
    print("target benar-benar belum ada (dibiarkan): %d" % len(sisa))
    if not a.apply:
        print("jalankan ulang dengan --apply untuk menulis")
    return 0


if __name__ == "__main__":
    sys.exit(main())
