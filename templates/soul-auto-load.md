# Template - aktifkan vaultkeeper tiap sesi lewat SOUL.md

Hermes tidak punya opsi "selalu muat skill"; skill dimuat on-demand. Yang memicunya adalah blok pendek di `SOUL.md`, karena file itu ikut masuk system prompt tiap sesi. Tanpa blok ini, bot hanya memuat `vaultkeeper` kalau kebetulan memutuskan perlu.

## Cara pakai

1. Buka `SOUL.md` profil: `~/AppData/Local/hermes/SOUL.md` (profil default) atau `~/AppData/Local/hermes/profiles/<nama>/SOUL.md`. Kalau belum ada, buat file itu.
2. Tempel blok di bawah apa adanya, ganti `<VAULT>` dan `<channel-id>`. Satu blok per profil, jangan digabung ke aturan lain.
3. Buktikan di sesi baru (sesi yang sudah jalan tetap pakai prompt lama): minta bot menyentuh vault, lalu cek `skill_view(name='vaultkeeper')` terpanggil dan ada entri baru di `04-Sistem/Bus Sesi Agent.md`.

## Blok siap tempel

```markdown
## Vault Obsidian (otomatis, tiap sesi)

Sesi yang menyentuh vault `<VAULT>` atau memory kerja agent: load skill `vaultkeeper` DULU (`skill_view(name='vaultkeeper')`), ikuti 6 fasenya sebelum menulis note apa pun. Awal sesi: `python <skills>/note-taking/vaultkeeper/scripts/vault_bus.py --open --note "<tujuan>"`, lalu baca `04-Sistem/Bus Sesi Agent.md` (sesi lain yang jalan, klaim note). Sebelum menyunting note pakai `--claim <path>` (kode keluar 2 = note dipegang sesi lain, jangan lanjut); serah-terima kerja ke bot lain pakai `--untuk <profil>`. Sesudah sesi vault apa pun, termasuk yang cuma membaca: `python <skills>/note-taking/vaultkeeper/scripts/vault_impact.py --send` supaya skor terkirim ke `discord:<channel-id>`. Dilarang `git clean -f` di vault.
```

## Yang dijanjikan blok ini

| Fase | Efeknya |
|------|---------|
| ORIENT | baca INDEX + bus, tulis kehadiran sesi (`--open`), lihat sesi/klaim lain |
| THINK | keputusan yang mengubah arah jadi note `Keputusan - <Topik>.md` |
| WRITE | note ikut konvensi (blockquote, `## Terkait` >= 3, `Tags:`, tanpa em dash di nama file) |
| RECAP | rekap masuk tempat yang sudah ditentukan, bukan gaya baru |
| TIDY | `vault_lint.py --report --index` dijalankan, link mati/nirlink dibereskan |
| LAPOR | `vault_impact.py --send` jalan sekali di akhir sesi, skor + entri bus |

## Kalau blok tidak berefek

- Skill belum terpasang di profil itu: `hermes --profile <nama> skills list`, harus tampil `enabled`.
- `SOUL.md` tidak terbaca: cek ada di root folder profil, bukan di subfolder.
- Sesi lama: perubahan `SOUL.md` hanya berlaku untuk sesi yang dibuka sesudah suntingan.
- Pemicu terlalu sempit: kalau bot itu memang tidak pernah menyentuh vault, lebarkan kalimat pemicunya di `SOUL.md`, jangan tambah skill kedua.