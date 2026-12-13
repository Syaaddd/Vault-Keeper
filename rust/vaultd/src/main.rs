// vaultd: layanan monitoring vault AsistenObsidian.
// Tahap 1-2: pindai + paritas linter (parity.py). Tahap 4: riwayat JSONL, pindai berkala, WebSocket.
// Tahap 5: GUI 5 panel di "/" + GET /api/panel (skor, bus, kepatuhan, utang vault, git).
// Endpoint: GET /, GET /api/health, GET /api/metrics, GET /api/history, GET /api/panel, POST /api/scan, GET /ws.
// Aturan link mati disamakan dengan vault_lint.py supaya angka bisa dibandingkan.

use axum::{
    extract::{
        ws::{Message, WebSocket, WebSocketUpgrade},
        Query, State,
    },
    response::IntoResponse,
    routing::{get, post},
    Json, Router,
};
use chrono::{Datelike, Local, NaiveDate};
use once_cell::sync::Lazy;
use regex::Regex;
use serde::Serialize;
use std::{
    collections::{HashMap, HashSet},
    path::{Path, PathBuf},
    sync::{Arc, RwLock},
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};
use tokio::sync::broadcast;
use walkdir::WalkDir;

static WIKILINK: Lazy<Regex> = Lazy::new(|| Regex::new(r"\[\[([^\]\n]+)\]\]").unwrap());
static FENCE: Lazy<Regex> = Lazy::new(|| Regex::new(r"(?m)^\s*(```|~~~)").unwrap());
static INLINE: Lazy<Regex> = Lazy::new(|| Regex::new(r"`[^`\n]*`").unwrap());
static CALON_MIN: usize = 5;

/// Sama dengan strip_boxes() di vault_lint.py: buang blok kode fenced (baris demi baris, ikut ~~~)
/// dan inline code, supaya contoh kode tidak dihitung sebagai link.
fn strip_boxes(text: &str) -> String {
    let mut out: Vec<String> = Vec::new();
    let mut in_fence = false;
    for ln in text.split('\n') {
        if FENCE.is_match(ln) {
            in_fence = !in_fence;
            out.push(String::new());
            continue;
        }
        if in_fence {
            out.push(String::new());
        } else {
            out.push(INLINE.replace_all(ln, "").into_owned());
        }
    }
    out.join("\n")
}
// Aturan sama dengan vault_lint.py: folder yang dilewati, berkas hasil generate, dan aset.
const SKIP_DIRS: [&str; 5] = [".obsidian", ".git", ".trash", "cache", "apikeys"];
const GENERATED: [&str; 2] = ["vault link report", "index - vault"];

#[derive(Clone)]
struct App {
    vault: PathBuf,
    started: Instant,
    state: Arc<RwLock<Snapshot>>,
    tx: broadcast::Sender<String>,
}

#[derive(Serialize, Clone, Default)]
struct Snapshot {
    scanned_at: u64,
    scan_ms: u128,
    notes: usize,
    bytes: u64,
    dead_targets: usize,
    dead_refs: usize,
    orphans: usize,
    calon: Vec<DeadTarget>,
    dead: Vec<DeadTarget>,
}

#[derive(Serialize, Clone)]
struct DeadTarget {
    target: String,
    refs: usize,
}

/// Satu baris riwayat. `ponytail:` dipakai berkas JSONL, bukan SQLite - cukup untuk tren dan
/// grafik di GUI, tanpa dependensi native. Ganti ke SQLite kalau sudah butuh query gabungan.
#[derive(Serialize, serde::Deserialize, Clone)]
struct HistoryRow {
    ts: String,
    notes: usize,
    bytes: u64,
    dead_targets: usize,
    dead_refs: usize,
    orphans: usize,
    calon: usize,
    scan_ms: u128,
}

fn history_path(vault: &Path) -> PathBuf {
    vault.join("04-Sistem").join("data").join("vaultd-history.jsonl")
}

fn baris_history(v: &Snapshot) -> HistoryRow {
    HistoryRow {
        ts: Local::now().format("%Y-%m-%d %H:%M:%S").to_string(),
        notes: v.notes,
        bytes: v.bytes,
        dead_targets: v.dead_targets,
        dead_refs: v.dead_refs,
        orphans: v.orphans,
        calon: v.calon.len(),
        scan_ms: v.scan_ms,
    }
}

