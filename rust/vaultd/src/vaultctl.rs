//! vaultctl - CLI bus sesi lintas agent (port Rust dari scripts/vault_bus.py).
//!
//! Format berkas dan aturan batas waktu wajib sama dengan vault_bus.py, karena
//! kedua skrip menulis ke berkas yang sama di vault. Uji paritas: parity_bus.py.
//!
//!     vaultctl open --note "tujuan sesi"
//!     vaultctl read [-n 8] [--untuk <profil>] [--json]
//!     vaultctl claim "03-Referensi/x.md"      # keluar 2 kalau bentrok
//!     vaultctl release "03-Referensi/x.md" [--paksa]
//!     vaultctl close --note "hasil" [--skor 80] [--notes 3]
//!     vaultctl selftest
use std::collections::BTreeMap;
use std::env;
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::exit;

use chrono::{Duration, Local, NaiveDateTime};
use serde_json::{json, Map, Value};

const TAIL: usize = 8;
const AKTIF_JAM: i64 = 6;
const TTL_KLAIM_JAM: i64 = 6;

const TEMPLATE: &str = "# Bus Sesi Agent\r
\r
> Log lintas agent dan lintas chat: tiap sesi menulis satu baris (status buka saat mulai, tutup berisi hasil saat selesai), sesi atau bot lain membacanya supaya kerja nyambung. Satu bot dengan banyak chat jalan bersamaan tetap saling lihat lewat file ini. Arsip bulanan: `04-Sistem/data/bus-sesi-agent - YYYY-MM.md`.\r
\r
## Sesi aktif (buka, maks {aktif_jam} jam terakhir)\r
\r
{aktif}\r
\r
## Klaim note (sedang digarap sesi lain)\r
\r
{klaim}\r
\r
## {jumlah} entri terakhir\r
\r
{isi}\r
\r
## Cara pakai\r
\r
- Awal sesi: `--open --note \"<tujuan>\"`, lalu baca blok di atas (fase ORIENT skill `vaultkeeper`).\r
- Sebelum menyunting note: `--claim \"<path note>\"`. Kode keluar 2 = sesi lain sedang pegang note itu; jangan lanjut tanpa sepakat.\r
- Akhir sesi: `--close` (otomatis oleh `scripts/vault_impact.py` di fase LAPOR, sekaligus melepas klaim sesi ini).\r
- Serah-terima ke bot lain: `--close --note \"<kelanjutannya>\" --untuk <profil>`.\r
- Arsip bulanan jangan diedit tangan; semua entri lewat skrip.\r
\r
## Terkait\r
\r
- [[Peta Vault dan Konvensi Penulisan]] - konvensi folder, nama file, dan cara nulis\r
- [[INDEX - Vault]] - orientasi satu layar\r
- [[Keputusan - Bus Sesi Lintas Agent]] - alasan dan opsi di balik bus ini\r
- [[vaultkeeper]] - skill yang memakai bus ini\r
\r
Tags: #sistem #bus #agent\r
";

fn vault() -> PathBuf {
    env::var("OBSIDIAN_VAULT_PATH")
        .unwrap_or_else(|_| "D:/obsidian/AsistenObsidian".into())
        .into()
}
fn bus_path(v: &Path) -> PathBuf {
    v.join("04-Sistem").join("Bus Sesi Agent.md")
}
fn data_dir(v: &Path) -> PathBuf {
    v.join("04-Sistem").join("data")
}
fn klaim_path(v: &Path) -> PathBuf {
    v.join("04-Sistem").join("bus_klaim.json")
}

struct Ident {
    profil: String,
    aktor: String,
    sesi: String,
    chat: String,
}

