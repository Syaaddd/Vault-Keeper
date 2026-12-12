// vaultd spike (tahap 1): layanan monitoring vault AsistenObsidian.
// Endpoint: GET /api/health, GET /api/metrics, POST /api/scan.
// Aturan link mati disamakan dengan vault_lint.py supaya angka bisa dibandingkan (uji paritas tahap 2).

use axum::{extract::State, routing::{get, post}, Json, Router};
use once_cell::sync::Lazy;
use regex::Regex;
use serde::Serialize;
use std::{
    collections::{HashMap, HashSet},
    path::{Path, PathBuf},
    sync::{Arc, RwLock},
    time::{Instant, SystemTime, UNIX_EPOCH},
};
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

#[tokio::main]
async fn main() {
    let vault = std::env::args()
        .skip(1)
        .find(|a| !a.starts_with("--"))
        .or_else(|| std::env::var("VAULT_PATH").ok())
        .unwrap_or_else(|| "D:/obsidian/AsistenObsidian".to_string());
    let port: u16 = std::env::var("VAULTD_PORT").ok().and_then(|p| p.parse().ok()).unwrap_or(8787);
    let vault = PathBuf::from(vault);

    // Mode uji paritas: cetak hasil pindai sebagai JSON lalu keluar (dibandingkan dengan vault_lint.py).
    if std::env::args().any(|a| a == "--dump") {
        let snap = scan(&vault);
        println!("{}", serde_json::to_string_pretty(&snap).unwrap());
        return;
    }

    let snap = scan(&vault);
    println!(
        "vaultd: {} | {} note | {} link mati ({} rujukan) | pindai {} ms",
        vault.display(), snap.notes, snap.dead_targets, snap.dead_refs, snap.scan_ms
    );

    let app = Arc::new(App { vault, started: Instant::now(), state: Arc::new(RwLock::new(snap)) });
    let router = Router::new()
        .route("/api/health", get(health))
        .route("/api/metrics", get(metrics))
        .route("/api/scan", post(rescan))
        .with_state(app);

    let addr = format!("127.0.0.1:{port}");
    let listener = tokio::net::TcpListener::bind(&addr).await.expect("bind gagal");
    println!("vaultd: dengar di http://{addr}");
    axum::serve(listener, router).await.unwrap();
}

async fn health(State(app): State<Arc<App>>) -> Json<serde_json::Value> {
    let s = app.state.read().unwrap();
    Json(serde_json::json!({
        "status": "ok",
        "vault": app.vault.display().to_string(),
        "uptime_s": app.started.elapsed().as_secs(),
        "notes": s.notes,
        "scanned_at": s.scanned_at,
        "scan_ms": s.scan_ms,
    }))
}

async fn metrics(State(app): State<Arc<App>>) -> Json<Snapshot> {
    Json(app.state.read().unwrap().clone())
}

async fn rescan(State(app): State<Arc<App>>) -> Json<serde_json::Value> {
    let fresh = scan(&app.vault);
    let notes = fresh.notes;
    let ms = fresh.scan_ms;
    *app.state.write().unwrap() = fresh;
    Json(serde_json::json!({ "ok": true, "notes": notes, "scan_ms": ms }))
}
