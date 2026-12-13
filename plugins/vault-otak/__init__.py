"""Plugin Hermes: simpan otak ke vault tiap giliran chat.

Daftar: tiap giliran yang layak ditulis ke `06-Memory/<Agent>/Otak - kotak masuk YYYY-MM.md`.
Tidak memanggil LLM, tidak menyentuh note lain, tidak pernah membuat agent gagal.
Aktifkan dengan menambahkan `vault-otak` ke `plugins.enabled` di config.yaml profil.
"""

from __future__ import annotations

import logging

from .otak import simpan

log = logging.getLogger("plugins.vault-otak")


def _post_llm_call(**kwargs) -> None:
    try:
        hasil = simpan(
            kwargs.get("user_message", ""),
            kwargs.get("assistant_response", ""),
            platform=kwargs.get("platform", "") or "",
        )
        if hasil.get("aksi") == "tulis":
            log.debug("otak: tersimpan di %s", hasil.get("path"))
    except Exception as e:  # jangan pernah mengganggu agent
        log.warning("otak: gagal menyimpan (%s)", e)


def register(ctx) -> None:
    ctx.register_hook("post_llm_call", _post_llm_call)
