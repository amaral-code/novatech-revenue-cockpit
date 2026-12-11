"""Camada de dados: junta CRM e modelos, e aplica o escopo do usuário antes de qualquer tela."""
import os
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

import pandas as pd

from cockpit.contratos import RAIZ, Carga, carregar, pasta_modelos

CRM = RAIZ / "dados" / "crm"
DATA_REF = date(2026, 11, 30)  # último dia do gerador
PARADO_DIAS = 60  # coluna informativa: desde o lead scoring v1.1.0, o score já desconta o tempo aberto
ETAPAS = ["Qualificação", "Descoberta", "Proposta", "Negociação"]


@dataclass(frozen=True)
class Usuario:
    login: str
    nome: str
    papel: str  # diretoria, gerente ou vendedor
    regiao: str | None = None
    rep_id: str | None = None


@dataclass(frozen=True)
class Filtro:
    """O que a pessoa escolheu na barra lateral. Só estreita o escopo, nunca o alarga."""
    regioes: tuple[str, ...] = ()
    reps: tuple[str, ...] = ()


@lru_cache
def reps() -> pd.DataFrame:
    return pd.read_csv(CRM / "sales_reps.csv").rename(columns={"name": "vendedor", "region": "regiao"})


@lru_cache
def contas() -> pd.DataFrame:
    c = pd.read_csv(CRM / "accounts.csv").rename(columns={"owner_rep_id": "rep_id", "name": "conta"})
    return c.merge(reps(), on="rep_id", how="left")


@lru_cache
def oportunidades() -> pd.DataFrame:
    o = pd.read_csv(CRM / "opportunities.csv", parse_dates=["created_date", "expected_close_date"])
    taxa = pd.read_csv(CRM / "taxa_por_etapa.csv").set_index("etapa").taxa
    o = o.merge(contas()[["account_id", "conta"]], on="account_id", how="left").merge(reps(), on="rep_id", how="left")
    o["taxa_historica"] = o.stage.map(taxa)
    o["ponderado"] = (o.amount * o.taxa_historica).round(0)
    o["dias_aberta"] = (pd.Timestamp(DATA_REF) - o.created_date).dt.days
    return o


@lru_cache
def _cargas(hoje: date, pasta: str) -> dict[str, Carga]:
    return {n: carregar(n, pasta=Path(pasta), hoje=hoje) for n in ("previsao", "leads", "churn", "cross")}


def cargas(hoje: date | None = None) -> dict[str, Carga]:
    """Os arquivos são lidos uma vez por dia e por pasta. COCKPIT_HOJE simula outra data."""
    if hoje is None:
        hoje = date.fromisoformat(os.environ["COCKPIT_HOJE"]) if "COCKPIT_HOJE" in os.environ else date.today()
    return _cargas(hoje, str(pasta_modelos()))


def leads(carga: Carga) -> pd.DataFrame:
    base = pd.read_csv(CRM / "leads.csv", parse_dates=["created_date"]).rename(columns={"owner_rep_id": "rep_id"})
    base = base.merge(reps(), on="rep_id", how="left")
    base["dias_aberto"] = (pd.Timestamp(DATA_REF) - base.created_date).dt.days
    base["parado"] = base.dias_aberto > PARADO_DIAS
    if not carga.ok:
        return base.assign(score=pd.NA, faixa=pd.NA, motivos=pd.NA)
    s = carga.dados.rename(columns={"ID_NovaTech__c": "lead_id", "Score_do_Lead__c": "score", "Faixa_do_Score__c": "faixa",
                                    "Motivos_do_Score__c": "motivos"})
    return base.merge(s, on="lead_id", how="left").sort_values("score", ascending=False)


def risco(carga: Carga) -> pd.DataFrame:
    if not carga.ok:
        return pd.DataFrame()
    r = carga.dados.rename(columns={"ID_NovaTech__c": "account_id"})
    r["Valor_esperado"] = r.Valor_esperado.round(0)
    return r.merge(contas(), on="account_id", how="left").sort_values("Valor_esperado", ascending=False)


def cross(carga: Carga) -> pd.DataFrame:
    if not carga.ok:
        return pd.DataFrame()
    c = carga.dados.rename(columns={"ID_NovaTech__c": "account_id"})
    c["potencial_mensal"] = c.Preco_1 + c.Preco_2.fillna(0)
    return c.merge(contas(), on="account_id", how="left").sort_values("potencial_mensal", ascending=False)


