"""Thinking frameworks untuk meratakan kualitas reasoning di model lemah.

Dipakai lewat skill `vaultkeeper` atau panggil langsung dari Python.
Tujuan: output reasoning yang konsisten meski model berganti-ganti (free tier).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable
from pathlib import Path
import json


@dataclass
class ThinkingStep:
    """Satu langkah thinking yang bisa diverifikasi."""
    label: str
    instruction: str
    verify: Callable[[str], bool] | None = None
    required: bool = True


# --- Framework standar ---

CHAIN_OF_THOUGHT = [
    ThinkingStep(
        "masalah",
        "Tulis masalah/pertanyaan dalam satu kalimat sendiri.",
        lambda x: len(x.strip()) > 10,
    ),
    ThinkingStep(
        "asumsi",
        "Sebut asumsi tersembunyi yang mungkin salah (maks 3).",
        lambda x: "asumsi" in x.lower() or len(x.strip()) > 5,
    ),
    ThinkingStep(
        "pecah",
        "Pecah jadi sub-masalah kecil yang bisa dicek independen.",
        lambda x: any(k in x.lower() for k in ("1.", "2.", "- ", "•", "sub")),
    ),
    ThinkingStep(
        "solusi",
        "Tulis solusi untuk tiap sub-masalah, pakai bukti/referensi kalau ada.",
        lambda x: len(x.strip()) > 20,
    ),
    ThinkingStep(
        "sintesis",
        "Gabungkan jadi jawaban utuh. Sebut kelemahan/risiko yang tersisa.",
        lambda x: any(k in x.lower() for k in ("risiko", "kelemahan", "catatan", "namun", "tapi")),
    ),
]


SELF_CRITIQUE = [
    ThinkingStep(
        "jawaban_draft",
        "Tulis jawaban dulu (bisa kasar).",
        lambda x: len(x.strip()) > 30,
    ),
    ThinkingStep(
        "critique",
        "Critique sendiri: apa yang salah/kurang/ambigu? (min 3 poin)",
        lambda x: x.count("\n") >= 2 or len(x.strip()) > 50,
    ),
    ThinkingStep(
        "perbaikan",
        "Tulis jawaban final setelah memperbaiki kritik di atas.",
        lambda x: len(x.strip()) > 30,
    ),
]


TREE_OF_THOUGHTS = [
    ThinkingStep(
        "cabang",
        "Hasilkan 3 pendekatan berbeda untuk masalah ini. Label A/B/C.",
        lambda x: all(k in x for k in ("A", "B", "C")),
    ),
    ThinkingStep(
        "evaluasi",
        "Skor tiap pendekatan (1-5) pada: kebenaran, kelengkapan, risiko, biaya.",
        lambda x: any(str(n) in x for n in range(1, 6)),
    ),
    ThinkingStep(
        "pilih",
        "Pilih terbaik + alasan kenapa yang lain tidak dipilih.",
        lambda x: "pilih" in x.lower() or "terbaik" in x.lower(),
    ),
    ThinkingStep(
        "detail",
        "Tulis detail pendekatan terpilih lengkap dengan langkah verifikasi.",
        lambda x: len(x.strip()) > 50,
    ),
]


PLAN_VERIFY = [
    ThinkingStep(
        "rencana",
        "Buat rencana langkah-langkah (numbered list) sebelum eksekusi.",
        lambda x: any(c.isdigit() for c in x[:50]),
    ),
    ThinkingStep(
        "eksekusi_1",
        "Jalankan langkah 1. Catat hasil + bukti.",
        lambda x: "hasil" in x.lower() or "bukti" in x.lower() or len(x) > 20,
    ),
    ThinkingStep(
        "verifikasi",
        "Verifikasi: apakah hasil langkah 1 memenuhi kriteria? Ya/Tidak + alasan.",
        lambda x: any(k in x.lower() for k in ("ya", "tidak", "memenuhi", "gagal")),
    ),
    ThinkingStep(
        "lanjut_atau_perbaiki",
        "Kalau Ya → lanjut langkah 2. Kalau Tidak → perbaiki langkah 1 lalu ulangi verifikasi.",
        lambda x: len(x.strip()) > 10,
    ),
]


# --- Helpers ---

def render_framework(steps: list[ThinkingStep]) -> str:
    """Render framework jadi prompt terstruktur."""
    lines = ["## Thinking Framework (wajib ikuti urutan)"]
    for i, s in enumerate(steps, 1):
        req = " (WAJIB)" if s.required else " (opsional)"
        lines.append(f"\n### Step {i}: {s.label}{req}")
        lines.append(s.instruction)
        if s.verify:
            lines.append(f"> Verifikasi otomatis: {s.verify.__name__ if hasattr(s.verify, '__name__') else 'custom'}")
    lines.append("\n---\n**Output format:**\n```\nStep 1: <isi>\nStep 2: <isi>\n...\n```")
    return "\n".join(lines)


def extract_steps(text: str, expected: int) -> dict[int, str]:
    """Ambil step dari output model (format `Step N: ...`)."""
    import re
    out = {}
    for m in re.finditer(r"Step\s+(\d+)\s*[:\-]\s*(.*?)(?=Step\s+\d+\s*[:\-]|\Z)", text, re.DOTALL | re.IGNORECASE):
        n = int(m.group(1))
        if 1 <= n <= expected:
            out[n] = m.group(2).strip()
    return out


def verify_steps(steps: list[ThinkingStep], extracted: dict[int, str]) -> tuple[bool, list[str]]:
    """Cek tiap step lolos verifikasi."""
    errors = []
    for i, s in enumerate(steps, 1):
        if s.required and i not in extracted:
            errors.append(f"Step {i} ({s.label}) kosong")
            continue
        if i in extracted and s.verify and not s.verify(extracted[i]):
            errors.append(f"Step {i} ({s.label}) gagal verifikasi")
    return len(errors) == 0, errors


def run_framework(model_call: Callable[[str], str], framework: list[ThinkingStep], context: str = "") -> str:
    """
    Jalankan framework: kirim prompt terstruktur ke model, verifikasi, ulang kalau gagal.
    `model_call(prompt) -> response`
    """
    prompt = f"{context}\n\n{render_framework(framework)}"
    for attempt in range(3):
        resp = model_call(prompt)
        extracted = extract_steps(resp, len(framework))
        ok, errs = verify_steps(framework, extracted)
        if ok:
            return resp
        # feedback ke model untuk percobaan berikutnya
        prompt = f"{prompt}\n\n## Koreksi (percobaan {attempt+2}/3)\nBerikut step gagal verifikasi:\n" + "\n".join(f"- {e}" for e in errs) + "\nPerbaiki dan kirim ulang SEMUA step."
    return resp  # return best effort


# --- Vault-backed scratchpad untuk thinking lintas sesi ---

THINKING_DIR = Path("06-Memory/_ThinkingScratchpad")


def scratchpad_path(topic: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in topic)[:60]
    return THINKING_DIR / f"{safe}.md"


def save_thinking(topic: str, steps: dict[int, str], framework_name: str) -> Path:
    """Simpan thinking process ke vault untuk referensi sesi depan."""
    THINKING_DIR.mkdir(parents=True, exist_ok=True)
    p = scratchpad_path(topic)
    lines = [
        f"# Thinking: {topic}",
        f"> Framework: {framework_name} · Steps: {len(steps)}",
        "",
        "## Steps",
        "",
    ]
    for i in sorted(steps):
        lines.append(f"### Step {i}")
        lines.append("")
        lines.append(steps[i])
        lines.append("")
    lines.append("---\nTags: #thinking #scratchpad\n")
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def load_thinking(topic: str) -> dict[int, str] | None:
    """Baca thinking tersimpan kalau ada."""
    p = scratchpad_path(topic)
    if not p.exists():
        return None
    import re
    text = p.read_text(encoding="utf-8")
    return extract_steps(text, 20)


# --- Quick access ---

FRAMEWORKS = {
    "cot": CHAIN_OF_THOUGHT,
    "critique": SELF_CRITIQUE,
    "tot": TREE_OF_THOUGHTS,
    "plan": PLAN_VERIFY,
}


def get_framework(name: str) -> list[ThinkingStep]:
    return FRAMEWORKS.get(name.lower(), CHAIN_OF_THOUGHT)


def list_frameworks() -> list[str]:
    return list(FRAMEWORKS.keys())
