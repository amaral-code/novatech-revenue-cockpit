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
        "previsao", "Previsão de receita (projeto 16)", "sales-forecasting", "v1.1.0", "proximo_trimestre.csv",
        "0afafb758911aa8e0445c5fe160d31f46f2e1fc77a1f0a3abeb1b9714acbc481", date(2026, 12, 10),
        ("serie", "mes", "previsto", "baixo", "alto"), _previsao,
        "Na receita, a reta (deriva) errou 2,6% no teste, empatada com o SARIMA; o intervalo de 80% acertou 12 de 12 meses.",
        "A reta ficou abaixo do real em 10 de 12 meses, mas só 1,1% em média em 11 seeds. "
        "A previsão mensal de vendas errou 39,4% e não é mostrada como número.",
    ),
    "leads": Fonte(
        "leads", "Lead scoring (projeto 14)", "lead-scoring-ml", "v1.1.0", "score_dos_leads.csv",
        "d69f287fb8291f4e19a3eb33b4ba0c334665ff8b280756536666ede62039b3d5", date(2026, 12, 10),
        ("ID_NovaTech__c", "Score_do_Lead__c", "Faixa_do_Score__c", "Motivos_do_Score__c"), _leads,
        "O score é a chance de hoje: lead parado perde chance. Em 6 fotos de 2026, os 20% de cima pegaram 69,0% das conversões.",
        "A chance de hoje usa a demora até converter do treino. Os cortes de faixa são fixos: com o desconto, sobram poucos Quentes.",
    ),
    "churn": Fonte(
        "churn", "Churn (projeto 15)", "churn-prediction", "v1.1.0", "lista_de_retencao.csv",
        "403f1a685cc5732cc6fa93f8941635f3636c5a61524386f02875285df0f20046", date(2026, 12, 10),
        ("ID_NovaTech__c", "Contatar", "Chance_3m", "MRR", "Valor_esperado", "Chamados_180", "Atrasos_180", "Meses_de_casa"), _churn,
        "AUC de 0,685 no teste: o sinal é fraco. A lista marca 165 clientes para contatar; "
        "no teste, ganhou R$ 212 mil (R$ 65 mil a R$ 370 mil).",
        "O ganho supõe que o contato segura 20% de quem ia sair, e ninguém mediu: a lista empata com 9,6%.",
    ),
    "cross": Fonte(
        "cross", "Cross-sell (projeto 18)", "cross-sell-recommender", "v1.1.0", "ofertas_por_cliente.csv",
        "6776ccb524cb2ad01f6939e201821b657943d834e5711917ee485c67559cedaa", date(2026, 12, 11),
        ("ID_NovaTech__c", "Oferta_1", "Preco_1", "Oferta_2", "Preco_2", "Regras_confirmadas", "MRR_atual"), _cross,
        "4 regras confirmadas em contas novas, mostradas só no sentido em que valem; 121 clientes têm oferta apoiada numa delas.",
        "A ordem das ofertas é do item a item, escolhido contra a verdade do gerador; "
        "o teste real (54 expansões) não o separou da popularidade.",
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
