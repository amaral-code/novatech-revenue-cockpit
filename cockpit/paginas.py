"""As 6 páginas do cockpit. Cada painel de modelo mostra a versão, a data, o resultado e o limite do modelo."""
import plotly.graph_objects as go
import streamlit as st

from cockpit import dados as D
from cockpit.contratos import Carga

AZUL, LARANJA, CINZA, TEXTO2 = "#257de0", "#f47230", "#9c9c9c", "#666666"


def reais(v: float, casas: int = 0) -> str:
    s = f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def mil(v: float) -> str:
    return f"R$ {v / 1e6:.2f} mi".replace(".", ",") if abs(v) >= 1e6 else f"R$ {v / 1e3:.0f} mil"


def selo(c: Carga) -> None:
    """Versão, idade e, se houver, o problema do arquivo do modelo."""
    f = c.fonte
    texto = f"[{f.projeto}]({f.pagina}) · release {f.tag} de {f.publicado:%d/%m/%Y}"
    if not c.ok:
        st.error(f"Painel indisponível: {'; '.join(c.erros)}. {texto}")
    elif c.velho:
        st.warning(f"Dados de {f.publicado:%d/%m/%Y}, há {c.idade_dias} dias. {texto}")
    else:
        st.caption(texto)


def limite(c: Carga) -> None:
    with st.expander("O que o modelo garante e o que não garante"):
        st.markdown(f"**Resultado:** {c.fonte.resultado}\n\n**Limite:** {c.fonte.limite}")


def _contexto() -> tuple[D.Usuario, D.Filtro]:
    return st.session_state["usuario"], st.session_state["filtro"]


def visao_geral() -> None:
    u, f = _contexto()
    v = D.visao_geral(u, f)
    st.title("Visão geral")
    st.caption(f"Pipeline, leads e clientes até {D.DATA_REF:%d/%m/%Y} · escopo: {escopo_texto(u)}")
    c1, c2, c3 = st.columns(3)
    if "previsao" in v:
        p = v["previsao"]
        c1.metric("Receita do trimestre", mil(p["previsto"]), help="Dez/2026 a fev/2027, empresa toda (projeto 16)")
        c1.caption(f"intervalo de 80%: {mil(p['baixo'])} a {mil(p['alto'])} · tende a ficar baixa")
    else:
        c1.error("Previsão indisponível")
    pp = v["pipeline"]
    c2.metric("Pipeline aberto", mil(pp["aberto"]), help="Oportunidades abertas no escopo")
    c2.caption(f"{mil(pp['ponderado'])} pela taxa histórica de cada etapa · {pp['n']} oportunidades")
    if "leads" in v:
        ld = v["leads"]
        c3.metric("Leads quentes", ld["quentes"], help="Faixa Quente do lead scoring (projeto 14)")
        c3.caption(f"{ld['parados']} parados há mais de {D.PARADO_DIAS} dias")
    else:
        c3.error("Score dos leads indisponível")
    c4, c5, _ = st.columns(3)
    if "risco" in v:
        r = v["risco"]
        c4.metric("Receita mensal em risco", mil(r["mrr"]), help="MRR dos clientes que a lista de churn manda contatar (projeto 15)")
        c4.caption(f"{r['contatar']} clientes para contatar")
    else:
        c4.error("Lista de churn indisponível")
    if "cross" in v:
        x = v["cross"]
        c5.metric("Cross-sell por mês", mil(x["potencial"]), help="Soma das ofertas sugeridas (projeto 18)")
        c5.caption(f"{x['clientes']} clientes, {x['com_regra']} com regra confirmada")
    else:
        c5.error("Ofertas indisponíveis")
    st.subheader("Quem precisa de atenção")
    a = v["atencao"]
    st.dataframe(a.rename(columns={"vendedor": "Vendedor", "regiao": "Região", "pipeline_ponderado": "Pipeline ponderado",
                                   "quentes_parados": "Quentes parados", "mrr_em_risco": "MRR em risco"}).drop(columns="rep_id"),
                 hide_index=True, width="stretch",
                 column_config={"Pipeline ponderado": st.column_config.NumberColumn("Pipeline ponderado (R$)", format="localized"),
                                "MRR em risco": st.column_config.NumberColumn("MRR em risco (R$)", format="localized")})
    st.caption("Ordem: mais leads quentes parados primeiro; no empate, menos pipeline ponderado.")
    for c in v["cargas"].values():
        if not c.ok or c.velho:
            selo(c)