fn lingkungan() -> Ident {
    let envv = |k: &str| env::var(k).unwrap_or_default();
    let e1 = envv("HERMES_SESSION_PROFILE");
    let profil = if !e1.is_empty() {
        e1
    } else {
        let e2 = envv("HERMES_PROFILE");
        if !e2.is_empty() {
            e2
        } else {
            "default".into()
        }
    };
    let a1 = envv("HERMES_SESSION_ACTOR_NAME");
    let aktor = if !a1.is_empty() {
        a1
    } else {
        envv("HERMES_SESSION_USER_NAME")
    };
    let sid = envv("HERMES_SESSION_ID");
    let sesi: String = sid
        .chars()
        .rev()
        .take(8)
        .collect::<Vec<_>>()
        .into_iter()
        .rev()
        .collect();
    let chat_raw = envv("HERMES_SESSION_CHAT_NAME");
    let ctipe = envv("HERMES_SESSION_CHAT_TYPE");
    let mut label = chat_raw
        .split('/')
        .last()
        .unwrap_or("")
        .trim()
        .to_string();
    if !ctipe.is_empty() && !label.is_empty() {
        label = format!("{ctipe} {label}");
    }
    let chat: String = label.chars().take(34).collect();
    Ident {
        profil,
        aktor,
        sesi,
        chat,
    }
}

#[allow(clippy::too_many_arguments)]
fn baris(note: &str, untuk: &str, skor: Option<i64>, notes: i64, status: &str, ik: &Ident) -> String {
    let mut s = format!(
        "- {} · {}",
        Local::now().format("%d %b %H:%M"),
        ik.profil
    );
    if !ik.aktor.is_empty() {
        s += &format!(" ({})", ik.aktor);
    }
    if !ik.sesi.is_empty() {
        s += &format!(" · sesi {}", ik.sesi);
    }
    if !ik.chat.is_empty() {
        s += &format!(" · {}", ik.chat);
    }
    if !status.is_empty() {
        s += &format!(" · status {status}");
    }
    if let Some(k) = skor {
        s += &format!(" · skor {k}%");
    }
    if notes != 0 {
        s += &format!(" · {notes} note");
    }
    s += &format!(" · {note}");
    if !untuk.is_empty() {
        s += &format!(" · untuk: {untuk}");
    }
    s
}

fn entri(v: &Path) -> Vec<String> {
    let dir = data_dir(v);
    let mut files: Vec<PathBuf> = match fs::read_dir(&dir) {
        Ok(rd) => rd
            .filter_map(|e| e.ok())
            .map(|e| e.path())
            .filter(|p| {
                let n = p.file_name().unwrap_or_default().to_string_lossy().to_string();
                n.starts_with("bus-sesi-agent - ") && n.ends_with(".md")
            })
            .collect(),
        Err(_) => return Vec::new(),
    };
    files.sort();
    let mut out = Vec::new();
    for f in files {
        if let Ok(txt) = fs::read_to_string(&f) {
            for l in txt.lines() {
                if l.starts_with("- ") {
                    out.push(l.trim_end_matches(['\r', '\n']).to_string());
                }
            }
        }
    }
    out
}

fn kapan(line: &str) -> Option<NaiveDateTime> {
    let head = line.split('·').next()?.replace('-', "");
    let head = head.trim();
    let tahun = Local::now().format("%Y").to_string();
    NaiveDateTime::parse_from_str(&format!("{head} {tahun}"), "%d %b %H:%M %Y").ok()
}

fn sesi_aktif(v: &Path) -> Vec<String> {
    let mut akhir: BTreeMap<String, String> = BTreeMap::new();
    for l in entri(v) {
        let mut it = l.splitn(2, "sesi ");
        if it.next().is_none() {
            continue;
        }
        if let Some(rest) = it.next() {
            let key: String = rest.chars().take(8).collect();
            akhir.insert(key, l.clone());
        }
    }
    let batas = Local::now().naive_local() - Duration::hours(AKTIF_JAM);
    let mut aktif: Vec<String> = akhir
        .into_values()
        .filter(|l| {
            l.contains("status buka") && kapan(l).map(|k| k >= batas).unwrap_or(true)
        })
        .collect();
    aktif.sort();
    aktif
}

fn baca_klaim(v: &Path) -> Map<String, Value> {
    fs::read_to_string(klaim_path(v))
        .ok()
        .and_then(|t| serde_json::from_str::<Value>(&t).ok())
        .and_then(|j| j.as_object().cloned())
        .unwrap_or_default()
}