fn baris_terakhir(vault: &Path) -> Option<HistoryRow> {
    let teks = std::fs::read_to_string(history_path(vault)).ok()?;
    let baris = teks.lines().filter(|l| !l.trim().is_empty()).last()?;
    serde_json::from_str(baris).ok()
}

/// Tambah baris riwayat hanya kalau angka intinya berubah, supaya berkas tidak membengkak
/// oleh pindai berkala yang hasilnya sama. `true` = ada baris baru (layak disiarkan).
fn catat_history(vault: &Path, v: &Snapshot) -> bool {
    let baru = baris_history(v);
    if let Some(lama) = baris_terakhir(vault) {
        if lama.notes == baru.notes
            && lama.dead_targets == baru.dead_targets
            && lama.dead_refs == baru.dead_refs
            && lama.orphans == baru.orphans
            && lama.calon == baru.calon
        {
            return false;
        }
    }
    let p = history_path(vault);
    if let Some(dir) = p.parent() {
        let _ = std::fs::create_dir_all(dir);
    }
    if let Ok(mut fh) = std::fs::OpenOptions::new().append(true).create(true).open(&p) {
        use std::io::Write;
        let _ = writeln!(fh, "{}", serde_json::to_string(&baru).unwrap_or_default());
        return true;
    }
    false
}

fn baca_history(vault: &Path, n: usize) -> Vec<HistoryRow> {
    let Ok(teks) = std::fs::read_to_string(history_path(vault)) else {
        return Vec::new();
    };
    let mut rows: Vec<HistoryRow> = teks
        .lines()
        .filter(|l| !l.trim().is_empty())
        .filter_map(|l| serde_json::from_str(l).ok())
        .collect();
    let mulai = rows.len().saturating_sub(n);
    rows.drain(..mulai);
    rows
}

/// Satu kali jalan: (nama note huruf kecil, path) + nama berkas non-markdown (aset).
fn walk_notes(vault: &Path) -> (Vec<(String, PathBuf)>, HashSet<String>) {
    let mut notes = Vec::new();
    let mut assets = HashSet::new();
    for e in WalkDir::new(vault).into_iter().filter_map(Result::ok) {
        if e.file_type().is_dir() {
            continue;
        }
        let skip = e.path().components().any(|c| {
            let s = c.as_os_str().to_string_lossy();
            SKIP_DIRS.contains(&s.as_ref())
        });
        if skip {
            continue;
        }
        let name = e
            .path()
            .file_name()
            .map(|s| s.to_string_lossy().to_lowercase())
            .unwrap_or_default();
        let is_md = e
            .path()
            .extension()
            .and_then(|x| x.to_str())
            .map(|x| x.eq_ignore_ascii_case("md"))
            .unwrap_or(false);
        if is_md {
            notes.push((name.trim_end_matches(".md").to_string(), e.path().to_path_buf()));
        } else {
            assets.insert(name);
        }
    }
    (notes, assets)
}

fn scan(vault: &Path) -> Snapshot {
    let t0 = Instant::now();
    let (notes, assets) = walk_notes(vault);
    let existing: HashSet<&str> = notes.iter().map(|(n, _)| n.as_str()).collect();

    let mut bytes = 0u64;
    let mut dead: HashMap<String, usize> = HashMap::new();
    let mut dead_refs = 0usize;
    let mut inbound: HashMap<String, usize> = HashMap::new();

    for (name, path) in &notes {
        let Ok(text) = std::fs::read_to_string(path) else { continue };
        bytes += text.len() as u64;
        let body = strip_boxes(&text);
        // Berkas hasil generate tidak dihitung sebagai sumber link mati, tetapi link-nya tetap
        // dihitung sebagai link masuk (sama seperti inbound_count di vault_lint.py).
        let is_generated = GENERATED.contains(&name.as_str());
        for cap in WIKILINK.captures_iter(&body) {
            // Aturan vault_lint.py: buang alias dan bagian #, ambil segmen terakhir path, bandingkan huruf kecil.
            let t = cap[1]
                .split('|')
                .next()
                .unwrap_or("")
                .split('#')
                .next()
                .unwrap_or("")
                .trim()
                .to_lowercase();
            if t.is_empty() {
                continue;
            }
            let stem = t.rsplit('/').next().unwrap_or("").to_string();
            if *name != stem {
                *inbound.entry(stem.clone()).or_insert(0) += 1;
            }
            if is_generated {
                continue;
            }
            if existing.contains(stem.as_str()) || assets.contains(&stem) {
                continue;
            }
            *dead.entry(stem).or_insert(0) += 1;
            dead_refs += 1;
        }
    }

    let mut dead_vec: Vec<DeadTarget> = dead
        .into_iter()
        .map(|(target, refs)| DeadTarget { target, refs })
        .collect();
    dead_vec.sort_by(|a, b| b.refs.cmp(&a.refs).then(a.target.cmp(&b.target)));

    let orphans = notes
        .iter()
        .filter(|(n, _)| {
            !inbound.contains_key(n.as_str())
                && !GENERATED.contains(&n.as_str())
                && n != "moc - knowledge base"
        })
        .count();

    Snapshot {
        scanned_at: SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0),
        scan_ms: t0.elapsed().as_millis(),
        notes: notes.len(),
        bytes,
        dead_targets: dead_vec.len(),
        dead_refs,
        orphans,
        calon: dead_vec.iter().filter(|d| d.refs >= CALON_MIN).cloned().collect(),
        dead: dead_vec,
    }
}

