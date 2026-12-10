"""Falhas provocadas: estraga um arquivo de modelo de cada vez e abre as 6 páginas como diretoria.

python -m experimentos.falhas   ->  relatorio/falhas.csv
"""
import os
import shutil
import tempfile
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from cockpit import dados as D
from cockpit import paginas
from cockpit.contratos import FONTES, PASTA, RAIZ

DIRETORIA = D.Usuario("diretoria", "Diretoria", "diretoria")


def _sem(arq):
    return lambda p: (p / arq).unlink()


def _troca(arq, de: bytes, para: bytes):
    return lambda p: (p / arq).write_bytes((p / arq).read_bytes().replace(de, para, 1))


CENARIOS = {
    "normal": (lambda p: None, None),
    "previsão ausente": (_sem(FONTES["previsao"].arquivo), None),
    "coluna do score renomeada": (_troca(FONTES["leads"].arquivo, b"Score_do_Lead__c", b"Score"), None),
    "uma chance de churn alterada": (_troca(FONTES["churn"].arquivo, b",0.", b",0.9", ), None),
    "cross-sell truncado no meio": (lambda p: (p / FONTES["cross"].arquivo).write_bytes((p / FONTES["cross"].arquivo).read_bytes()[:5000]),
                                    None),
    "os 4 ausentes": (lambda p: [(p / f.arquivo).unlink() for f in FONTES.values()], None),
    "60 dias sem release nova": (lambda p: None, "2027-02-01"),
}


def abrir(nome: str) -> AppTest:
    at = AppTest.from_file(str(RAIZ / "tests" / "uma_pagina.py"), default_timeout=60)
    at.session_state["usuario"], at.session_state["filtro"], at.session_state["pagina"] = DIRETORIA, D.Filtro(), nome
    return at.run()


def main() -> pd.DataFrame:
    linhas = []
    for cenario, (estraga, hoje) in CENARIOS.items():
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            for f in FONTES.values():
                shutil.copy(PASTA / f.arquivo, pasta)
            estraga(pasta)
            os.environ["COCKPIT_MODELOS"] = str(pasta)
            if hoje:
                os.environ["COCKPIT_HOJE"] = hoje
            try:
                for pagina in paginas.PAGINAS:
                    at = abrir(pagina)
                    linhas.append({"cenario": cenario, "pagina": pagina, "excecoes": len(at.exception),
                                   "avisos_de_erro": len(at.error), "avisos_de_velho": len(at.warning),
                                   "numeros": len(at.metric), "tabelas": len(at.dataframe),
                                   "motivo": "; ".join(e.value.split(".")[0] for e in at.error)[:120]})
            finally:
                os.environ.pop("COCKPIT_MODELOS", None)
                os.environ.pop("COCKPIT_HOJE", None)
    r = pd.DataFrame(linhas)
    r.to_csv(RAIZ / "relatorio" / "falhas.csv", index=False)
    return r


if __name__ == "__main__":
    r = main()
    def paginas_com(s):
        return int((s > 0).sum())

    resumo = r.groupby("cenario", sort=False).agg(excecoes=("excecoes", "sum"), paginas_com_aviso=("avisos_de_erro", paginas_com),
                                                  paginas_com_selo_velho=("avisos_de_velho", paginas_com),
                                                  tabelas=("tabelas", "sum"), numeros=("numeros", "sum"))
    print(resumo.to_string())
