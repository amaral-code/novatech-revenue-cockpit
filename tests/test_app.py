"""O app de ponta a ponta no AppTest: login, as 6 páginas para cada papel e o filtro pela URL."""
import json

import pytest
from streamlit.testing.v1 import AppTest

from cockpit import auth, paginas
from cockpit import dados as D

USUARIOS = {
    "diretoria": D.Usuario("diretoria", "Diretoria", "diretoria"),
    "gerente": D.Usuario("gerente.norte", "Gerência Norte", "gerente", regiao="Norte"),
    "vendedor": D.Usuario("vendedor.lunna", "Lunna Sampaio", "vendedor", regiao="Sul", rep_id="REP-000004"),
}


def pagina(nome: str, u: D.Usuario, filtro: D.Filtro | None = None) -> AppTest:
    at = AppTest.from_file("uma_pagina.py", default_timeout=60)
    at.session_state["usuario"], at.session_state["filtro"], at.session_state["pagina"] = u, filtro or D.Filtro(), nome
    return at.run()


@pytest.mark.parametrize("papel", list(USUARIOS))
@pytest.mark.parametrize("nome", list(paginas.PAGINAS))
def test_toda_pagina_abre_para_todo_papel(nome, papel):
    at = pagina(nome, USUARIOS[papel])
    assert not at.exception and not at.error


def test_visao_geral_responde_as_6_perguntas():
    at = pagina("Visão geral", USUARIOS["diretoria"])
    assert len(at.metric) == 5 and len(at.dataframe) == 1  # 5 números + a tabela de quem precisa de atenção
    assert [m.value for m in at.metric] == ["R$ 2,91 mi", "R$ 2,29 mi", "20", "R$ 539 mil", "R$ 510 mil"]


def test_login_e_registro_sem_senha(tmp_path, monkeypatch):
    auth._erros.clear()
    log = tmp_path / "eventos.jsonl"
    monkeypatch.setattr("cockpit.registro.ARQUIVO", log)
    at = AppTest.from_file("../app.py", default_timeout=60).run()
    at.text_input[0].input("vendedor.lunna")
    at.text_input[1].input("demo-vendedor")
    at.button[0].click().run()
    assert not at.exception
    assert at.session_state["usuario"].rep_id == "REP-000004"
    texto = log.read_text(encoding="utf-8")
    assert "demo-vendedor" not in texto
    eventos = [json.loads(linha) for linha in texto.splitlines()]
    assert eventos[0] == {**eventos[0], "evento": "login", "resultado": "ok"}
    assert any(e["evento"] == "pagina" and e["ms"] > 0 for e in eventos)


def test_id_de_outro_vendedor_na_url_nao_abre_nada():
    auth._erros.clear()
    at = AppTest.from_file("../app.py", default_timeout=60)
    at.session_state["usuario"] = USUARIOS["vendedor"]
    at.query_params["vendedor"] = "REP-000001"
    at.run()
    assert not at.exception
    assert at.session_state["filtro"].reps == ("REP-000001",)
    assert [m.value for m in at.metric][1:3] == ["R$ 0 mil", "0"]


def test_sem_o_score_a_visao_geral_avisa_em_vez_de_mostrar_zero(tmp_path, monkeypatch):
    import shutil

    from cockpit.contratos import FONTES, PASTA
    for f in FONTES.values():
        if f.nome != "leads":
            shutil.copy(PASTA / f.arquivo, tmp_path)
    monkeypatch.setenv("COCKPIT_MODELOS", str(tmp_path))
    at = pagina("Visão geral", USUARIOS["diretoria"])
    assert not at.exception
    assert "Leads quentes" not in [m.label for m in at.metric]
    assert any("Score dos leads indisponível" in e.value for e in at.error)


@pytest.mark.xfail(strict=True, reason="achado: com o lead scoring v1.1.0, nenhum Quente fica parado")
def test_ordem_de_atencao_ainda_separa_vendedores():
    a = D.atencao(USUARIOS["diretoria"])
    assert a.filter(like="quentes").iloc[:, 0].gt(0).any()