/// Pindai, simpan ke memori, catat riwayat kalau berubah, siarkan ke klien WebSocket.
fn pindai_dan_simpan(app: &App) -> Snapshot {
    let fresh = scan(&app.vault);
    let baru = catat_history(&app.vault, &fresh);
    let pesan = serde_json::to_string(&fresh).unwrap_or_default();
    *app.state.write().unwrap() = fresh.clone();
    if baru {
        let _ = app.tx.send(pesan);
    }
    fresh
}

struct Args {
    vault: PathBuf,
    port: u16,
    rescan_s: u64,
    dump: bool,
}

fn args() -> Args {
    let argv: Vec<String> = std::env::args().skip(1).collect();
    let vault = argv
        .iter()
        .find(|a| !a.starts_with("--"))
        .cloned()
        .or_else(|| std::env::var("VAULT_PATH").ok())
        .unwrap_or_else(|| "D:/obsidian/AsistenObsidian".to_string());
    Args {
        vault: PathBuf::from(vault),
        port: std::env::var("VAULTD_PORT").ok().and_then(|p| p.parse().ok()).unwrap_or(8787),
        // 0 = matikan pindai berkala. `ponytail:` pindai berkala menggantikan watcher berkas;
        // tambah crate notify kalau nanti perlu reaksi dalam hitungan detik.
        rescan_s: std::env::var("VAULTD_RESCAN_S").ok().and_then(|p| p.parse().ok()).unwrap_or(60),
        dump: argv.iter().any(|a| a == "--dump"),
    }
}

#[tokio::main]
async fn main() {
    let a = args();

    // Mode uji paritas: cetak hasil pindai sebagai JSON lalu keluar (dibandingkan dengan vault_lint.py).
    if a.dump {
        println!("{}", serde_json::to_string_pretty(&scan(&a.vault)).unwrap());
        return;
    }

    let (tx, _) = broadcast::channel::<String>(16);
    let app = Arc::new(App {
        vault: a.vault.clone(),
        started: Instant::now(),
        state: Arc::new(RwLock::new(Snapshot::default())),
        tx,
    });
    let snap = pindai_dan_simpan(&app);
    println!(
        "vaultd: {} | {} note | {} link mati ({} rujukan) | pindai {} ms",
        a.vault.display(),
        snap.notes,
        snap.dead_targets,
        snap.dead_refs,
        snap.scan_ms
    );

    if a.rescan_s > 0 {
        let app2 = app.clone();
        tokio::spawn(async move {
            let mut tick = tokio::time::interval(Duration::from_secs(a.rescan_s));
            tick.tick().await; // tick pertama langsung; buang
            loop {
                tick.tick().await;
                pindai_dan_simpan(&app2);
            }
        });
        println!("vaultd: pindai berkala tiap {} s, riwayat {}", a.rescan_s, history_path(&a.vault).display());
    }

    let router = Router::new()
        .route("/", get(gui))
        .route("/api/health", get(health))
        .route("/api/metrics", get(metrics))
        .route("/api/history", get(history))
        .route("/api/panel", get(panel))
        .route("/api/scan", post(rescan))
        .route("/ws", get(ws_upgrade))
        .with_state(app);

    let addr = format!("127.0.0.1:{}", a.port);
    let listener = tokio::net::TcpListener::bind(&addr).await.expect("bind gagal");
    println!("vaultd: dengar di http://{addr}");
    axum::serve(listener, router).await.unwrap();
}

