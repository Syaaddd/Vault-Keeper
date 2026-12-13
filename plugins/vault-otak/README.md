# vault-otak

Simpan otak: tiap giliran chat yang layak dicatat masuk ke vault, tanpa agent harus
ingin.

## Yang disimpan

Berkas `06-Memory/<Folder agent>/Otak - kotak masuk YYYY-MM.md`, selalu di blok
`## Terkait` di urutan paling bawah. Satu blok per giliran:

```
## 13 Dec 2026 21:04 · discord · <h:a1b2c3d4e5f6>

**Tanya:** ...

**Jawab:** ... [dipotong]
```

Id `h:` = sidik (tanya + jawab), jadi pengulangan tidak menambah blok baru.
Isi disunting dulu: pola mirip `sk-...`, `ghp_...`, token/bearer, kunci privat
diganti `[rahasia disunting]` dan dihitung kalau ada yang disunting. Teks dipotong
serta (700 karakter pertanyaan, 1800 jawaban) dengan penanda `…[dipotong]`.

Diabaikan: giliran pendek (< 12 tanya / < 40 jawab), sapaan, dan kalau isinya
membaca seperti kredensial milik orang lain.

## Folder agent

- `PROFIL_FOLDER` dipakai: `default` → `MINJU`, `research---bagas` → `Bagas`,
  `jobs-hunter---agus` → `Agus`, `developer-wahyu` → `Wahyu`,
  `remotion-content-creator-budi` → `Budi`.
- Profil tak dikenal: ambil kata terakhir dari nama profil, huruf awal besar.
- Tidak ada korelasi ke chat yang dipakai agent itu kalau profilnya ditulis ala
  `minju-chat`: folder tetap memakai profil, bukan nama chat. Ini bedakan antar bot,
  bukan antar percakapan di satu bot.

## Coba jalan

1. Tambah `vault-otak` ke `plugins.enabled` di config.yaml profil yang diinginkan.
2. Uji tanpa gateway (jangan menulis ke vault prod):

```
cd <plugins>/vault-otak && HERMES_SESSION_PROFILE=default \
  OBSIDIAN_VAULT_PATH="<vault>" python -c "from __init__ import simpan; print(simpan('Tes pertanyaan otak', 'Jawaban yang cukup panjang dan jelas supaya lolos filter penapisan.'))"
```

3. Akan muncul `06-Memory/MINJU/Otak - kotak masuk 2026-12.md`. Catat `h:` kalau
   ditimpa (jangan menimpa), buang blok uji, lalu ubah atau buang berkas tersebut.

## Batas

- Berhasil = blok di kotak masuk. Agak perlu saat "isap" jadi note nyata: buang
  blok yang sudah dipakai, atau taruh di `06-Memory/.../Otak - ... .md` yang sama
  dan sambungkan dari `## Terkait` portal memori.
- Kotak masuk menumpuk; masuk akal dikosongkan tiap bulan, misal mulai January 2027.
- Hook ini tidak menyentuh `vault_bus` (tanpa klaim) dan tidak memanggil
  `vault_impact`, jadi tidak memengaruhi skor pengaruh.
