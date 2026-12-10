"""streamlit run app.py: cockpit de receita da NovaTech."""
import time

import streamlit as st

from cockpit import auth, paginas
from cockpit import dados as D
from cockpit.registro import registrar

st.set_page_config(page_title="Cockpit de receita · NovaTech", page_icon="📈", layout="wide")


def _secrets():
    try:
        return {"usuarios": st.secrets["usuarios"]} if "usuarios" in st.secrets else None
    except Exception:  # sem secrets.toml: usuários de demonstração
        return None


def tela_de_login() -> None:
    st.title("Cockpit de receita · NovaTech")
    st.caption("Dados sintéticos do ecossistema NovaTech. Usuários de demonstração no README do repositório.")
    with st.form("login"):
        login = st.text_input("Usuário")
        senha = st.text_input("Senha", type="password")
        enviar = st.form_submit_button("Entrar")
    if enviar:
        u, motivo = auth.entrar(login, senha, auth.carregar_usuarios(_secrets()))
        registrar("login", usuario=login.strip().lower(), resultado=motivo)
        if u:
            st.session_state["usuario"] = u
            st.rerun()
        elif motivo == "bloqueado":
            st.error(f"Usuário bloqueado por {auth.BLOQUEIO_S // 60} minutos depois de {auth.MAX_ERROS} tentativas erradas.")
        else:
            st.error("Usuário ou senha incorretos.")


def barra_lateral(u: D.Usuario) -> D.Filtro:
    st.sidebar.markdown(f"**{u.nome}** · {paginas.escopo_texto(u)}")
    regioes, reps = D.opcoes(u)
    sel_reg = st.sidebar.multiselect("Região", regioes, placeholder="Todas") if len(regioes) > 1 else []
    reps_vis = reps[reps.regiao.isin(sel_reg)] if sel_reg else reps
    rotulo = dict(zip(reps_vis.rep_id, reps_vis.vendedor, strict=True))
    sel_rep = st.sidebar.multiselect("Vendedor", list(rotulo), format_func=rotulo.get, placeholder="Todos") if len(rotulo) > 1 else []
    # ?vendedor=REP-... na URL também só estreita: fora do escopo, a tela fica vazia
    pedido = st.query_params.get("vendedor")
    if pedido:
        sel_rep = [*sel_rep, pedido]
    if st.sidebar.button("Sair"):
        registrar("logout", usuario=u.login)
        st.session_state.clear()
        st.rerun()
    return D.Filtro(tuple(sel_reg), tuple(sel_rep))


def rodar_pagina(nome: str, funcao) -> None:
    def _pagina():
        t = time.perf_counter()
        funcao()
        registrar("pagina", usuario=st.session_state["usuario"].login, pagina=nome, ms=round((time.perf_counter() - t) * 1000, 1))
    _pagina.__name__ = funcao.__name__
    return _pagina


if "usuario" not in st.session_state:
    tela_de_login()
else:
    usuario = st.session_state["usuario"]
    st.session_state["filtro"] = barra_lateral(usuario)
    nav = st.navigation([st.Page(rodar_pagina(n, f), title=n, url_path=f.__name__) for n, f in paginas.PAGINAS.items()])
    nav.run()