fn simpan_klaim(v: &Path, d: &Map<String, Value>) {
    let f = klaim_path(v);
    if let Some(p) = f.parent() {
        let _ = fs::create_dir_all(p);
    }
    let pretty = serde_json::ser::PrettyFormatter::with_indent(b" ");
    let mut buf = Vec::new();
    let mut ser = serde_json::Serializer::with_formatter(&mut buf, pretty);
    if serde::Serialize::serialize(d, &mut ser).is_ok() {
        let _ = fs::write(&f, buf);
    }
}

fn klaim_aktif(v: &Path) -> Map<String, Value> {
    let batas = Local::now().naive_local() - Duration::hours(TTL_KLAIM_JAM);
    let mut hidup = Map::new();
    for (p, val) in baca_klaim(v) {
        // ts tak terbaca = dianggap masih hidup (sama seperti python: except -> hidup)
        let ts_ok = val
            .get("ts")
            .and_then(|t| t.as_str())
            .and_then(|t| NaiveDateTime::parse_from_str(t, "%Y-%m-%dT%H:%M:%S").ok())
            .map(|t| t >= batas)
            .unwrap_or(true);
        if ts_ok {
            hidup.insert(p, val);
        }
    }
    hidup
}

fn daftar_klaim(v: &Path) -> String {
    let kl = klaim_aktif(v);
    if kl.is_empty() {
        return "- tidak ada".into();
    }
    kl.iter()
        .map(|(p, val)| {
            format!(
                "- {} / sesi {} · {}",
                val.get("profil").and_then(|x| x.as_str()).unwrap_or("?"),
                val.get("sesi").and_then(|x| x.as_str()).unwrap_or("?"),
                p
            )
        })
        .collect::<Vec<_>>()
        .join("\r\n")
}

fn segarkan_depan(v: &Path) {
    let aktif = sesi_aktif(v);
    let semua = entri(v);
    let isi: Vec<String> = semua
        .iter()
        .skip(semua.len().saturating_sub(TAIL))
        .cloned()
        .collect();
    let teks = TEMPLATE
        .replace("{aktif_jam}", &AKTIF_JAM.to_string())
        .replace(
            "{aktif}",
            &if aktif.is_empty() {
                "- tidak ada sesi lain berjalan".to_string()
            } else {
                aktif.join("\r\n")
            },
        )
        .replace("{klaim}", &daftar_klaim(v))
        .replace("{jumlah}", &isi.len().to_string())
        .replace(
            "{isi}",
            &if isi.is_empty() {
                "- belum ada sesi tercatat".to_string()
            } else {
                isi.join("\r\n")
            },
        );
    let b = bus_path(v);
    if let Some(p) = b.parent() {
        let _ = fs::create_dir_all(p);
    }
    let _ = fs::write(&b, teks);
}

fn tulis(v: &Path, note: &str, untuk: &str, skor: Option<i64>, notes: i64, status: &str) -> String {
    let aku = lingkungan();
    let dir = data_dir(v);
    let _ = fs::create_dir_all(&dir);
    let f = dir.join(format!("bus-sesi-agent - {}.md", Local::now().format("%Y-%m")));
    if !f.exists() {
        let isi = format!(
            "# Bus Sesi Agent - {}\r\n\r\n> Arsip entri bus sesi lintas agent dan lintas chat bulan ini. Ditulis otomatis oleh `scripts/vault_bus.py` dan `scripts/vault_impact.py`.\r\n\r\n",
            Local::now().format("%Y-%m")
        );
        let _ = fs::write(&f, isi);
    }
    let line = baris(note, untuk, skor, notes, status, &aku);
    if let Ok(mut fh) = fs::OpenOptions::new().append(true).create(true).open(&f) {
        let _ = write!(fh, "{line}\r\n");
    }
    if status == "tutup" && !aku.sesi.is_empty() {
        let lama = baca_klaim(v);
        let mut sisa = Map::new();
        for (p, val) in lama {
            if val.get("sesi").and_then(|s| s.as_str()) != Some(aku.sesi.as_str()) {
                sisa.insert(p, val);
            }
        }
        let beda = sisa.len() != baca_klaim(v).len();
        if beda {
            simpan_klaim(v, &sisa);
        }
    }
    segarkan_depan(v);
    line
}

