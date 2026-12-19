---
name: vaultkeeper
description: Use when working in the Obsidian vault (notes, recap, lint).
version: 2.8.12
author: Teknium (teknium1), Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Obsidian, Notes, Markdown, Vault]
    related_skills: [question-files]
---

# Obsidian Vault - mekanik + disiplin kerja

Vault kerja: `D:/obsidian/AsistenObsidian` (`OBSIDIAN_VAULT_PATH` di `~/.hermes/.env`). Skill ini dua lapis:

- **Mekanik** - baca, tulis, patch, wikilink, pitfall tool.
- **Disiplin** - 6 fase ORIENT / THINK / WRITE / RECAP / TIDY / LAPOR, supaya vault dipakai untuk berpikir dan berkarya, bukan cuma menimbun catatan.

Konvensi lengkap (peta folder, format note, aturan nama, tempat rekap): `references/konvensi-vault.md`. Bus lintas agent + lintas chat: `scripts/vault_bus.py`. Template: `templates/note-keputusan.md`, `templates/rekap-mingguan.md`, `templates/soul-auto-load.md` (blok siap tempel untuk mengaktifkan skill ini tiap sesi lewat `SOUL.md`). Linter kanonik: `04-Sistem/scripts/vault_lint.py` di dalam vault (jalan di profil mana pun). Skor pengaruh sesi: `scripts/vault_impact.py`.

Skill ini dipasang di semua profil agent dan dimuat otomatis di awal sesi yang menyentuh vault (aturan di `SOUL.md` tiap profil). Skill tidak pernah "selalu dimuat" oleh Hermes: pemicunya blok `SOUL.md` per profil. Kalau bot lain kelihatan belum memakai skill ini, cek berurutan: (a) jalankan perintah bus di blok `SOUL.md`-nya apa adanya - path yang menunjuk folder profil lama (sisa rename) gagal senyap sehingga bot tampak tidak memakai skill ini padahal sedang jalan; (b) salinan skill di profil itu; (c) blok `SOUL.md`-nya; (d) bukti pemakaian - resep lengkap di `references/distribusi-skill-dan-monitoring.md`. Saat menempel `templates/soul-auto-load.md` ke `SOUL.md`: tempel HANYA blok kode di dalamnya, jangan ekor dokumentasinya (tabel "Yang dijanjikan blok ini" + daftar periksa) - itu buat manusia dan salah satu poinnya menyuruh bot menjalankan `hermes --profile ... skills list` dari dalam sesi; dan ganti placeholder `<skill>` jadi path absolut folder skill profil itu, sebab `<skill>` literal bikin perintahnya gagal di shell. Sama pentingnya: kalau `SOUL.md` profil itu juga membatasi wilayah kerja ("semua operasi file hanya di folder X"), tambahkan pengecualian eksplisit untuk vault, folder skill profil, dan folder `questions/`, kalau tidak blok pemicunya kalah oleh larangan itu.

## 1. ORIENT - awal sesi, 1 file saja

Baca `04-Sistem/INDEX - Vault.md` (satu layar: proyek aktif, rekap terakhir, keputusan terbuka) lalu `04-Sistem/Bus Sesi Agent.md` (sesi lain yang sedang jalan + klaim note + ekor 8 entri terakhir: siapa mengerjakan apa, skor pengaruhnya, entri yang ditujukan ke profilmu). Lalu catat kehadiran sesi ini:

```bash
python "<skill>/scripts/vault_bus.py" --open --note "<tujuan sesi ini>"
```

Itu yang membuat sesi ini terlihat oleh sesi lain - termasuk 10 chat bot yang sama yang jalan bersamaan. Dua berkas itu cukup untuk tahu keadaan sebelum menyentuh note apa pun. MOC dan 660-an note hanya dibuka kalau butuh daftar penuh; kalau topik sudah jelas, langsung `_Portal <Kategori>.md`.

Refresh index + laporan link satu perintah:

```bash
python "D:/obsidian/AsistenObsidian/04-Sistem/scripts/vault_lint.py" --vault "D:/obsidian/AsistenObsidian" --report --index
```

