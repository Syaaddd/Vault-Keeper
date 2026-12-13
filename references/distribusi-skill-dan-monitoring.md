# Distribusi skill antar bot + monitoring

## When to Use

- memasang atau menyalin skill ini ke profil bot lain, atau memeriksa apakah semua salinan masih sama versinya;
- bot lain kelihatan tidak memakai skill ini padahal sudah terpasang;
- menyiapkan atau mengubah laporan otomatis (skor pengaruh, cek kesehatan) yang dikirim ke channel Discord;
- membaca tren laporan untuk memutuskan perbaikan vault berikutnya.

Dipakai saat memasang atau memverifikasi skill ini (atau skill lain) di banyak profil bot Hermes, dan saat mengirim laporan otomatis ke Discord.

## 1. Empat salinan wajib sama

1. kanonik `~/AppData/Local/hermes/skills/<kategori>/<skill>/`.
2. `profiles/<nama>/skills/<kategori>/<skill>/` untuk tiap profil aktif. Salin ULANG seluruh folder (`shutil.rmtree` lalu `shutil.copytree`), jangan menambal satu berkas.
3. mirror di vault `05-Skills/<kategori>/<skill>.md` = satu baris versi + badan `SKILL.md` (bagian setelah frontmatter).
4. repo GitHub: clone ke scratch, salin `SKILL.md` + `references/` `templates/` `scripts/`, commit, push, buktikan lewat `gh api repos/<owner>/<repo>/git/trees/main?recursive=1`.

Profil yang berstatus pending-delete tetap ikut disalin kalau murah, tapi jangan dijadikan target verifikasi.

## 2. Auto-load tiap sesi

Hermes tidak punya opsi "always load skill"; skill selalu on-demand. Yang membuatnya termuat tiap sesi adalah blok pendek di `SOUL.md` tiap profil, misalnya:

Blok siap tempel + cara pakai + pemeriksaan kalau tidak berefek: `templates/soul-auto-load.md`.

```markdown
## Vault Obsidian (otomatis, tiap sesi)

Sesi yang menyentuh vault `D:/obsidian/AsistenObsidian` atau memory kerja agent: load skill `vaultkeeper` DULU (`skill_view(name='vaultkeeper')`), ikuti 6 fasenya sebelum menulis note apa pun. Awal sesi: `python <skills>/note-taking/vaultkeeper/scripts/vault_bus.py --open --note "<tujuan>"`, lalu baca `04-Sistem/Bus Sesi Agent.md`; sebelum menyunting note pakai `--claim <path>` (kode keluar 2 = note dipegang sesi lain, jangan lanjut). Sesudah sesi vault apa pun (termasuk yang cuma membaca), jalankan skor pengaruh: `python <skills>/note-taking/vaultkeeper/scripts/vault_impact.py --send`. Serah-terima kerja ke bot lain pakai `--untuk <profil>`. Dilarang `git clean -f` di vault.
```

SOUL.md memang ikut masuk system prompt: `grep <string-khas> profiles/<nama>/sessions/request_dump_*.json` mengembalikan hit pada sesi yang dibuka setelah suntingan (sesi yang masih berjalan tetap pakai prompt lama, jadi perubahan baru terasa di sesi berikutnya).

Skill yang dimuat bot lain tidak selalu menyentuh vault: kerja plugin/research memang tidak memicu fase vault. Kalau user mengharapkan bot itu ikut mencatat ke vault, lebarkan pemicunya di `SOUL.md`, jangan menambah skill kedua.

### Path di blok SOUL wajib menunjuk folder profil itu sendiri

Blok di atas memakai placeholder `<skills>` dan `scripts/` supaya ringkas. Kalau ditempel apa adanya, perintahnya gagal: `<skills>` literal tidak dikenali shell, dan `scripts/vault_bus.py` relatif cuma jalan kalau kebetulan direktori kerja pas. Ganti keduanya jadi path absolut folder skills profil itu, contoh `python "C:/Users/<user>/AppData/Local/hermes/profiles/<nama>/skills/note-taking/vaultkeeper/scripts/vault_bus.py" --open --note "<tujuan>"`.

Jebakan yang lebih senyap: profil yang pernah diganti nama masih menyimpan nama lama di dalam blok SOUL, jadi path-nya menunjuk folder yang tidak ada. Bot tetap menjawab di chat, tapi bus tidak pernah terisi dan skor pengaruh tidak pernah terkirim, sehingga kelihatan seperti "bot tidak pakai skill ini padahal sedang jalan". Uji dengan menjalankan perintahnya apa adanya, bukan dengan melihat ada-tidaknya berkas: `python "<path>" --read` harus keluar kode 0. Ulangi uji yang sama untuk tiap profil sesudah rename atau pindah salinan skill.

