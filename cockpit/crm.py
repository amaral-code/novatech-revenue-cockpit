"""python -m cockpit.crm <pasta do gerador>: copia do gerador só as colunas que o cockpit usa, sem dado pessoal."""
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
COLUNAS = {
    "sales_reps": ["rep_id", "name", "region"],
    "accounts": ["account_id", "name", "industry", "company_size", "state", "owner_rep_id"],
    "opportunities": ["opportunity_id", "account_id", "rep_id", "type", "created_date", "stage", "expected_close_date", "amount"],
    "leads": ["lead_id", "created_date", "company", "industry", "company_size", "seniority", "state", "channel", "owner_rep_id", "status"],
}


def copiar(origem: Path) -> None:
    destino = RAIZ / "dados" / "crm"
    destino.mkdir(parents=True, exist_ok=True)
    for nome, cols in COLUNAS.items():
        d = pd.read_csv(origem / f"{nome}.csv", usecols=cols)[cols]
        if nome == "opportunities":
            d = d[~d.stage.str.startswith("Fechada")]
        if nome == "leads":
            d = d[d.status.isin(["novo", "em_qualificacao"])]
        d.to_csv(destino / f"{nome}.csv", index=False)
        print(nome, len(d))
    taxa_por_etapa(origem).to_csv(destino / "taxa_por_etapa.csv", index=False)


def taxa_por_etapa(origem: Path) -> pd.DataFrame:
    """De todas as oportunidades fechadas que passaram por cada etapa, quantas foram ganhas."""
    h = pd.read_csv(origem / "opportunity_stage_history.csv")
    o = pd.read_csv(origem / "opportunities.csv", usecols=["opportunity_id", "stage"])
    final = o[o.stage.str.startswith("Fechada")].rename(columns={"stage": "final"})
    m = h.merge(final, on="opportunity_id").drop_duplicates(["opportunity_id", "stage"])
    m = m[~m.stage.str.startswith("Fechada")]
    t = m.groupby("stage").agg(fechadas=("opportunity_id", "size"), ganhas=("final", lambda f: int((f == "Fechada Ganha").sum())))
    t["taxa"] = (t.ganhas / t.fechadas).round(4)
    return t.reset_index().rename(columns={"stage": "etapa"})


if __name__ == "__main__":
    copiar(Path(sys.argv[1]))
