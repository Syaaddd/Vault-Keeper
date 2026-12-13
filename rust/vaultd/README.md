# vaultd + vaultctl - layanan monitoring vault (Rust)

Satu biner yang hidup terus, membaca vault `D:\obsidian\AsistenObsidian`, menyimpan hasil pindai di memori, dan menyajikan JSON untuk GUI/website monitoring. Tahap 1-3 selesai: pemindaian + paritas aturan linter, plus `vaultctl` untuk bus sesi yang menulis berkas identik dengan `vault_bus.py`.

Isi folder: `vaultd` (layanan HTTP), `vaultctl` (CLI bus sesi), `parity.py` (linter vs Rust), `parity_bus.py` (bus vs Rust), `build.cmd`, `start-vaultd.cmd`.

## Cara kerja

1. Saat start, `vaultd` memindai seluruh vault sekali (berkas `.md`, lewati `.obsidian`, `.git`, `.trash`, `cache`, `apikeys`).
2. Hasilnya disimpan di memori: jumlah note, link mati per target + jumlah rujukan, nirlink, daftar calon note baru.
3. HTTP melayani JSON dari memori, jadi permintaan berikutnya milidetik (bukan pindai ulang).
4. `POST /api/scan` memaksa pindai ulang (dipakai setelah menulis note, atau nanti oleh watcher berkas di tahap 4).

