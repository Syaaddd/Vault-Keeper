# Vault-Keeper

Skill Hermes untuk menggarap vault Obsidian `AsistenObsidian` (dan vault Obsidian lain yang ikut konvensi ini): mekanik baca/tulis note, disiplin kerja 6 fase, linter kesehatan vault, bus sesi lintas agent dan lintas chat, skor pengaruh per sesi, plus aturan pecah note besar.

Versi: **2.8.3** (dulu bernama `obsidian`).

## Isi

| Berkas | Fungsi |
|---|---|
| `SKILL.md` | Induk skill: 6 fase ORIENT / THINK / WRITE / RECAP / TIDY / LAPOR, mekanik file, pitfalls |
| `references/konvensi-vault.md` | Peta folder, format note, aturan nama file, tempat rekap, pola arsip, sapu link |
| `references/distribusi-skill-dan-monitoring.md` | Cara memasang di profil baru, memicu pemuatan otomatis, dan membuktikan bot memakainya |
| `templates/note-keputusan.md` | Template note keputusan (Konteks, Opsi, Keputusan, Alasan, Konsekuensi, Pembalik) |
| `templates/rekap-mingguan.md` | Template rekap lintas proyek mingguan |
| `templates/soul-auto-load.md` | Blok siap tempel di `SOUL.md` supaya skill ini dimuat tiap sesi + cara memeriksanya |
| `scripts/vault_lint.py` | Linter vault (stdlib Python, tanpa dependensi): link mati, pelanggaran konvensi wajib, sampah, note besar, note nirlink, aksara CJK nyasar |
| `scripts/vault_health.py` | Pembungkus tipis untuk cron: jalankan linter, cetak ringkasan 4-5 baris |
| `scripts/vault_impact.py` | Skor pengaruh skill rinci per sesi vault + kirim ke Discord lewat `hermes send` |
| `scripts/vault_bus.py` | Bus sesi lintas agent dan lintas chat: status buka/tutup, id sesi, klaim note anti-bentrok, serah-terima `--untuk` |

`vault_lint.py`, `vault_bus.py`, dan `vault_impact.py` punya `--selftest` untuk menguji logikanya tanpa menyentuh vault.

## Pasang sebagai skill Hermes

Salin folder ini (tanpa README) ke direktori skill profil:

```bash
git clone https://github.com/Syaaddd/Vault-Keeper-.git
cp -r Vault-Keeper ~/.hermes/skills/note-taking/vaultkeeper
```

Di Windows, direktori profilnya misalnya `C:\Users\<user>\AppData\Local\hermes\skills\note-taking\vaultkeeper`.

Setelah itu skill bisa dimuat dengan `skill_view(name='vaultkeeper')`.

Hermes tidak punya mekanisme "skill selalu dimuat": pemuatan otomatis dipicu blok aturan di `SOUL.md` tiap profil. Contoh blok itu plus cara membuktikan bot benar memakainya ada di `references/distribusi-skill-dan-monitoring.md`.

## Aktifkan tiap sesi lewat SOUL.md

Skill Hermes selalu on-demand. Supaya `vaultkeeper` dimuat tiap sesi yang menyentuh vault, tempel satu blok pendek di `SOUL.md` profil (`~/AppData/Local/hermes/SOUL.md` untuk profil default, `~/AppData/Local/hermes/profiles/<nama>/SOUL.md` untuk profil lain). Isi `SOUL.md` ikut system prompt tiap sesi, jadi blok itu berfungsi sebagai pemicu.

Blok siap tempel, tabel efek tiap fase, dan daftar periksa kalau blok tidak berefek: `templates/soul-auto-load.md`. Dua hal yang paling sering salah:

- Blok ditempel di sesi yang sedang berjalan; efeknya baru terasa di sesi berikutnya, karena prompt sesi aktif tidak dibangun ulang.
- Skill belum terpasang di profil itu. Cek `hermes --profile <nama> skills list`, harus tampil `enabled` sebelum menyalahkan `SOUL.md`.

## Jalankan linter

```bash
python scripts/vault_lint.py --vault "D:/obsidian/AsistenObsidian" --report --index
```

Opsi lain: `--list broken`, `--list konvensi`, `--list sampah`, `--list besar`, `--list nirlink` (tanpa nilai = semua).

Linter menulis dua berkas di vault: `04-Sistem/Vault Link Report.md` dan `04-Sistem/INDEX - Vault.md` (keduanya auto-generate, jangan diedit manual).

Link mati dengan >= 5 rujukan ditandai **calon note baru** di kedua berkas itu (ambang di `CALON_MIN`). Aturan yang dipakai: link mati tidak dihapus kecuali salah sintaks (contoh `[[...slug]]` dari kode Next.js) atau salah nama target; target yang memang belum ditulis berarti note-nya yang perlu dibuat, bukan link-nya yang dibuang.

## Bus sesi lintas agent dan lintas chat (fase ORIENT + LAPOR)

Hermes memisahkan setiap sesi: bot lain, bahkan chat lain di bot yang sama, tidak saling melihat riwayat. Penyambungnya file di vault, `04-Sistem/Bus Sesi Agent.md`. Tiap sesi menulis kehadirannya di awal, membaca sesi lain yang masih jalan, mengunci note yang sedang digarap, lalu menutup dengan hasil + skor.

```bash
python scripts/vault_bus.py --open --note "<tujuan sesi>"   # awal sesi (status buka)
python scripts/vault_bus.py --read                          # sesi aktif + klaim + ekor 8 entri
python scripts/vault_bus.py --read --untuk <profil>         # + entri serah-terima untuk bot ini
python scripts/vault_bus.py --claim "<path note>"           # kunci note (exit 2 = dipegang sesi lain)
python scripts/vault_bus.py --release "<path note>"         # batal menyunting (--paksa untuk klaim lama)
python scripts/vault_bus.py --close --note "<hasil>"        # akhir sesi
python scripts/vault_bus.py --json                          # keluaran mesin: sesi aktif, klaim, ekor
```