/// Ambil isi satu bagian pada halaman depan bus ("## <judul>") sebagai daftar poin.
fn seksi(teks: &str, judul: &str) -> Vec<String> {
    let mut out = Vec::new();
    let mut masuk = false;
    for ln in teks.lines() {
        if let Some(h) = ln.strip_prefix("## ") {
            masuk = h.starts_with(judul);
            continue;
        }
        if masuk {
            if let Some(t) = ln.trim().strip_prefix("- ") {
                out.push(t.to_string());
            }
        }
    }
    out
}

const BULAN: [&str; 12] = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];

/// Baris entri bus dipisah dengan " · ": waktu, identitas, sesi, (thread/chat), status, isi.
/// Hasil: (profil, sesi, status, waktu "dd Mmm HH:MM").
fn parse_entri(ln: &str) -> Option<(String, String, String, String)> {
    let t = ln.trim().strip_prefix("- ")?.trim();
    let mut it = t.split('·');
    let waktu = it.next()?.trim().to_string();
    let ident = it.next()?.trim().to_string();
    let sesi = it.next()?.trim().trim_start_matches("sesi ").to_string();
    let status = it
        .filter_map(|x| x.trim().strip_prefix("status "))
        .map(|s| s.trim().to_string())
        .next()?;
    let profil = ident.split('(').next().unwrap_or("").trim().to_string();
    Some((profil, sesi, status, waktu))
}

fn waktu_entri(w: &str, tahun: i32) -> Option<chrono::NaiveDateTime> {
    let p: Vec<&str> = w.split_whitespace().collect();
    if p.len() != 3 {
        return None;
    }
    let hari: u32 = p[0].parse().ok()?;
    let bulan = BULAN.iter().position(|b| *b == p[1])? as u32 + 1;
    let mut hm = p[2].split(':');
    let jam: u32 = hm.next()?.parse().ok()?;
    let menit: u32 = hm.next()?.parse().ok()?;
    NaiveDate::from_ymd_opt(tahun, bulan, hari)?.and_hms_opt(jam, menit, 0)
}

/// Kepatuhan (proksi): dari bus + arsip bulan berjalan, hitung per profil 24 jam terakhir
/// berapa sesi buka, berapa tutup, dan berapa sesi yang buka tanpa penutup.
fn kepatuhan(vault: &Path) -> Vec<serde_json::Value> {
    let mut baris: Vec<String> = Vec::new();
    if let Ok(t) = std::fs::read_to_string(vault.join("04-Sistem").join("Bus Sesi Agent.md")) {
        baris.extend(t.lines().map(str::to_string));
    }
    if let Ok(dir) = std::fs::read_dir(vault.join("04-Sistem").join("data")) {
        for e in dir.filter_map(Result::ok) {
            let n = e.file_name().to_string_lossy().to_lowercase();
            if n.starts_with("bus-sesi-agent") && n.ends_with(".md") {
                if let Ok(t) = std::fs::read_to_string(e.path()) {
                    baris.extend(t.lines().map(str::to_string));
                }
            }
        }
    }
    let tahun = Local::now().year();
    let batas = Local::now().naive_local() - chrono::Duration::hours(24);
    let mut per: HashMap<String, (usize, usize)> = HashMap::new();
    let mut sesi_buka: HashMap<String, String> = HashMap::new();
    let mut sesi_tutup: HashSet<String> = HashSet::new();
    for ln in &baris {
        let Some((profil, sesi, status, w)) = parse_entri(ln) else { continue };
        let Some(t) = waktu_entri(&w, tahun) else { continue };
        if t < batas {
            continue;
        }
        let e = per.entry(profil.clone()).or_insert((0, 0));
        if status == "buka" {
            e.0 += 1;
            sesi_buka.insert(sesi, profil);
        } else {
            e.1 += 1;
            sesi_tutup.insert(sesi);
        }
    }
    let mut belum: HashMap<String, usize> = HashMap::new();
    for (sesi, profil) in &sesi_buka {
        if !sesi_tutup.contains(sesi) {
            *belum.entry(profil.clone()).or_insert(0) += 1;
        }
    }
    let mut out: Vec<serde_json::Value> = per
        .iter()
        .map(|(p, (b, t))| {
            serde_json::json!({
                "profil": p,
                "buka": b,
                "tutup": t,
                "belum_lapor": belum.get(p).copied().unwrap_or(0),
            })
        })
        .collect();
    out.sort_by(|a, b| b["tutup"].as_u64().cmp(&a["tutup"].as_u64()));
    out
}

