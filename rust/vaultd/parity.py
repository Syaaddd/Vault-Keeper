#!/usr/bin/env python3
"""Uji paritas: angka vaultd (Rust) harus sama dengan vault_lint.py.

Pakai:
  python parity.py                       # bandingkan pada vault default
  VAULTD_BIN=D:/tools/target/release/vaultd.exe python parity.py D:/obsidian/AsistenObsidian

Keluar 1 kalau ada selisih. Ini gerbang tahap 2: Python tidak dimatikan sebelum ini hijau.
"""

import importlib.util
import json
import os
import subprocess
import sys

VAULT = sys.argv[1] if len(sys.argv) > 1 else "D:/obsidian/AsistenObsidian"
BIN = os.environ.get("VAULTD_BIN", "D:/tools/target/release/vaultd.exe")
LINT = os.path.join(VAULT, "04-Sistem", "scripts", "vault_lint.py")

spec = importlib.util.spec_from_file_location("vault_lint", LINT)
lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint)

notes, assets, _ = lint.scan(VAULT)
lint.ASSETS_SEEN = assets
py_broken = {k.lower(): len(v) for k, v in lint.broken_links(notes).items()}
inbound = lint.inbound_count(notes)
generated = lint.GENERATED | {"MOC - Knowledge Base.md"}
py_orphans = {
    os.path.basename(rel)[:-3].lower()
    for rel, _ in notes
    if os.path.basename(rel)[:-3].lower() not in inbound and os.path.basename(rel) not in generated
}

out = subprocess.run([BIN, "--dump", VAULT], capture_output=True, text=True, check=True).stdout
rs = json.loads(out)
rs_broken = {d["target"].lower(): d["refs"] for d in rs["dead"]}

print(f"note      python {len(notes):5d} | rust {rs['notes']:5d}")
print(f"mati      python {len(py_broken):5d} target / {sum(py_broken.values()):3d} rujukan | rust {rs['dead_targets']:5d} target / {rs['dead_refs']:3d} rujukan")
print(f"nirlink     python {len(py_orphans):5d} | rust {rs['orphans']:5d}")
print(f"pindai    rust {rs['scan_ms']} ms")

bad = 0
if len(notes) != rs["notes"]:
    print(f"SELISIH note: {len(notes) - rs['notes']:+d}")
    bad = 1
if len(py_broken) != rs["dead_targets"] or sum(py_broken.values()) != rs["dead_refs"]:
    only_py = sorted(set(py_broken) - set(rs_broken))
    only_rs = sorted(set(rs_broken) - set(py_broken))
    print(f"SELISIH link mati. hanya di python: {only_py[:5]} | hanya di rust: {only_rs[:5]}")
    bad = 1
if len(py_orphans) != rs["orphans"]:
    print(f"SELISIH nirlink: {len(py_orphans) - rs['orphans']:+d}")
    bad = 1

print("PARITAS: " + ("GAGAL" if bad else "LULUS"))
sys.exit(bad)