def previsao() -> None:
    c = D.cargas()["previsao"]
    st.title("Previsão de receita")
    selo(c)
    if not c.ok:
        return
    d = c.dados[c.dados.serie == "receita"]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=list(d.mes) + list(d.mes[::-1]), y=list(d.alto) + list(d.baixo[::-1]), fill="toself",
                             fillcolor="rgba(37,125,224,0.15)", line={"width": 0}, name="intervalo de 80%", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=d.mes, y=d.previsto, mode="lines+markers", line={"color": AZUL, "width": 2}, marker={"size": 9},
                             name="previsto", hovertemplate="%{x}: R$ %{y:,.0f}<extra></extra>"))
    fig.update_layout(height=360, margin={"l": 10, "r": 10, "t": 10, "b": 10}, yaxis_title="receita do mês (R$)",
                      legend={"orientation": "h", "y": 1.08}, plot_bgcolor="white")
    fig.update_yaxes(gridcolor="#eeeeee", rangemode="tozero")
    st.plotly_chart(fig, width="stretch")
    st.dataframe(d[["mes", "previsto", "baixo", "alto"]], hide_index=True, width="stretch",
                 column_config={"mes": "mês", **{k: st.column_config.NumberColumn(f"{k} (R$)", format="localized")
                                                 for k in ["previsto", "baixo", "alto"]}})
    st.info("A previsão é da empresa toda: o projeto 16 não prevê por vendedor nem por região.")
    limite(c)


def pipeline() -> None:
    u, f = _contexto()
    st.title("Pipeline aberto")
    o = D.aplicar_escopo(D.oportunidades(), u, f)
    if o.empty:
        st.info("Nenhuma oportunidade aberta no seu escopo.")
        return
    e = o.groupby("stage").agg(aberto=("amount", "sum"), ponderado=("ponderado", "sum"), n=("amount", "size")).reindex(D.ETAPAS).fillna(0)
    fig = go.Figure()
    fig.add_bar(y=e.index, x=e.aberto, orientation="h", name="aberto", marker_color=CINZA, hovertemplate="R$ %{x:,.0f}<extra></extra>")
    fig.add_bar(y=e.index, x=e.ponderado, orientation="h", name="pela taxa histórica", marker_color=AZUL,
                hovertemplate="R$ %{x:,.0f}<extra></extra>")
    fig.update_layout(barmode="group", height=320, margin={"l": 10, "r": 10, "t": 10, "b": 10}, plot_bgcolor="white",
                      yaxis={"autorange": "reversed"}, legend={"orientation": "h", "y": 1.1})
    fig.update_xaxes(gridcolor="#eeeeee")
    st.plotly_chart(fig, width="stretch")
    st.caption("Taxa histórica: das oportunidades fechadas que passaram pela etapa, quantas foram ganhas "
               "(Qualificação 39%, Descoberta 48%, Proposta 61%, Negociação 81%).")
    t = o.sort_values("ponderado", ascending=False)[["conta", "vendedor", "regiao", "stage", "amount", "ponderado", "dias_aberta",
                                                     "expected_close_date"]]
    st.dataframe(t, hide_index=True, width="stretch",
                 column_config={"amount": st.column_config.NumberColumn("valor (R$)", format="localized"),
                                "ponderado": st.column_config.NumberColumn("ponderado (R$)", format="localized"),
                                "regiao": "região", "stage": "etapa", "dias_aberta": "dias aberta",
                                "expected_close_date": st.column_config.DateColumn("fechamento previsto", format="DD/MM/YYYY")})