## 2. THINK - keputusan punya rumah

Keputusan yang mengubah arah (arsitektur, alur kerja, tool, gaya penulisan) ditulis jadi `Keputusan - <Topik>.md` di folder proyek, atau `02-Workflow/` kalau lintas proyek, pakai `templates/note-keputusan.md`. Seksi wajib: Konteks, Opsi, Keputusan, Alasan, Konsekuensi, **Pembalik** (kondisi kapan keputusan ini dibatalkan).

Alasan: keputusan yang cuma hidup di chat hilang dalam sepekan; note keputusan bisa dicari, di-link, dan dibatalkan dengan sadar.

Saat butuh keputusan atau approval user: pakai skill `question-files` (file `.md` yang di-tick lalu dikirim balik), jangan `clarify`.

## 3. WRITE - nulis ikut konvensi

Format: `# Judul` lalu blockquote satu baris, `##` seksi berisi tabel/code block (hindari prosa panjang), `## Terkait` minimal 3 wikilink plus alasan singkat, baris `Tags:` di akhir. Tanpa YAML frontmatter. Nama file tanpa em dash. Bahasa Indonesia informal-teknis, istilah teknis tetap Inggris; aturan bahasa lengkap di [[Anti-Slop Writing Rules]].

## Thinking Framework (untuk reasoning kompleks)

Tugas multi-langkah (arsitektur, debug sulit, desain, analisis) pakai framework di `thinking_frameworks.py` supaya kualitas reasoning rata di semua model. Pilih: `cot` (default), `critique` (risiko tinggi), `tot` (banding opsi), `plan` (verifikasi bertahap).

Cara: `render_framework(get_framework("cot"))` -> kirim ke model -> model balas `Step N: ...` -> `verify_steps()`; gagal = minta ulang max 3x -> simpan `save_thinking(topik, steps, "cot")`, lanjut `load_thinking(topik)` di sesi lain.

Aturan: format `Step N:` tak diikuti = tolak; framework cuma buat reasoning kompleks, jangan dipaksa buat tugas pendek.

## Format laporan agent (OUTPUT) — bahasa Indonesia penuh

- Kalimat penjelasan, alasan, kesimpulan: **Bahasa Indonesia** informal-teknis. Jangan campur kata asing.
- Boleh tetap asli: nama brand/teknologi, nama API, path, perintah, kode, pesan error, nama file, nama variabel/fungsi, config key, isi code block, output terminal.
- Benar: "Plugin `vault-otak` aktif di 5 profil; push ke `https://github.com/Syaaddd/Vault-Keeper.git` sukses."
- Salah: "Successfully updated all agent profiles with vault-otak plugin integration".


Note baru masuk leaf folder, lalu `_Portal <Kategori>.md` diperbarui di sesi yang sama. MOC hanya ditambah kalau note-nya penting.

## 4. RECAP - satu tempat per jenis

| Jenis rekap | Rumahnya |
|-------------|----------|
| Sesi kerja biasa | append ke `<Proyek>/Log Sesi.md` |
| Sesi yang mengubah arsitektur/keputusan | note sendiri di folder proyek + `Keputusan - <Topik>.md` |
| Hasil cron agent | `06-Memory/<Agent>/laporan YYYY-MM-DD - <topik>.md` |
| Rekap lintas proyek mingguan | `04-Sistem/Rekap Mingguan - YYYY-Www.md` pakai `templates/rekap-mingguan.md` |

Jangan bikin gaya keempat. Rekap kelompokkan sebagai: selesai, gagal/tertunda, keputusan, next step.

## 5. TIDY - perawatan berkala

`vault_lint.py --report` menulis ulang `04-Sistem/Vault Link Report.md` (link mati, pelanggaran konvensi wajib, sampah, note besar, note nirlink) dan `--index` menyusun `INDEX - Vault.md`. Rapikan hanya yang muncul di laporan, jangan sapu ulang ratusan note sekaligus.