fn baca_klaim(vault: &Path) -> Vec<serde_json::Value> {
    let p = vault.join("04-Sistem").join("bus_klaim.json");
    let Ok(teks) = std::fs::read_to_string(&p) else { return Vec::new() };
    let Ok(v) = serde_json::from_str::<serde_json::Value>(&teks) else { return Vec::new() };
    let Some(map) = v.as_object() else { return Vec::new() };
    map.iter()
        .map(|(path, info)| {
            serde_json::json!({
                "path": path,
                "profil": info.get("profil").and_then(|x| x.as_str()).unwrap_or("?"),
                "sesi": info.get("sesi").and_then(|x| x.as_str()).unwrap_or("?"),
            })
        })
        .collect()
}

fn baca_bus(vault: &Path) -> serde_json::Value {
    let teks = std::fs::read_to_string(vault.join("04-Sistem").join("Bus Sesi Agent.md"))
        .unwrap_or_default();
    let aktif: Vec<String> = seksi(&teks, "Sesi aktif")
        .into_iter()
        .filter(|l| !l.starts_with("tidak ada"))
        .collect();
    serde_json::json!({
        "aktif": aktif,
        "entri": seksi(&teks, "8 entri terakhir"),
        "klaim": baca_klaim(vault),
        "patuh": kepatuhan(vault),
    })
}

/// Skor pengaruh sesi (vault_impact.py) + tren dari 12 laporan terakhir.
fn baca_skor(vault: &Path) -> serde_json::Value {
    let kosong = serde_json::json!({
        "skor": serde_json::Value::Null, "jumlah": 0, "arah": "datar", "pertama": 0, "riwayat": []
    });
    let p = vault.join("04-Sistem").join("vault_impact_state.json");
    let Ok(teks) = std::fs::read_to_string(&p) else { return kosong };
    let Ok(v) = serde_json::from_str::<serde_json::Value>(&teks) else { return kosong };
    let hist = v.get("history").and_then(|h| h.as_array()).cloned().unwrap_or_default();
    let mulai = hist.len().saturating_sub(12);
    let riwayat: Vec<serde_json::Value> = hist[mulai..]
        .iter()
        .map(|r| {
            serde_json::json!({
                "ts": r.get("ts").and_then(|x| x.as_str()).unwrap_or("").replace('T', " "),
                "skor": r.get("skor").and_then(|x| x.as_i64()).unwrap_or(0),
                "note": r.get("note").and_then(|x| x.as_i64()).unwrap_or(0),
                "broken": r.get("broken").and_then(|x| x.as_i64()).unwrap_or(0),
                "orphan": r.get("orphan").and_then(|x| x.as_i64()).unwrap_or(0),
            })
        })
        .collect();
    let skor = v.get("skor").and_then(|x| x.as_i64());
    let pertama = riwayat.first().and_then(|r| r["skor"].as_i64()).unwrap_or(0);
    let arah = match skor {
        Some(s) if riwayat.len() > 1 && s > pertama => "naik",
        Some(s) if riwayat.len() > 1 && s < pertama => "turun",
        _ => "datar",
    };
    serde_json::json!({
        "skor": skor,
        "jumlah": hist.len(),
        "arah": arah,
        "pertama": pertama,
        "riwayat": riwayat,
    })
}

fn git_out(vault: &Path, args: &[&str]) -> Option<String> {
    let out = std::process::Command::new("git")
        .arg("-C")
        .arg(vault)
        .args(args)
        .output()
        .ok()?;
    if !out.status.success() {
        return None;
    }
    Some(String::from_utf8_lossy(&out.stdout).to_string())
}

