#!/usr/bin/env python3
"""Limpa apenas o MP4 principal de episódios publicados e entregues há cinco dias.
Stories, imagens, manifestos e fila ficam preservados nesta etapa.

Roteiros (episodios/) e histórico (conteudo/publicados.json) nunca são apagados.

    python motor/limpar_reels.py --dias 5 --alvo 9
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
REELS = RAIZ / "reels"
PUBLICADOS = RAIZ / "conteudo" / "publicados.json"
RX = re.compile(r"^(cx\d{3})")
BRT = timezone(timedelta(hours=-3))


def limpar(dias: int = 5, alvo: int = 9, simular: bool = False) -> dict:
    """Somente MP4 principal com publicação e entrega confirmadas, sem tocar na fila."""
    import hashlib
    from urllib.parse import urlparse
    dados = json.loads(PUBLICADOS.read_text(encoding="utf-8")) if PUBLICADOS.exists() else []
    registros = {}
    for row in dados:
        ep = str(row.get("id", ""))
        if row.get("ensaio") or not re.fullmatch(r"cx\d+", ep):
            continue
        try:
            date = datetime.fromisoformat(row["quando"])
            if date.tzinfo is None:
                continue
        except (ValueError, KeyError, TypeError):
            continue
        if ep not in registros or date >= registros[ep][0]:
            registros[ep] = (date, row)
    limite = datetime.now(BRT) - timedelta(days=max(5, dias))
    remover = []
    for ep, (date, row) in registros.items():
        if date >= limite or not row.get("instagram") or not row.get("telegram") or not row.get("media_id"):
            continue
        p = REELS / (ep + ".mp4")
        if p.is_symlink() or not p.is_file():
            continue
        manifest = REELS / (ep + "-release.json")
        try:
            url = json.loads(manifest.read_text(encoding="utf-8"))["urls"][p.name]
            parsed = urlparse(url)
            match = re.fullmatch(rf"/pabloramoa-dev/caixeiro-na-corrida/releases/download/midia-{ep}-([0-9a-f]{{16}})/{ep}\.mp4", parsed.path)
            if parsed.scheme != "https" or parsed.hostname != "github.com" or not match:
                continue
        except (OSError, ValueError, KeyError, TypeError):
            continue
        with p.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if not digest.startswith(match.group(1)):
            continue
        remover.append(p)
    total = sum(p.stat().st_size for p in remover)
    if not simular:
        for p in remover:
            p.unlink(missing_ok=True)
    return {"removidos": 0 if simular else len(remover), "elegiveis": [p.name for p in remover], "mb": round(total / 1e6, 1), "simular": simular}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=5)
    ap.add_argument("--alvo", type=int, default=9)
    ap.add_argument("--simular", action="store_true")
    a = ap.parse_args()
    print(json.dumps(limpar(a.dias, a.alvo, a.simular), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