Cara pangkas index yang membengkak: pindahkan deskripsi panjang dari MOC ke `_Portal <Kategori>.md` di bawah heading `## Arsip Ringkasan MOC`, sisakan satu baris label di MOC. Verifikasi wajib setelah pangkas: jumlah wikilink di MOC sebelum == sesudah (di luar blok kode), dan setiap teks yang dipindah benar-benar ada di file tujuan.

Note besar (di atas sekitar 60 KB): pecah jadi note depan ringkas plus arsip `data/<nama> - arsip NN.md` (potongan maksimal sekitar 45 KB). Note depan simpan status/ringkasan/aturan + bagian `## Arsip`. Cara aman: pecah per blok heading, tulis tiap blok dari data yang sudah dipegang di memori ke file arsip, lalu VERIFIKASI tiap heading dan tiap badan blok masih ada di gabungan note depan + arsip (hitungan blok hilang wajib 0) sebelum menimpa note depan. Note yang ditulis cron: dump baru ke `data/<nama> - YYYY-MM.md`, note depan hanya baris status, dan prompt job-nya ikut diubah.

Sweep link mati: resolusi berurutan - nama persis (case-insensitive) -> `_Portal <stem>` -> bentuk ternormalisasi -> satu-satunya kandidat berawalan sama (panjang kunci minimal 6). Jangan pakai pencocokan `contains` tanpa syarat tunggal: hasilnya sampah seperti `[[Security]]`. Skripnya ada: `python "<skill>/scripts/sweep_links.py"` (dry run, cetak usul), `--apply` untuk menulis, `--unwrap` untuk membuka wikilink salah sintaks jadi teks berkode, termasuk `[[...]]` palsu yang lahir dari contoh di dalam blok kode atau prompt (path berkas, shebang, nama perintah). Peta kurasi tangan (nama lama -> nama baru) dibaca dari `04-Sistem/link_map.txt`; entri yang note tujuannya tidak ada dilaporkan dan dilewati, jadi peta boleh disiapkan sebelum note-nya ditulis. Sesudah sapu, jalankan linter lagi dan pastikan jumlah link mati turun dan tidak ada link baru rusak. Target yang benar-benar tidak ada = note belum ditulis: biarkan, cukup tercatat di `Vault Link Report.md`. Link mati **tidak dihapus** kecuali salah sintaks (contoh `[[...slug]]` dari kode Next.js) atau salah nama target. Target dengan >= 5 rujukan dicap "calon note baru" di `Vault Link Report.md` dan `INDEX - Vault.md` (ambang di `CALON_MIN`); itu daftar kerja tertinggi, tulis note-nya, jangan buang link-nya.

Note nirlink (tanpa backlink): tautkan dari portal folder lewat heading `## Catatan Belum Tertaut`, satu bullet per note. Jangan menambahkan heading itu ke note yang ditulis cron, portal, mirror skill, atau arsip `data/` - agent cron bisa menulis ulang file itu dan tautannya hilang.

Portal folder TIDAK dikecualikan dari cek nirlink: `_Portal <Kategori>.md` yang baru dibuat langsung muncul di daftar nirlink sampai ada note yang menautkannya. Sebelum melaporkan portal baru selesai, beri backlink balik dari 2-3 catatan di folder itu (portal tingkat atas juga dari `INDEX - Vault.md`).

Sesudah sapu, samakan angka: linter dan `/api/panel` vaultd (kalau layanan hidup) harus menyebut jumlah link mati dan nirlink yang sama. Beda angka berarti layanan belum memindai ulang (tunggu `VAULTD_RESCAN_S`) - jangan laporkan salah satu angka sebagai hasil akhir.

Nama portal folder kategori: folder `NN-Nama` punya portal `_Portal Nama.md` di dalamnya (angka dibuang). `_Portal 01-Proyek` tidak ada; itu kesalahan yang paling sering muncul saat menyapu link.

