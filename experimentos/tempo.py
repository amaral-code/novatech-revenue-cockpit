"""Tempo para abrir cada página, como diretoria e como vendedor: 20 aberturas depois de 1 de aquecimento.

python -m experimentos.tempo   ->  relatorio/tempo.csv
"""
import time

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from cockpit import dados as D
from cockpit import paginas
from cockpit.contratos import RAIZ

VEZES = 20
META_S = 1.5
USUARIOS = {"diretoria": D.Usuario("diretoria", "Diretoria", "diretoria"),
            "vendedor": D.Usuario("vendedor.lunna", "Lunna Sampaio", "vendedor", regiao="Sul", rep_id="REP-000004")}


def uma(nome: str, u: D.Usuario) -> float:
    at = AppTest.from_file(str(RAIZ / "tests" / "uma_pagina.py"), default_timeout=60)
    at.session_state["usuario"], at.session_state["filtro"], at.session_state["pagina"] = u, D.Filtro(), nome
    t = time.perf_counter()
    at.run()
    assert not at.exception
    return time.perf_counter() - t


def main() -> pd.DataFrame:
    t0 = time.perf_counter()
    uma("Visão geral", USUARIOS["diretoria"])
    frio = time.perf_counter() - t0
    linhas = []
    for papel, u in USUARIOS.items():
        for nome in paginas.PAGINAS:
            uma(nome, u)
            ts = np.array([uma(nome, u) for _ in range(VEZES)])
            linhas.append({"papel": papel, "pagina": nome, "mediana_s": round(float(np.median(ts)), 3),
                           "p95_s": round(float(np.percentile(ts, 95)), 3), "max_s": round(float(ts.max()), 3)})
    r = pd.DataFrame(linhas)
    r.to_csv(RAIZ / "relatorio" / "tempo.csv", index=False)
    print(f"primeira abertura, com o processo frio: {frio:.2f} s")
    return r


if __name__ == "__main__":
    r = main()
    print(r.to_string(index=False))
    print(f"pior p95: {r.p95_s.max():.3f} s · meta {META_S} s · {'ok' if r.p95_s.max() < META_S else 'FORA DA META'}")
