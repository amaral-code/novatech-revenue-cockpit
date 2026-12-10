"""Contrato com cada modelo: versão fixa, hash do arquivo da release, colunas e faixas.

python -m cockpit.contratos baixar   # baixa de novo as releases e confere o hash
"""
import hashlib
import os
import sys
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from io import BytesIO
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "dados" / "modelos"


def pasta_modelos() -> Path:
    """COCKPIT_MODELOS troca a pasta dos arquivos: é assim que as falhas são provocadas."""
    return Path(os.environ.get("COCKPIT_MODELOS", PASTA))
VELHO_DIAS = 45


@dataclass(frozen=True)
class Fonte:
    nome: str
    projeto: str
    repo: str
    tag: str
    arquivo: str
    sha256: str
    publicado: date
    colunas: tuple[str, ...]
    regras: Callable[[pd.DataFrame], list[str]]
    resultado: str
    limite: str

    @property
    def url(self) -> str:
        return f"https://github.com/amaral-code/{self.repo}/releases/download/{self.tag}/{self.arquivo}"

    @property
    def pagina(self) -> str:
        return f"https://github.com/amaral-code/{self.repo}"


def _previsao(d: pd.DataFrame) -> list[str]:
    erros = []
    if set(d.serie) != {"receita", "vendas"}:
        erros.append("séries diferentes de receita e vendas")
    if not ((d.baixo <= d.previsto) & (d.previsto <= d.alto)).all():
        erros.append("previsão fora do próprio intervalo")
    if (d.serie == "receita").sum() != 3:
        erros.append("a receita não tem 3 meses")
    return erros


def _leads(d: pd.DataFrame) -> list[str]:
    erros = []
    if not d.ID_NovaTech__c.str.match(r"^LEA-\d{6}$").all():
        erros.append("id de lead fora do padrão LEA-000000")
    if not d.Score_do_Lead__c.between(0, 100).all():
        erros.append("score fora de 0 a 100")
    if not set(d.Faixa_do_Score__c) <= {"Quente", "Morno", "Frio"}:
        erros.append("faixa diferente de Quente, Morno e Frio")
    if d.ID_NovaTech__c.duplicated().any():
        erros.append("lead repetido")
    return erros


def _churn(d: pd.DataFrame) -> list[str]:
    erros = []
    if not d.ID_NovaTech__c.str.match(r"^ACC-\d{6}$").all():
        erros.append("id de conta fora do padrão ACC-000000")
    if not d.Chance_3m.between(0, 1).all():
        erros.append("chance fora de 0 a 1")
    if not set(d.Contatar) <= {"sim", "não"}:
        erros.append("Contatar diferente de sim e não")
    if (d.MRR <= 0).any():
        erros.append("MRR zero ou negativo")
    return erros


def _cross(d: pd.DataFrame) -> list[str]:
    erros = []
    if not d.ID_NovaTech__c.str.match(r"^ACC-\d{6}$").all():
        erros.append("id de conta fora do padrão ACC-000000")
    if d.Oferta_1.isna().any() or (d.Preco_1 <= 0).any():
        erros.append("oferta sem nome ou sem preço")
    return erros