- Baris bus memuat waktu, profil, aktor, id sesi (`HERMES_SESSION_ID`), chat (`HERMES_SESSION_CHAT_NAME`), status buka/tutup, skor pengaruh, jumlah note berubah, ringkas kerja, dan opsional `untuk: <profil>`.
- Blok "Sesi aktif" menampilkan sesi status buka maksimal 6 jam terakhir, jadi dua chat bot yang jalan bersamaan saling kelihatan sebelum menyentuh note yang sama.
- Klaim note disimpan di `04-Sistem/bus_klaim.json`, otomatis dilepas saat sesi ditutup, dan dianggap mati setelah 6 jam.
- Arsip bulanan di `04-Sistem/data/bus-sesi-agent - YYYY-MM.md`; note depan hanya memuat sesi aktif, klaim, dan ekor 8 entri.
- `vault_impact.py` menulis baris tutup otomatis di akhir sesi (skor, jumlah note berubah, isi `--note`), sekaligus melepas klaim sesi itu.

## Skor pengaruh tiap sesi (fase LAPOR)

Sesudah kerja vault, hitung dan kirim skor pengaruh sesi:

```bash
python scripts/vault_impact.py --send --note "<apa yang dikerjakan>"
```

Laporannya rinci supaya bisa dianalisis: kepala (skor, arah dibanding laporan lalu, waktu, HEAD, jumlah note), penilaian per butir, angka vault sebelum -> sekarang, kandidat kerja berikutnya (link mati paling sering dirujuk, note besar, note nirlink), dan tren sampai 5 laporan terakhir. Pesan dipagu 1900 karakter untuk batas Discord.

Komponen skor: kesehatan vault 40 poin (pelanggaran wajib 0, sampah 0, link mati & note nirlink tidak naik), efek kerja 40 poin (jumlah note berubah sejak laporan terakhir, termasuk jejak `data/`), alur 20 poin (note Keputusan/Rekap disentuh, index + report segar). State pembanding: `<vault>/04-Sistem/vault_impact_state.json` (riwayat 10 laporan). Target kirim diatur konstanta `CHANNEL` di dalam skrip.

Skor itu proksi terukur, bukan uji kausal: yang dinilai keadaan vault dan jejak kerja, bukan klaim "skill bikin hasil lebih baik". Opsi lain: `--send-if-stale N` (kirim hanya kalau laporan terakhir lebih lama dari N jam, dipakai cron harian lewat wrapper `vault_impact_daily.py`), `--untuk <profil>` (tandai serah-terima di bus), `--no-bus` (matikan tulisan bus), `--selftest` (uji rumus skor).

## Cek kesehatan berkala

`scripts/vault_health.py` dipanggil cron mingguan: jalankan linter, kirim ringkasan pendek. Di Hermes bisa dipasang mode tanpa LLM:

```bash
hermes cron create "0 8 * * 1" --name "Vault health mingguan" --script vault_health.py --no-agent --deliver discord:<channel_id> --timezone Asia/Jakarta
```

## Konvensi inti yang ditegakkan

- Nama file tanpa em dash dan tanpa aksara non-ASCII; portal bernama `_Portal <Kategori>.md` dan dirujuk `[[_Portal <Kategori>]]`.
- Note tanpa YAML frontmatter; blockquote ringkasan + `## Terkait` minimal 3 wikilink + baris `Tags:` di akhir.
- Note di atas sekitar 60 KB dipecah: note depan ringkas plus arsip `data/<nama> - arsip NN.md` (potongan maksimal sekitar 45 KB); arsip yang masih kelebihan dipecah lagi jadi `<arsip> - bagian NN.md`.
- Note yang ditulis agent/cron: dump mentah ke `data/<nama> - YYYY-MM.md`, note depan hanya baris status.
- Note tanpa backlink ditautkan dari portal folder lewat heading `## Catatan Belum Tertaut`.
- Vault disimpan sebagai repo git lokal; jangan pakai `git clean -f` di dalam vault karena bisa menghapus keluaran cron yang belum terlacak.

## Riwayat versi

| Versi | Isi |
|---|---|
| 2.8.3 | Template `templates/soul-auto-load.md`: blok siap tempel untuk memicu skill tiap sesi lewat `SOUL.md`, plus cara memeriksanya; README dapat bagian cara aktivasi |
| 2.8.2 | Linter menandai link mati >= 5 rujukan sebagai "calon note baru" di laporan + INDEX, plus aturan link mati tidak dihapus kecuali salah sintaks/nama |
| 2.8.1 | Pembuktian bus: wajib sesi paralel + probe bot nyata sebelum melapor "bus sudah jalan" |
| 2.8.0 | Bus sesi lintas chat: status buka/tutup, id sesi + chat, klaim note anti-bentrok (`bus_klaim.json`) |
| 2.7.0 | Bus sesi lintas agent (`vault_bus.py`) + serah-terima `--untuk` |
| 2.6.0 | Laporan skor pengaruh dibuat rinci per butir + delta + kandidat kerja + tren |
| 2.5.0 | Fase LAPOR (skor pengaruh + kirim ke Discord), terpasang di semua profil, auto-load lewat `SOUL.md` |
| 2.4.0 | Rename `obsidian` -> `vaultkeeper`, linter `vault_lint.py` stdlib |

## Lisensi

MIT (lihat header `SKILL.md`).