Aturan link mati sengaja identik dengan `vault_lint.py`: alias dan `#bagian` dibuang, target dicocokkan per basename huruf kecil, blok kode fenced (` ``` ` dan `~~~`) serta inline code diabaikan, nama berkas non-markdown dianggap target hidup. `parity.py` membandingkan kedua implementasi dan keluar dengan kode 1 kalau ada selisih.

## Endpoint

| Metode | Path | Isi |
|--------|------|-----|
| GET | `/` | GUI 5 panel (skor+tren, bus+klaim, kepatuhan, utang vault, git) |
| GET | `/api/panel` | satu JSON berisi semua data panel: `health`, `skor`, `bus`, `utang`, `git` |
| GET | `/api/health` | status, path vault, uptime, klien WebSocket, waktu pindai, jumlah note |
| GET | `/api/metrics` | ringkasan + daftar `calon` dan `dead` (semua target mati) |
| GET | `/api/history?n=100` | baris riwayat terakhir dari `04-Sistem/data/vaultd-history.jsonl` |
| POST | `/api/scan` | pindai ulang, kembalikan jumlah note + durasi |
| GET | `/ws` | WebSocket: snapshot saat connect, lalu dorongan baru tiap angka berubah |

Riwayat ditulis sebagai JSONL (satu baris per perubahan angka), bukan SQLite: cukup untuk tren di GUI, tanpa dependensi native. Baris baru hanya ditambahkan kalau `notes`, `dead_targets`, `dead_refs`, `orphans`, atau `calon` berubah, jadi pindai berkala tiap 60 detik tidak membengkakkan berkas. `VAULTD_RESCAN_S` mengatur jeda pindai berkala (`0` = mati). Ini menggantikan watcher berkas; tambah crate `notify` kalau nanti perlu reaksi dalam hitungan detik.

GUI-nya satu berkas `assets/gui.html` (HTML + CSS + JS polos, tanpa build frontend), ditanam ke dalam biner lewat `include_str!`. Halaman memuat `/api/panel` sekali, lalu memuat ulang tiap ada dorongan dari `/ws`. Panel git memanggil program `git` (bukan crate `git2`) untuk HEAD, 3 commit terakhir, dan jumlah berkas berubah.

## Build (tanpa MSVC, tanpa admin)

Sekali saja, dan setiap kali `src/main.rs` berubah:

```
rust\vaultd\build.cmd
```

Isi skrip itu: `RUSTUP_HOME=D:\tools\rustup`, `CARGO_HOME=D:\tools\cargo`, `PATH` ditambah `D:\tools\winlibs\mingw64\bin` (butuh `dlltool.exe`), lalu `cargo build --release`. Hasil: `D:\tools\target\release\vaultd.exe` (3,4 MB, statis, tanpa DLL tambahan).

Konfigurasi linker ada di `.cargo/config.toml` (host `x86_64-pc-windows-gnu` + winlibs GCC + `crt-static`). Kalau nanti MSVC Build Tools terpasang, cukup ganti host rustup ke `x86_64-pc-windows-msvc`.

## Start

```
rust\vaultd\start-vaultd.cmd
```

Skrip itu menyetel `VAULT_PATH` dan `VAULTD_PORT` (default 8787, hormati env yang sudah ada), menjalankan biner di jendela terpisah, lalu membuka `http://127.0.0.1:8787/api/metrics` di browser.

Manual:

```
D:\tools\target\release\vaultd.exe
set VAULTD_PORT=8790 & D:\tools\target\release\vaultd.exe D:\obsidian\AsistenObsidian
```

Argumen pertama = path vault (default `D:\obsidian\AsistenObsidian`), `--dump` = cetak hasil pindai sebagai JSON lalu keluar.

## Uji paritas

```
python rust\vaultd\parity.py
```

Keluaran terakhir pada vault 693 note: note 693 = 693, link mati 80 target / 80 rujukan = sama, nirlink 21 = 21, `PARITAS: LULUS`.

## vaultctl - bus sesi dari CLI

Port Rust dari `scripts/vault_bus.py`. Menulis berkas yang sama di vault, jadi kedua skrip bisa dipakai bergantian.

```
D:\tools\target\release\vaultctl.exe open --note "tujuan sesi"
D:\tools\target\release\vaultctl.exe read -n 8 [--untuk <profil>] [--json]
D:\tools\target\release\vaultctl.exe claim "03-Referensi/x.md"     # keluar 2 kalau bentrok
D:\tools\target\release\vaultctl.exe release "03-Referensi/x.md" [--paksa]
D:\tools\target\release\vaultctl.exe close --note "hasil" [--skor 80] [--notes 3] [--untuk <profil>]
D:\tools\target\release\vaultctl.exe selftest
```

Vault dipilih dari env `OBSIDIAN_VAULT_PATH` (default `D:\obsidian\AsistenObsidian`) atau `--vault <path>`. Identitas sesi dibaca dari env Hermes (`HERMES_SESSION_PROFILE`, `HERMES_SESSION_ACTOR_NAME`, `HERMES_SESSION_ID`, `HERMES_SESSION_CHAT_NAME`, `HERMES_SESSION_CHAT_TYPE`), sama seperti versi Python.

Aturan yang wajib sama: format baris entri, ambang sesi aktif 6 jam, TTL klaim 6 jam, urutan kunci `bus_klaim.json`, halaman depan `Bus Sesi Agent.md` berisi sesi aktif + klaim + 8 entri terakhir, dan berkas akhir baris CRLF (cmd/Notepad Windows).

## Uji

```
python rust\vaultd\parity.py       # linter: vault_lint.py vs vaultd
python rust\vaultd\parity_bus.py   # bus: vault_bus.py vs vaultctl
python rust\vaultd\probe_tahap4.py # riwayat + pindai berkala + WebSocket di vault sementara
python rust\vaultd\probe_tahap5.py # GUI "/" + /api/panel (skor, bus, kepatuhan, utang, git)
python scripts\vault_tagihan.py --selftest   # format pesan tagihan (tanpa kirim)
python scripts\vaultd_keepalive.py --selftest
```

Semuanya keluar dengan kode 1 kalau ada selisih/kegagalan. Hasil terakhir: linter `PARITAS: LULUS` (693 note, link mati 80 target / 80 rujukan, nirlink 20), bus `PARITAS BUS: LULUS`, tahap 4 `PROBE TAHAP 4: LULUS`, tahap 5 `PROBE TAHAP 5: LULUS`.

## Belum ada (tahap berikutnya)

- skor pengaruh di `vaultctl` (bagian kedua tahap 3 - `vault_impact.py`)
- opsional, kalau perlu: watcher berkas (`notify`) untuk reaksi detik, dan SQLite kalau riwayat JSONL mulai butuh query gabungan

## Hidup sendiri, pengawas, dan tagihan harian

Tiga lapis supaya layanan benar-benar dipakai, bukan cuma ada:

1. **Autostart saat logon.** `install-autostart-vaultd.cmd` memasang task Task Scheduler `vaultd autostart` (pemicu ONLOGON, `/RL LIMITED`); skrip meminta elevasi UAC sendiri, jadi dobel-klik saja. Alternatif tanpa admin: salin `autostart-vaultd.cmd` ke folder Startup (`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\`). Hapus task: `schtasks /Delete /TN "vaultd autostart" /F`. Pemasangan ini **manual** karena proses agent tidak bisa menulis ke folder Startup maupun registry, dan `schtasks.exe` butuh admin.
2. **Pengawas.** `scripts/vaultd_keepalive.py` dipanggil cron Hermes `no_agent` job `76f58c2959f7` tiap 30 menit: kalau `/api/health` tidak menjawab, ia menjalankan `start-vaultd.cmd` lalu menunggu 20 detik. Diam saat sehat (stdout kosong = tidak ada kiriman), jadi tidak ada kebisingan; keluar 1 kalau layanan tetap mati. `--verbose` untuk memaksa cetak status.
3. **Tagihan kepatuhan harian.** `scripts/vault_tagihan.py` (cron `no_agent` job `ceebb3192897`, tiap hari 21:15, kirim ke `discord:1575174326922248344`) menyusun satu pesan dari `GET /api/panel`: status layanan, bus 24 jam per profil, profil yang belum menyapa bus (roster 7 hari dari arsip bus), utang vault, skor pengaruh terakhir, HEAD commit. Kalau layanan mati, angkanya diambil dari `vault_lint.py` langsung dan pesan dibuka dengan peringatan `vaultd MATI`. Skrip tidak mengirim sendiri; kontraknya cuma mencetak pesan (`--json` untuk ringkas data, `--selftest` untuk cek format).

Pakai dari bash:

```
python scripts/vault_tagihan.py            # cetak tagihan
python scripts/vaultd_keepalive.py --verbose
```


## Tampilan GUI

Halaman `/` dirapikan seperti buku besar (ledger), bukan deretan kartu: satu kalimat serif di atas yang menyebut keadaan vault apa adanya, di bawahnya strip angka utama (tabula monospace), lalu dua kolom yang seimbang tingginya. Semua pemisah memakai garis rambut, tidak ada kotak bersudut bulat atau bayangan.

Aturan yang dipakai supaya bisa dibaca tanpa membuka kode: judul seksi memakai kalimat biasa plus satu baris keterangan sumber angka; setiap nilai yang bermasalah membawa kata penanda ("masih ada", "bersih", "biasanya wajar") jadi artinya tetap terbaca dalam tangkapan layar hitam-putih; waktu selalu relatif ("22 detik lalu"); daftar panjang dibatasi 5 sampai 8 baris lalu disebutkan berapa yang disembunyikan; kamus "Arti istilah" di bawah menjelaskan semua kata yang dipakai halaman (vault, note, agent, nirlink, bus sesi, klaim, portal, commit); keadaan kosong menjelaskan sebabnya, bukan menampilkan tanda hubung. Warna mengikuti mode sistem (terang dan gelap), fokus keyboard terlihat, dan halaman menyegarkan sendiri tiap 20 detik kalau WebSocket putus.

## Perawatan vault (fase TIDY)

`scripts/sweep_links.py` menyapu link mati dengan urutan resolusi yang sama seperti aturan skill: nama persis (case-insensitive), `_Portal <stem>`, bentuk ternormalisasi, lalu satu-satunya kandidat berawalan sama (kunci minimal 6 aksara). Dry run sebagai bawaan; `--apply` menulis, `--unwrap` membuka wikilink salah sintaks jadi teks berkode. Perbaikan kurasi tangan (mis. `Nginx Reverse Proxy dan Load Balancer | Nginx Reverse Proxy dan Load Balancing`) ditulis di `04-Sistem/link_map.txt` dengan format `nama lama | nama baru`; entri yang note tujuannya tidak ada dilaporkan dan dilewati. Bagian `|alias`, `#bagian`, dan `^blok` di dalam wikilink dijaga; note hasil generate (`Vault Link Report.md`, `INDEX - Vault.md`) tidak disentuh.

```
python scripts/sweep_links.py            # usul perubahan
python scripts/sweep_links.py --apply    # tulis
python scripts/sweep_links.py --selftest
python scripts/vault_lint.py --report --index   # sesudah sapu, angka harus turun
```

Hasil run 13 Des 2026: link mati 80 -> 66 target (11 perbaikan nama, sisanya target yang memang belum ditulis dan sengaja dibiarkan), nirlink 20 -> 17 lewat portal `06-Memory/_Portal Memory.md`; paritas Rust tetap LULUS (694 note, 66/66, 17 nirlink).

## Start / stop

```
rust\vaultd\start-vaultd.cmd   # hentikan instance lama, jalankan baru, tunggu /api/health, buka browser
rust\vaultd\stop-vaultd.cmd    # taskkill vaultd.exe
```

Keluaran layanan masuk ke `%LOCALAPPDATA%\vaultd\vaultd.log`; kalau `/api/health` tidak menjawab dalam 20 detik, skrip mencetak isi log itu. Catatan: saat dipanggil dari bash/MSYS, jalankan lewat `powershell -Command "& '<path>\start-vaultd.cmd'"`, bukan `cmd /c` dengan path garis miring depan.