## 3. Buktikan bot benar memakai skill

Jangan percaya klaim bot. Tiga bukti, dipakai berurutan:

1. `hermes --profile <nama> skills list` -> skill tampil `enabled`.
2. One-shot: `hermes --profile <nama> -z "<tugas ringan yang memicu skill>"` -> jawabannya mengikuti fase skill.
3. Efek samping terukur: cari nama skill di `profiles/<nama>/logs/agent.log`, dan pastikan mtime berkas state (`04-Sistem/vault_impact_state.json`) berubah sesudah sesi bot itu - itu bukti skrip benar dijalankan bot, bukan oleh sesi lain.

`skill_view completed (…, N chars)` di agent.log tidak mencetak nama skill; pakai panjang isi atau bukti (3), bukan log saja. `hermes send --to bot-chat:<profil>` bukan platform terdaftar (balasannya `Unknown or unregistered plugin platform: bot-chat`): untuk menyentuh bot lain, pakai bus vault (`--untuk <profil>`) atau one-shot `-z`, jangan mengarang nama platform.

## 3b. Buktikan bus bekerja antar sesi dan antar chat

Bus itu file di vault; sesi tidak akan saling lihat kalau salah satu tidak menjalankan perintahnya. Uji dua lapis, jangan puas dengan "skrip jalan":

1. **Simulasi sesi paralel** - pakai `subprocess` dengan env tiruan untuk memalsukan sesi lain, tanpa membuka chat kedua:

```python
envA = dict(os.environ, HERMES_SESSION_PROFILE="default", HERMES_SESSION_ID="20261128_200000_aaaa1111",
            HERMES_SESSION_CHAT_NAME="<server> / #channel / chat A", HERMES_SESSION_CHAT_TYPE="thread")
subprocess.run([sys.executable, BUS, "--open", "--note", "mengerjakan note X"], env=envA)
subprocess.run([sys.executable, BUS, "--claim", "03-Referensi/X.md"], env=envA)
```

Lalu periksa dengan identitas berbeda: `--read` harus menampilkan baris sesi A di blok "Sesi aktif" dan klaimnya, `--claim` pada note yang sama harus keluar kode 2, dan `--close` sesi A harus membuat klaimnya hilang sendiri. Sesi kedua yang tidak melihat apa pun = id sesi/chat tidak terbaca dari env (cek `HERMES_SESSION_ID`, `HERMES_SESSION_CHAT_NAME` benar-benar terisi).

2. **Probe bot nyata** - jalankan sesi bot lain sekali pakai, minta ia melaporkan apa yang dilihatnya: `hermes --profile <nama> -z "ORIENT: buka sesi ini di bus, sebutkan sesi aktif dan klaim note, lalu tutup sesuai fase LAPOR"`. Bukti lulus = jawabannya menyebut id sesi dirinya sendiri dan sengaja TIDAK menyentuh note yang diklaim sesi lain. Sesi nyata mengisi id sesi/chat dari env Hermes, jadi probe ini juga yang menguji jalur env, bukan cuma jalur argumen.

Bersihkan sesi tiruan sesudah uji (`--close`, `--release --paksa`) - klaim yang tertinggal dari uji akan memblokir sesi nyata dan bikin bingung saat debug.

## 4. Kirim laporan ke channel Discord

- Cari id channel: `hermes send --list discord` -> baris `<nama> [chat_id]`.
- Kirim dari skrip: `hermes send --to discord:<chat_id> --file -`, teks lewat stdin, cek baris balasan `sent`.
- Cron tanpa LLM: `hermes cron create "0 21 * * *" --name "<nama job>" --script <berkas>.py --no-agent --deliver discord:<chat_id> --timezone Asia/Jakarta`; stdout skrip langsung jadi isi pesan.
- `--script` menerima NAMA berkas saja (relatif ke `~/AppData/Local/hermes/scripts/`), tanpa argumen. Untuk opsi tambahan, buat wrapper kecil di folder scripts yang memanggil skrip asli via `subprocess` dengan flag (`--send-if-stale 24`).
- Jaring pengaman ganda: sesi melapor sendiri di fase LAPOR, cron `--send-if-stale` mengisi kalau tidak ada sesi. Keduanya membaca state yang sama supaya tidak dobel kirim.

## 5. Analisis tren

`04-Sistem/vault_impact_state.json` menyimpan `history` (10 laporan terakhir: ts, skor, note, broken, wajib, junk, big, orphan, anjuran). Bacanya `json.load`, lalu bandingkan antar laporan: butir yang dulu 0 sekarang terisi? `anjuran belum dipenuhi` turun? Skor naik tanpa perbaikan angka vault = laporan kosong, bukan perbaikan. Pesan dipagu ~1900 karakter; rincian yang dipotong selalu bisa diambil dari state JSON.
