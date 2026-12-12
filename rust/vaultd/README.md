# vaultd - layanan monitoring vault (Rust)

Satu biner yang hidup terus, membaca vault `D:\obsidian\AsistenObsidian`, menyimpan hasil pindai di memori, dan menyajikan JSON untuk GUI/website monitoring. Tahap 1-2 selesai: pemindaian + paritas aturan linter dengan `vault_lint.py` sudah lulus.

## Cara kerja

1. Saat start, `vaultd` memindai seluruh vault sekali (berkas `.md`, lewati `.obsidian`, `.git`, `.trash`, `cache`, `apikeys`).
2. Hasilnya disimpan di memori: jumlah note, link mati per target + jumlah rujukan, yatim, daftar calon note baru.
3. HTTP melayani JSON dari memori, jadi permintaan berikutnya milidetik (bukan pindai ulang).
4. `POST /api/scan` memaksa pindai ulang (dipakai setelah menulis note, atau nanti oleh watcher berkas di tahap 4).

Aturan link mati sengaja identik dengan `vault_lint.py`: alias dan `#bagian` dibuang, target dicocokkan per basename huruf kecil, blok kode fenced (` ``` ` dan `~~~`) serta inline code diabaikan, nama berkas non-markdown dianggap target hidup. `parity.py` membandingkan kedua implementasi dan keluar dengan kode 1 kalau ada selisih.

## Endpoint

| Metode | Path | Isi |
|--------|------|-----|
| GET | `/api/health` | status, path vault, uptime, waktu pindai, jumlah note |
| GET | `/api/metrics` | ringkasan + daftar `calon` dan `dead` (semua target mati) |
| POST | `/api/scan` | pindai ulang, kembalikan jumlah note + durasi |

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

Keluaran terakhir pada vault 693 note: note 693 = 693, link mati 80 target / 80 rujukan = sama, yatim 21 = 21, `PARITAS: LULUS`.

## Belum ada (tahap berikutnya)

- `vaultctl` untuk bus sesi + skor pengaruh (tahap 3)
- SQLite riwayat + watcher berkas + WebSocket (tahap 4)
- web GUI 5 panel di `/` (tahap 5)
- autostart Task Scheduler + tagihan kepatuhan ke Discord (tahap 6)