def leads() -> None:
    u, f = _contexto()
    c = D.cargas()["leads"]
    st.title("Leads quentes")
    selo(c)
    ld = D.aplicar_escopo(D.leads(c), u, f)
    if not c.ok:
        st.dataframe(ld[["lead_id", "company", "vendedor", "dias_aberto"]], hide_index=True, width="stretch")
        return
    faixas = st.segmented_control("Faixa", ["Quente", "Morno", "Frio"], default="Quente", selection_mode="single") or "Quente"
    t = ld[ld.faixa == faixas]
    st.caption(f"{len(t)} leads · {int(t.parado.sum())} abertos há mais de {D.PARADO_DIAS} dias (o score vale menos)")
    st.dataframe(t[["score", "company", "vendedor", "regiao", "dias_aberto", "parado", "motivos"]], hide_index=True,
                 width="stretch",
                 column_config={"score": st.column_config.ProgressColumn("score", min_value=0, max_value=100, format="%d"),
                                "company": "empresa", "dias_aberto": "dias aberto", "regiao": "região"})
    limite(c)


def risco() -> None:
    u, f = _contexto()
    c = D.cargas()["churn"]
    st.title("Clientes em risco")
    selo(c)
    if not c.ok:
        return
    r = D.aplicar_escopo(D.risco(c), u, f)
    so = st.toggle("Só quem a lista manda contatar", value=True)
    if so:
        r = r[r.Contatar == "sim"]
    st.caption(f"{len(r)} clientes · {mil(r.MRR.sum())} de receita mensal")
    st.dataframe(r[["conta", "vendedor", "regiao", "Chance_3m", "MRR", "Valor_esperado", "Chamados_180", "Atrasos_180"]],
                 hide_index=True, width="stretch",
                 column_config={"Chance_3m": st.column_config.NumberColumn("chance em 3 meses", format="percent"),
                                "MRR": st.column_config.NumberColumn("MRR (R$)", format="localized"), "regiao": "região",
                                "Valor_esperado": st.column_config.NumberColumn("valor esperado do contato (R$)", format="localized"),
                                "Chamados_180": "chamados em 180 dias", "Atrasos_180": "atrasos em 180 dias"})
    limite(c)


def crosssell() -> None:
    u, f = _contexto()
    c = D.cargas()["cross"]
    st.title("Cross-sell")
    selo(c)
    if not c.ok:
        return
    x = D.aplicar_escopo(D.cross(c), u, f)
    so = st.toggle("Só ofertas com regra confirmada", value=False)
    if so:
        x = x[x.Regras_confirmadas.notna()]
    st.caption(f"{len(x)} clientes · {mil(x.potencial_mensal.sum())} por mês se todos aceitarem")
    st.dataframe(x[["conta", "vendedor", "regiao", "Oferta_1", "Preco_1", "Oferta_2", "Preco_2", "Regras_confirmadas", "MRR_atual"]],
                 hide_index=True, width="stretch",
                 column_config={"Preco_1": st.column_config.NumberColumn("preço 1 (R$)", format="localized"),
                                "Preco_2": st.column_config.NumberColumn("preço 2 (R$)", format="localized"),
                                "MRR_atual": st.column_config.NumberColumn("MRR atual (R$)", format="localized"),
                                "Oferta_1": "oferta 1", "Oferta_2": "oferta 2", "Regras_confirmadas": "regra confirmada",
                                "regiao": "região"})
    limite(c)


def escopo_texto(u: D.Usuario) -> str:
    return {"diretoria": "empresa toda", "gerente": f"região {u.regiao}", "vendedor": f"carteira de {u.nome}"}.get(u.papel, "")


PAGINAS = {"Visão geral": visao_geral, "Previsão": previsao, "Pipeline": pipeline, "Leads quentes": leads,
           "Clientes em risco": risco, "Cross-sell": crosssell}