fn klaim(v: &Path, path: &str) -> i32 {
    let aku = lingkungan();
    let mut k = klaim_aktif(v);
    if let Some(punya) = k.get(path) {
        if punya.get("sesi").and_then(|s| s.as_str()) != Some(aku.sesi.as_str()) {
            println!("KLAIM BENTROK: {path}");
            println!(
                "  dipegang {} sesi {} sejak {}",
                punya.get("profil").and_then(|s| s.as_str()).unwrap_or("?"),
                punya.get("sesi").and_then(|s| s.as_str()).unwrap_or("?"),
                punya.get("ts").and_then(|s| s.as_str()).unwrap_or("?")
            );
            println!("  jangan sunting note itu; pilih note lain atau sepakati dulu lewat bus.");
            return 2;
        }
    }
    k.insert(
        path.to_string(),
        json!({
            "profil": aku.profil,
            "sesi": aku.sesi,
            "ts": Local::now().format("%Y-%m-%dT%H:%M:%S").to_string(),
        }),
    );
    simpan_klaim(v, &k);
    segarkan_depan(v);
    println!(
        "klaim: {path} oleh {} sesi {}",
        aku.profil,
        if aku.sesi.is_empty() { "-" } else { &aku.sesi }
    );
    0
}

fn lepas(v: &Path, path: &str, paksa: bool) -> i32 {
    let aku = lingkungan();
    let mut k = baca_klaim(v);
    if let Some(punya) = k.get(path) {
        if !paksa && punya.get("sesi").and_then(|s| s.as_str()) != Some(aku.sesi.as_str()) {
            println!(
                "klaim itu milik {} sesi {} - pakai --paksa kalau memang sudah selesai",
                punya.get("profil").and_then(|s| s.as_str()).unwrap_or("?"),
                punya.get("sesi").and_then(|s| s.as_str()).unwrap_or("?")
            );
            return 2;
        }
    }
    k.remove(path);
    simpan_klaim(v, &k);
    segarkan_depan(v);
    println!("lepas: {path}");
    0
}

fn baca(v: &Path, n: usize, untuk: Option<&str>, json_out: bool) {
    let items = entri(v);
    let aktif = sesi_aktif(v);
    let ekor: Vec<String> = items
        .iter()
        .skip(items.len().saturating_sub(n))
        .cloned()
        .collect();
    let khusus: Vec<String> = match untuk {
        Some(u) => {
            let pola = format!("untuk: {}", u.to_lowercase());
            items
                .iter()
                .filter(|l| l.to_lowercase().contains(&pola))
                .cloned()
                .collect()
        }
        None => Vec::new(),
    };
    if json_out {
        let out = json!({
            "aktif": aktif,
            "klaim": Value::Object(klaim_aktif(v)),
            "ekor": ekor,
            "untuk": khusus,
        });
        let pretty = serde_json::ser::PrettyFormatter::with_indent(b" ");
        let mut buf = Vec::new();
        let mut ser = serde_json::Serializer::with_formatter(&mut buf, pretty);
        if serde::Serialize::serialize(&out, &mut ser).is_ok() {
            println!("{}", String::from_utf8_lossy(&buf));
        }
        return;
    }
    println!("# Bus sesi ({} entri total)", items.len());
    println!();
    println!("## Sesi aktif ({})", aktif.len());
    println!(
        "{}",
        if aktif.is_empty() {
            "- tidak ada sesi lain berjalan".to_string()
        } else {
            aktif.join("\r\n")
        }
    );
    println!("## Klaim note");
    println!("{}", daftar_klaim(v));
    println!();
    println!("## {} entri terakhir", ekor.len());
    println!(
        "{}",
        if ekor.is_empty() {
            "- belum ada sesi tercatat".to_string()
        } else {
            ekor.join("\r\n")
        }
    );
    if let Some(u) = untuk {
        println!();
        println!("## Untuk {u} ({})", khusus.len());
        println!(
            "{}",
            if khusus.is_empty() {
                "- tidak ada".to_string()
            } else {
                khusus.join("\r\n")
            }
        );
    }
}

