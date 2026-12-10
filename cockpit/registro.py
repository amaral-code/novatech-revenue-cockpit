"""Uma linha JSON por evento (login, página aberta e tempo). Sem senha, e sem conteúdo das tabelas."""
import json
import time
from pathlib import Path

from cockpit.contratos import RAIZ

ARQUIVO = RAIZ / "logs" / "eventos.jsonl"


def registrar(evento: str, arquivo: Path | None = None, **campos) -> None:
    arquivo = arquivo or ARQUIVO
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with arquivo.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "evento": evento, **campos}, ensure_ascii=False) + "\n")