FONTES = {
    "previsao": Fonte(
        "previsao", "Previsão de receita (projeto 16)", "sales-forecasting", "v1.0.0", "proximo_trimestre.csv",
        "e2ea6791591791439aa56368d85705658c0fcd99a1ed8f7a479a8835e06ac4b2", date(2026, 12, 2),
        ("serie", "mes", "previsto", "baixo", "alto"), _previsao,
        "Na receita, a reta (deriva) venceu o backtest com 3,1% de erro; o intervalo de 80% acertou 11 de 12 meses.",
        "A reta ficou abaixo do real em 10 de 12 meses: a receita acelera e a previsão tende a ficar baixa. "
        "A previsão mensal de vendas errou 39,4% e não é mostrada como número.",
    ),
    "leads": Fonte(
        "leads", "Lead scoring (projeto 14)", "lead-scoring-ml", "v1.0.0", "score_dos_leads.csv",
        "8ea48dbda6dc655c5a189507c46b70ff3293b8301e1100d5074bb7c4149a7f5f", date(2026, 12, 2),
        ("ID_NovaTech__c", "Score_do_Lead__c", "Faixa_do_Score__c", "Motivos_do_Score__c"), _leads,
        "AUC de 0,716 no teste; ligar para os 20% de maior score alcança 41,5% das conversões.",
        "O score é a chance na entrada do lead. Lead aberto há mais de 60 dias tem menos chance do que o score diz.",
    ),
    "churn": Fonte(
        "churn", "Churn (projeto 15)", "churn-prediction", "v1.0.0", "lista_de_retencao.csv",
        "14c7dd0949d9ecbd007e10771861c580c88699bc3201d5accd0ec4fe0c53fb43", date(2026, 12, 2),
        ("ID_NovaTech__c", "Contatar", "Chance_3m", "MRR", "Valor_esperado", "Chamados_180", "Atrasos_180", "Meses_de_casa"), _churn,
        "AUC de 0,685 no teste: o sinal é fraco. A lista marca 64 clientes para contatar.",
        "O lucro da lista não pode ser prometido: o intervalo passa pelo zero, e depende de o contato segurar 14,3% de quem ia sair.",
    ),
    "cross": Fonte(
        "cross", "Cross-sell (projeto 18)", "cross-sell-recommender", "v1.0.0", "ofertas_por_cliente.csv",
        "5cf946ca908e9c40b856ae81a69b0729614c95e9ca0c1cbdc1015f2f7f24165e", date(2026, 12, 3),
        ("ID_NovaTech__c", "Oferta_1", "Preco_1", "Oferta_2", "Preco_2", "Regras_confirmadas", "MRR_atual"), _cross,
        "4 regras de associação se confirmaram em contas novas; 194 clientes têm oferta apoiada numa delas.",
        "Nenhum modelo provou escolher a próxima oferta melhor do que a popularidade. São sugestões, não previsões.",
    ),
}


@dataclass
class Carga:
    fonte: Fonte
    dados: pd.DataFrame | None
    erros: list[str]
    idade_dias: int

    @property
    def ok(self) -> bool:
        return self.dados is not None

    @property
    def velho(self) -> bool:
        return self.idade_dias > VELHO_DIAS


def sha256(conteudo: bytes) -> str:
    return hashlib.sha256(conteudo).hexdigest()


def validar(fonte: Fonte, conteudo: bytes) -> tuple[pd.DataFrame | None, list[str]]:
    if sha256(conteudo) != fonte.sha256:
        return None, [f"o arquivo não é o da release {fonte.tag} (hash diferente)"]
    d = pd.read_csv(BytesIO(conteudo))
    faltam = [c for c in fonte.colunas if c not in d.columns]
    if faltam:
        return None, [f"faltam as colunas {', '.join(faltam)}"]
    erros = fonte.regras(d)
    return (None if erros else d), erros


def carregar(nome: str, pasta: Path | None = None, hoje: date | None = None) -> Carga:
    fonte = FONTES[nome]
    pasta = pasta or pasta_modelos()
    idade = ((hoje or date.today()) - fonte.publicado).days
    arq = pasta / fonte.arquivo
    if not arq.exists():
        return Carga(fonte, None, [f"arquivo {fonte.arquivo} não encontrado"], idade)
    try:
        d, erros = validar(fonte, arq.read_bytes())
    except Exception as e:  # arquivo corrompido não pode derrubar o cockpit
        d, erros = None, [f"arquivo ilegível: {type(e).__name__}"]
    return Carga(fonte, d, erros, idade)


def baixar(pasta: Path = PASTA) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    for f in FONTES.values():
        with urllib.request.urlopen(f.url, timeout=30) as r:
            conteudo = r.read()
        _, erros = validar(f, conteudo)
        if erros:
            raise SystemExit(f"{f.repo} {f.tag}: {'; '.join(erros)}")
        (pasta / f.arquivo).write_bytes(conteudo)
        print(f"{f.repo} {f.tag} ok")


if __name__ == "__main__" and sys.argv[1:] == ["baixar"]:
    baixar()