/// HEAD, 3 commit terakhir, dan jumlah berkas berubah (git dipanggil sebagai program, tanpa crate git2).
fn baca_git(vault: &Path) -> serde_json::Value {
    let head = git_out(vault, &["rev-parse", "--short", "HEAD"]).map(|s| s.trim().to_string());
    let log: Vec<String> = git_out(vault, &["log", "-3", "--date=format:%d %b %H:%M", "--pretty=%h %ad %s"])
        .map(|s| s.lines().map(str::to_string).collect())
        .unwrap_or_default();
    let dirty = git_out(vault, &["status", "--porcelain"])
        .map(|s| s.lines().filter(|l| !l.trim().is_empty()).count())
        .unwrap_or(0);
    serde_json::json!({ "head": head, "log": log, "dirty": dirty })
}

async fn panel(State(app): State<Arc<App>>) -> Json<serde_json::Value> {
    let s = app.state.read().unwrap().clone();
    let waktu = chrono::DateTime::from_timestamp(s.scanned_at as i64, 0)
        .map(|d| {
            use chrono::TimeZone;
            Local
                .from_utc_datetime(&d.naive_utc())
                .format("%d %b %H:%M:%S")
                .to_string()
        })
        .unwrap_or_default();
    Json(serde_json::json!({
        "health": {
            "vault": app.vault.display().to_string(),
            "uptime_s": app.started.elapsed().as_secs(),
            "clients_ws": app.tx.receiver_count(),
            "scan_ms": s.scan_ms,
            "scanned_at": s.scanned_at,
            "scanned_at_teks": waktu,
        },
        "skor": baca_skor(&app.vault),
        "bus": baca_bus(&app.vault),
        "utang": {
            "notes": s.notes,
            "bytes": s.bytes,
            "dead_targets": s.dead_targets,
            "dead_refs": s.dead_refs,
            "orphans": s.orphans,
            "calon": s.calon,
        },
        "git": baca_git(&app.vault),
    }))
}

async fn gui() -> impl IntoResponse {
    (
        [(axum::http::header::CONTENT_TYPE, "text/html; charset=utf-8")],
        include_str!("../assets/gui.html"),
    )
}

async fn health(State(app): State<Arc<App>>) -> Json<serde_json::Value> {
    let s = app.state.read().unwrap();
    Json(serde_json::json!({
        "status": "ok",
        "vault": app.vault.display().to_string(),
        "uptime_s": app.started.elapsed().as_secs(),
        "clients_ws": app.tx.receiver_count(),
        "notes": s.notes,
        "scanned_at": s.scanned_at,
        "scan_ms": s.scan_ms,
    }))
}

async fn metrics(State(app): State<Arc<App>>) -> Json<Snapshot> {
    Json(app.state.read().unwrap().clone())
}

async fn rescan(State(app): State<Arc<App>>) -> Json<serde_json::Value> {
    let fresh = pindai_dan_simpan(&app);
    Json(serde_json::json!({ "ok": true, "notes": fresh.notes, "scan_ms": fresh.scan_ms }))
}

#[derive(serde::Deserialize)]
struct HistQuery {
    n: Option<usize>,
}

async fn history(State(app): State<Arc<App>>, Query(q): Query<HistQuery>) -> Json<serde_json::Value> {
    let rows = baca_history(&app.vault, q.n.unwrap_or(100));
    Json(serde_json::json!({ "count": rows.len(), "rows": rows }))
}

async fn ws_upgrade(State(app): State<Arc<App>>, ws: WebSocketUpgrade) -> impl IntoResponse {
    ws.on_upgrade(move |socket| ws_loop(socket, app))
}

async fn ws_loop(mut socket: WebSocket, app: Arc<App>) {
    let mut rx = app.tx.subscribe();
    let awal = serde_json::to_string(&*app.state.read().unwrap()).unwrap_or_default();
    if socket.send(Message::Text(awal.into())).await.is_err() {
        return;
    }
    loop {
        tokio::select! {
            pesan = rx.recv() => match pesan {
                Ok(t) => {
                    if socket.send(Message::Text(t.into())).await.is_err() {
                        break;
                    }
                }
                Err(_) => break,
            },
            masuk = socket.recv() => match masuk {
                Some(Ok(Message::Close(_))) | None | Some(Err(_)) => break,
                _ => {}
            },
        }
    }
}