def aplicar_escopo(df: pd.DataFrame, u: Usuario, filtro: Filtro = Filtro()) -> pd.DataFrame:
    """Diretoria vê tudo; gerente, a sua região; vendedor, o que é dele. Depois, o filtro só estreita."""
    if df.empty:
        return df
    if u.papel == "diretoria":
        out = df
    elif u.papel == "gerente":
        out = df[df.regiao == u.regiao]
    elif u.papel == "vendedor":
        out = df[df.rep_id == u.rep_id]
    else:
        return df.iloc[0:0]
    if filtro.regioes:
        out = out[out.regiao.isin(filtro.regioes)]
    if filtro.reps:
        out = out[out.rep_id.isin(filtro.reps)]
    return out


def opcoes(u: Usuario) -> tuple[list[str], pd.DataFrame]:
    """Regiões e vendedores que o usuário pode escolher no filtro."""
    r = aplicar_escopo(reps(), u)
    return sorted(r.regiao.unique()), r.sort_values("vendedor")


def visao_geral(u: Usuario, filtro: Filtro = Filtro(), hoje: date | None = None) -> dict:
    """As 6 perguntas da primeira tela."""
    cg = cargas(hoje)
    out: dict = {"cargas": cg}
    p = cg["previsao"]
    if p.ok:
        rec = p.dados[p.dados.serie == "receita"]
        out["previsao"] = {"previsto": rec.previsto.sum(), "baixo": rec.baixo.sum(), "alto": rec.alto.sum(),
                           "meses": list(rec.mes)}
    op = aplicar_escopo(oportunidades(), u, filtro)
    out["pipeline"] = {"aberto": op.amount.sum(), "ponderado": op.ponderado.sum(), "n": len(op)}
    if cg["leads"].ok:  # sem o score, "0 leads quentes" seria um número falso: o card vira aviso
        ld = aplicar_escopo(leads(cg["leads"]), u, filtro)
        quentes = ld[ld.faixa == "Quente"]
        out["leads"] = {"quentes": len(quentes), "parados": int(quentes.parado.sum()), "abertos": len(ld)}
    rk = aplicar_escopo(risco(cg["churn"]), u, filtro)
    if not rk.empty:
        contatar = rk[rk.Contatar == "sim"]
        out["risco"] = {"contatar": len(contatar), "mrr": contatar.MRR.sum(), "esperado": contatar.Valor_esperado.sum()}
    cx = aplicar_escopo(cross(cg["cross"]), u, filtro)
    if not cx.empty:
        out["cross"] = {"clientes": len(cx), "potencial": cx.potencial_mensal.sum(),
                        "com_regra": int(cx.Regras_confirmadas.notna().sum())}
    out["atencao"] = atencao(u, filtro, hoje)
    return out


def atencao(u: Usuario, filtro: Filtro = Filtro(), hoje: date | None = None) -> pd.DataFrame:
    """Por vendedor: leads quentes na fila, pipeline ponderado e receita mensal em risco.

    Até o lead scoring v1.0.0, a 1ª chave era "quentes parados". Na v1.1.0 o score desconta o tempo aberto, e nenhum
    Quente passa de 60 dias: a chave ficou 0 para os 15 vendedores. Agora é o número de Quentes na fila.
    """
    cg = cargas(hoje)
    base = aplicar_escopo(reps(), u, filtro)[["rep_id", "vendedor", "regiao"]].set_index("rep_id")
    base["pipeline_ponderado"] = aplicar_escopo(oportunidades(), u, filtro).groupby("rep_id").ponderado.sum()
    ordem = ["pipeline_ponderado"]
    if cg["leads"].ok:
        ld = aplicar_escopo(leads(cg["leads"]), u, filtro)
        base["quentes"] = ld[ld.faixa == "Quente"].groupby("rep_id").size()
        ordem = ["quentes", *ordem]
    rk = aplicar_escopo(risco(cg["churn"]), u, filtro)
    if not rk.empty:
        base["mrr_em_risco"] = rk[rk.Contatar == "sim"].groupby("rep_id").MRR.sum()
    return base.fillna(0).round(0).sort_values(ordem, ascending=[False] * (len(ordem) - 1) + [True]).reset_index()
