from pathlib import Path

import pytest

from cockpit import auth


@pytest.fixture(autouse=True)
def limpa():
    auth._erros.clear()
    yield
    auth._erros.clear()


US = auth.carregar_usuarios()


def test_arquivo_de_usuarios_so_guarda_hash():
    texto = Path(auth.DEMO).read_text(encoding="utf-8")
    assert "demo-diretoria" not in texto and texto.count("$2b$12$") == 3


def test_senha_certa_entra_e_errada_nao():
    assert auth.entrar("diretoria", "demo-diretoria", US)[1] == "ok"
    assert auth.entrar("diretoria", "errada", US) == (None, "senha")
    assert auth.entrar("ninguem", "demo-diretoria", US) == (None, "senha")
    assert auth.entrar("diretoria", "", US) == (None, "senha")


def test_cinco_erros_bloqueiam_ate_a_senha_certa_por_15_minutos():
    t = [1000.0]
    relogio = lambda: t[0]  # noqa: E731
    for _ in range(4):
        assert auth.entrar("diretoria", "x", US, relogio)[1] == "senha"
    assert auth.entrar("diretoria", "x", US, relogio)[1] == "bloqueado"
    assert auth.entrar("diretoria", "demo-diretoria", US, relogio)[1] == "bloqueado"
    t[0] += auth.BLOQUEIO_S - 1
    assert auth.entrar("diretoria", "demo-diretoria", US, relogio)[1] == "bloqueado"
    t[0] += 2
    assert auth.entrar("diretoria", "demo-diretoria", US, relogio)[1] == "ok"


def test_acerto_zera_a_contagem():
    for _ in range(4):
        auth.entrar("diretoria", "x", US)
    auth.entrar("diretoria", "demo-diretoria", US)
    assert auth.entrar("diretoria", "x", US)[1] == "senha"


def test_secrets_substituem_os_usuarios_de_demo():
    s = {"usuarios": {"ana": {"nome": "Ana", "papel": "diretoria", "senha_hash": auth.hash_de("s3nha")}}}
    us = auth.carregar_usuarios(s)
    assert set(us) == {"ana"} and auth.entrar("ana", "s3nha", us)[1] == "ok"


def test_variavel_de_ambiente_substitui_os_usuarios_de_demo(monkeypatch):
    h = auth.hash_de("outra")
    monkeypatch.setenv("COCKPIT_USUARIOS", f'[usuarios.bia]\nnome = "Bia"\npapel = "gerente"\nregiao = "Sul"\nsenha_hash = "{h}"\n')
    us = auth.carregar_usuarios()
    assert set(us) == {"bia"} and auth.entrar("bia", "outra", us)[0].regiao == "Sul"