Kalau vault sudah repo git, commit sebelum operasi besar dan pulihkan file salah pakai `git checkout HEAD -- <path>`. JANGAN pakai `git clean -f` di vault: cron agent menulis file baru yang belum terlacak (misalnya `data/<nama> - YYYY-MM.md`), dan `clean` menghapusnya tanpa riwayat. Cara aman membuang file sisa: hapus per path, bukan per folder. Skrip pemecah note pernah menghapus arsip lama karena menghapus `<stem> - arsip *.md` sebelum menulis ulang: cek dulu apakah arsip yang ada memang hasil pecahan note yang sama sebelum menghapus.

`04-Sistem/vault_lint_allow.txt` menampung pola note yang aksara CJK-nya sengaja (nama layanan asing, kutipan bukti, data mentah `data/*.md`); linter melewati cek aksara untuk pola itu, jadi jangan buang waktu menghapus CJK di dalam data mentah.

Cek kesehatan rutin: skrip `~/AppData/Local/hermes/scripts/vault_health.py` menjalankan linter lalu mencetak ringkasan pendek. Cron `Vault health mingguan` (id `6d9cb2cfe407`, Senin 08.00 WIB, mode `--no-agent`, kirim ke #minju-chat) memanggilnya; stdout skrip langsung jadi pesan, tanpa LLM. Kalau linter dipindah, ubah `LINT`/`VAULT` di skrip itu.

## 6. LAPOR - skor pengaruh (WAJIB tiap kali skill ini dimuat)

Kalau skill ini sudah dimuat di satu sesi, skrip ini dijalankan SEKALI di akhir sesi, apa pun hasilnya. Sesi yang cuma membaca tetap lapor: skornya rendah, dan itu jujur. Jangan menunggu ada perubahan vault dulu.

```bash
python "<skill>/scripts/vault_impact.py" --send --note "<apa yang dikerjakan sesi ini>"
```

Isi laporan sengaja rinci supaya bisa dianalisis, bukan cuma satu angka:

- kepala: skor + arah dibanding laporan lalu, waktu, HEAD, jumlah note, profil + pemicu sesi, baris `--note`;
- penilaian per butir: kesehatan vault 40 (wajib 0, sampah 0, link mati tidak naik, nirlink tidak naik), efek kerja 40 (jumlah note berubah, bonus kalau >= 10 note, jejak `data/`), alur 20 (note Keputusan/Rekap disentuh, index + report segar);
- angka vault sebelum -> sekarang: link mati target + rujukan, pelanggaran wajib, sampah, nirlink, note besar, anjuran belum dipenuhi, total note;
- blok kandidat kerja berikutnya: link mati paling sering dirujuk, note besar yang bisa dipecah, nirlink teratas, daftar note yang berubah di sesi itu;
- tren sampai 5 laporan terakhir + arahnya.

Pesan dipagu 1900 karakter (batas Discord); blok opsional dipotong dari yang paling kurang penting, rincian penuh selalu ada di `04-Sistem/vault_impact_state.json` (riwayat 10 laporan, lengkap dengan angka tiap laporan).

`--selftest` menguji rumus skor (batas 0 dan 100, kasus vault rusak, pagu pesan). Jalankan setiap kali bobot komponen, parsing lint, atau tata letak laporan diubah. `--send-if-stale N` melewati pengiriman kalau laporan terakhir lebih muda dari N jam; dipakai wrapper cron harian supaya sesi dan cron tidak dobel kirim.

Skor itu proksi terukur (kesehatan vault + jejak kerja), bukan uji kausal. Laporkan apa adanya; jangan naikkan angka dengan mengarang kerja. Isi `--note` supaya tren bisa dibaca manusia, bukan cuma angka naik-turun. Kalau pengiriman gagal, sebut kegagalannya di balasan akhir sesi, jangan diam. Target channel, cron `--no-agent`, dan cara membaca `history` untuk analisis tren ada di `references/distribusi-skill-dan-monitoring.md`.

## 7. Bus sesi lintas agent dan lintas chat

Satu bot bisa punya banyak chat jalan bersamaan, dan Hermes memisahkan riwayat, memory, serta konteks tiap sesi. Yang menyambungkan mereka adalah file di vault: `04-Sistem/Bus Sesi Agent.md`. Tiap sesi menuliskan kehadirannya di awal, membaca sesi lain yang sedang aktif, mengunci note yang digarap, lalu menutup dengan hasil + skor. Bot lain memakai file yang sama, jadi satu mekanisme ini menutup dua kebutuhan: antar chat dalam satu bot, dan antar bot.

```bash
python "<skill>/scripts/vault_bus.py" --open --note "<tujuan sesi>"      # awal sesi
python "<skill>/scripts/vault_bus.py" --read                             # sesi aktif + klaim + 8 entri terakhir
python "<skill>/scripts/vault_bus.py" --read --untuk <profil>            # + entri serah-terima
python "<skill>/scripts/vault_bus.py" --claim "<path note>"              # sebelum menyunting note
python "<skill>/scripts/vault_bus.py" --release "<path note>"            # kalau batal menyunting
python "<skill>/scripts/vault_bus.py" --close --note "<hasil>"           # akhir sesi
```

- Baris berisi: waktu, profil, aktor, id sesi, chat, status (buka/tutup), skor pengaruh, jumlah note berubah, ringkas kerja, opsional `untuk: <profil>`. Id sesi diambil dari `HERMES_SESSION_ID`, chat dari `HERMES_SESSION_CHAT_NAME`, jadi dua sesi bot yang sama tetap bisa dibedakan.
- Blok "Sesi aktif" menampilkan sesi status buka maksimal 6 jam terakhir; sesi lain yang masih jalan langsung kelihatan sebelum kamu menyentuh note yang sama. Status tutup ditulis otomatis oleh `vault_impact.py` di fase LAPOR; `--close` untuk sesi yang ditutup manual.
- Klaim note: `--claim "<path>"` mengunci satu note supaya dua sesi tidak menyunting bareng. Skrip keluar dengan kode 2 kalau note itu dipegang sesi lain; kalau itu terjadi, JANGAN lanjut menyunting note tersebut - pilih note lain atau sepakati dulu lewat bus, dan sebutkan bentroknya di balasan akhir. Klaim otomatis dilepas saat sesi ditutup; klaim yang menggantung lewat 6 jam dianggap mati.
- Serah-terima kerja ke bot lain: `--close --note "<kelanjutannya>" --untuk <profil>` (mis. `--untuk developer-wahyu`). Bot tujuan melihatnya di ORIENT lewat `--read --untuk <profil>`, jadi tidak perlu kirim chat.
- Entri disimpan per bulan di `04-Sistem/data/bus-sesi-agent - YYYY-MM.md`; note depan hanya memuat sesi aktif, klaim, dan ekor 8 entri supaya sekali baca selesai. Arsip bulanan jangan diedit tangan. Klaim tersimpan di `04-Sistem/bus_klaim.json`.
- Salinan Rust: `D:\tools\target\release\vaultctl.exe` (`vaultctl open|close|read|claim|release`, subcommand bukan flag `--open`) menulis berkas yang sama, jadi kedua versi boleh bergantian. Python tetap kanonik sampai `vault_impact.py` juga dipindah; jaga paritasnya dengan `parity_bus.py` (repo `rust/vaultd/`). Kalau mengubah biner Rust itu, ikut skill `rust-windows-gnu`.
- Layanan lokal `vaultd` di `http://127.0.0.1:8787` (GUI `/`, API `/api/panel`) memantau vault yang sama dan yang bisa dipakai cepat saat lint python lambat: kartu skor pengaruh + tren, bus + klaim, kepatuhan agent, utang vault, HEAD commit. Pendampingnya: `scripts/vault_tagihan.py` (tagihan kepatuhan harian, cron 21:15 ke #monitoring-vault-keeper) dan `scripts/vaultd_keepalive.py` (cron 30 menit, menghidupkan layanan yang mati, diam saat sehat). Rincian + probe: `rust/vaultd/README.md` di repo.
- Tampilan GUI dan pesan tagihan dibaca user manusia, jadi wajib lulus uji baca awam: judul kalimat biasa plus satu baris penjelas, status ditandai kata ("masih ada"/"bersih") bukan warna saja, kamus istilah untuk semua jargon halaman, waktu relatif ("22 detik lalu") bukan cap waktu mentah, kartu ringkasan "perlu dilihat" di atas. Aturan lengkapnya di skill `frontend-design`. Verifikasi dengan render halaman di browser + screenshot + critique visual, dan assert lewat `document.body.innerText`; cek HTML sumber saja tidak membuktikan tulisan benar-benar tampil setelah skrip jalan.

Sebelum melaporkan "bus sudah jalan", buktikan dengan sesi paralel + probe bot nyata - resepnya di `references/distribusi-skill-dan-monitoring.md` bagian 3b. Klaim di balasan akhir harus berangkat dari keluaran perintah, bukan dari harapan bahwa sesi lain akan mematuhinya.

## Distribusi skill (ubah satu, sebar ke semua)

Skill ini hidup di empat tempat dan wajib disamakan setiap kali isinya diubah:

1. `~/AppData/Local/hermes/skills/note-taking/vaultkeeper/` - sumber kanonik (SKILL.md, references/, templates/, scripts/). Blok pemicu tiap sesi: `templates/soul-auto-load.md`.
2. `profiles/<nama>/skills/note-taking/vaultkeeper/` - salinan untuk tiap profil aktif. Salin ulang SELURUH folder dengan `shutil.copytree` setelah `shutil.rmtree`, jangan menambal satu berkas per profil; salinan yang tertinggal versinya bikin dua perilaku berbeda antar bot.
3. `05-Skills/note-taking/vaultkeeper.md` di vault - mirror. Tulis dari badan `SKILL.md` (bagian setelah frontmatter) plus satu baris versi di atasnya, lalu commit di repo vault.
4. Repo `Syaaddd/Vault-Keeper-` branch `main` - clone ke scratch, salin `SKILL.md` + `references/` `templates/` `scripts/`, commit (pesan bahasa Indonesia bergaya `feat(skill): ...`), push, lalu buktikan lewat `gh api repos/Syaaddd/Vault-Keeper-/git/trees/main?recursive=1`.

Verifikasi sebaran tiap kali: baca `version:` di `SKILL.md` semua salinan, samakan `md5sum` tiap `scripts/*.py` antar salinan, dan pastikan `hermes --profile <nama> skills list` menampilkan skill itu `enabled`. Naikkan versi setiap isi berubah supaya ketidaksamaan langsung kelihatan. Cara memasang di profil baru, memicu pemuatan, dan membuktikan bot benar memakainya: `references/distribusi-skill-dan-monitoring.md`.

## Vault path

Use a known or resolved vault path before calling file tools.

The documented vault-path convention is the `OBSIDIAN_VAULT_PATH` environment variable, for example from `${HERMES_HOME:-~/.hermes}/.env`. If it is unset, use `~/Documents/Obsidian Vault`.

File tools do not expand shell variables. Do not pass paths containing `$OBSIDIAN_VAULT_PATH` to `read_file`, `write_file`, `patch`, or `search_files`; resolve the vault path first and pass a concrete absolute path. Vault paths may contain spaces, which is another reason to prefer file tools over shell commands.

If the vault path is unknown, `terminal` is acceptable for resolving `OBSIDIAN_VAULT_PATH` or checking whether the fallback path exists. Once the path is known, switch back to file tools.

## Mekanik file

- **Baca**: `read_file` dengan path absolut (numbering + pagination), bukan `cat`.
- **Daftar**: `search_files` `target: "files"`, `pattern: "*.md"`, bukan `ls`/`find`.
- **Cari**: `search_files` `target: "content"` + `file_glob: "*.md"`.
- **Buat note**: `write_file` dengan markdown penuh, bukan heredoc.
- **Append**: `read_file` dulu, lalu `patch` dengan anchor stabil (heading / blok penutup); `write_file` kalau menulis ulang lebih jelas.
- **Edit terarah**: `patch` selama konteksnya unik. Path non-ASCII: lihat Pitfall.

## Pitfalls (semua pernah kena)

- **Path non-ASCII**: `patch`/`read_file` bisa gagal "Failed to read file" pada path berisi em dash walau filenya ada. Panggil `patch()` dari `execute_code` untuk path seperti itu. `search_files(target="files")` glob `*Case Study*` mengembalikan 0, sementara `*Case*` jalan.
- **Rename note**: sapu semua `[[nama lama]]` di seluruh note DULU, baru `os.rename`. Wikilink berbasis nama file, jadi rename tanpa sapu link = note nirlink.
- **Link mati**: cek target ada di daftar nama file aktual, termasuk underscore portal (`[[_Portal X]]`, bukan `[[Portal X]]`). Lewati blok kode saat memindai, kalau tidak contoh di dalam code block jadi false positive.
- **`.obsidian/*.json`**: edit pakai `execute_code` + `json.dump()`, jangan `write_file`/`patch` (JSON satu baris bikin anchor patch tidak andal). Baca dulu supaya key lain tidak hilang.
- **Teks panjang hasil generate**: assert tidak ada codepoint CJK/fullwidth dan assert sentinel yang mau disisipkan benar-benar masuk, sebelum `write_file`. Cek visual tidak cukup.
- **`$TMPDIR`**: tidak diteruskan ke kernel `execute_code`, dan di `terminal` variabelnya kosong sehingga `cd "$TMPDIR"` gagal `null directory`. Pakai path scratch absolut (`C:/Users/<user>/AppData/Local/hermes/cache/scratch`) dan panggil skrip dengan path absolut, jangan `cd "$TMPDIR" && python x.py`.
- **Sumber 403/blokir**: ambil markdown mentah via `curl` ke raw URL, batch beberapa URL dalam satu `execute_code`.
- **`write_file` menolak menimpa berkas**: penjaga read-before-write menganggap berkas yang diedit lewat `patch`/`execute_code` (atau yang baru dibaca sebagian dengan `offset`/`limit`) sebagai belum dibaca. Menulis ulang berkas penuh: tulis ke path scratch dulu, lalu `cp` ke tujuan; atau `read_file` berkas itu sekali lagi di giliran yang sama sebelum `write_file`.

## Stray / duplicate vault cleanup

Kalau ada beberapa folder vault berdampingan (kopian typo dari sesi lama), konsolidasi ke vault kanonik, jangan dibiarkan:

1. Daftar tiap kandidat + jumlah file & `.md`. Jangan menebak yang kanonik kalau lebih dari satu berisi konten nyata - konfirmasi ke user.
2. Bandingkan file senama: jumlah karakter, baris, md5, daftar heading. Klasifikasi identik / tersuperseded / unik.
3. Gabung hanya konten unik. Kalau stray punya tabel lebih baru, ganti tabel lama, jangan tempel dua tabel yang saling bertentangan.
4. Sisipkan seksi baru di anchor heading nyata, bukan ujung file.
5. Verifikasi sentinel: assert 8-15 string khas dari konten stray muncul di note gabungan.
6. Baru hapus folder stray, lalu list ulang folder induk untuk memastikan tinggal satu vault.

**Urutan wajib: gabung -> verifikasi -> hapus.** Menghapus sebelum verifikasi = kehilangan data permanen.

## Wikilinks

Obsidian me-resolve `[[Note Name]]` berbasis nama file. Tulis bare `[[Note Name]]` tanpa prefix folder; pakai `[[Folder/Note]]` hanya kalau ada dua note bernama sama.

## Aksen folder

`.obsidian/snippets/folder-colors.css` memberi warna per folder (`[data-path^]`), portal dapat aksen emas + prefix `◆`. Sub-folder baru di `03-Referensi/` harus dapat blok CSS sendiri, dan `"folder-colors"` harus ada di `enabledCssSnippets` (`appearance.json`). Warna node graph ada di `graph.json` -> `colorGroups` (rgb desimal).