fn selftest() -> i32 {
    let ik = Ident {
        profil: "tester".into(),
        aktor: "unit".into(),
        sesi: "5b0638b0".into(),
        chat: "thread #minju-chat".into(),
    };
    // Bagian setelah "·" pertama wajib identik dengan vault_bus.py (tanggal ikut jam berjalan).
    let rest = |s: &str| s.split_once('·').map(|x| x.1.to_string()).unwrap_or_default();
    let got = baris("uji", "eko", Some(42), 3, "tutup", &ik);
    assert_eq!(
        rest(&got),
        " tester (unit) · sesi 5b0638b0 · thread #minju-chat · status tutup · skor 42% · 3 note · uji · untuk: eko",
        "format baris beda: {got}"
    );
    let ik2 = Ident {
        profil: "p".into(),
        aktor: String::new(),
        sesi: String::new(),
        chat: String::new(),
    };
    let polos = baris("x", "", None, 0, "", &ik2);
    assert_eq!(rest(&polos), " p · x", "baris polos beda: {polos}");
    assert_eq!(
        kapan("- 28 Nov 10:00 · p · x").map(|k| k.format("%m").to_string()),
        Some("11".to_string()),
        "parse tanggal beda"
    );
    assert!(!lingkungan().profil.is_empty());
    println!("selftest lulus");
    0
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.is_empty() {
        println!("pakai: vaultctl open|close|read|claim|release|selftest [opsi]");
        exit(1);
    }
    let get = |k: &str| -> Option<String> {
        args.iter().position(|a| a == k).and_then(|i| args.get(i + 1).cloned())
    };
    let flag = |k: &str| args.iter().any(|a| a == k);
    let mut v = vault();
    if let Some(p) = get("--vault") {
        v = p.into();
    }
    let note = get("--note").unwrap_or_default();
    let untuk = get("--untuk").unwrap_or_default();
    let skor = get("--skor").and_then(|s| s.parse::<i64>().ok());
    let notes = get("--notes").and_then(|s| s.parse::<i64>().ok()).unwrap_or(0);
    let pos: Vec<String> = {
        let value_flags = ["--note", "--untuk", "--skor", "--notes", "--vault", "-n"];
        let mut p = Vec::new();
        let mut i = 0;
        while i < args.len() {
            if value_flags.contains(&args[i].as_str()) {
                i += 2;
                continue;
            }
            if args[i].starts_with('-') {
                i += 1;
                continue;
            }
            p.push(args[i].clone());
            i += 1;
        }
        p
    };
    let perintah = pos.first().cloned().unwrap_or_default();
    let code = match perintah.as_str() {
        "selftest" => selftest(),
        "claim" => match pos.get(1) {
            Some(p) => klaim(&v, p),
            None => {
                println!("claim butuh path note");
                1
            }
        },
        "release" => match pos.get(1) {
            Some(p) => lepas(&v, p, flag("--paksa")),
            None => {
                println!("release butuh path note");
                1
            }
        },
        "open" | "close" => {
            let pesan = if note.is_empty() {
                if perintah == "open" {
                    "sesi dibuka".to_string()
                } else {
                    "sesi ditutup".to_string()
                }
            } else {
                note.clone()
            };
            let st = if perintah == "open" { "buka" } else { "tutup" };
            println!("bus: {}", tulis(&v, &pesan, &untuk, skor, notes, st));
            0
        }
        "write" => {
            let pesan = if note.is_empty() {
                "sesi tanpa catatan".to_string()
            } else {
                note.clone()
            };
            let st = if skor.is_some() { "tutup" } else { "" };
            println!("bus: {}", tulis(&v, &pesan, &untuk, skor, notes, st));
            0
        }
        "read" | "" => {
            let n = get("-n").and_then(|s| s.parse::<usize>().ok()).unwrap_or(TAIL);
            baca(&v, n, if untuk.is_empty() { None } else { Some(&untuk) }, flag("--json"));
            0
        }
        lain => {
            println!("perintah tidak dikenal: {lain}");
            1
        }
    };
    exit(code);
}
