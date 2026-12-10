from dataclasses import replace
from datetime import date

import pytest

from cockpit.contratos import FONTES, PASTA, carregar, sha256, validar


@pytest.mark.parametrize("nome", list(FONTES))
def test_arquivo_da_release_passa_no_contrato(nome):
    c = carregar(nome, hoje=FONTES[nome].publicado)
    assert c.ok, c.erros
    assert list(c.dados.columns)[: len(c.fonte.colunas)] == list(c.fonte.colunas)


@pytest.mark.parametrize("nome", list(FONTES))
def test_um_byte_trocado_e_recusado(nome):
    f = FONTES[nome]
    conteudo = bytearray((PASTA / f.arquivo).read_bytes())
    conteudo[-2] = ord("9") if conteudo[-2] != ord("9") else ord("8")
    d, erros = validar(f, bytes(conteudo))
    assert d is None and "hash" in erros[0]


def test_coluna_renomeada_e_recusada_mesmo_com_hash_certo():
    f = FONTES["leads"]
    conteudo = (PASTA / f.arquivo).read_bytes().replace(b"Score_do_Lead__c", b"Score", 1)
    d, erros = validar(replace(f, sha256=sha256(conteudo)), conteudo)
    assert d is None and "Score_do_Lead__c" in erros[0]


def test_faixa_impossivel_e_recusada_mesmo_com_hash_certo():
    f = FONTES["churn"]
    linhas = (PASTA / f.arquivo).read_text(encoding="utf-8").splitlines()
    cab = linhas[0].split(",")
    i = cab.index("Chance_3m")
    campos = linhas[1].split(",")
    campos[i] = "1.7"
    linhas[1] = ",".join(campos)
    conteudo = ("\n".join(linhas) + "\n").encode()
    d, erros = validar(replace(f, sha256=sha256(conteudo)), conteudo)
    assert d is None and any("chance" in e for e in erros)


def test_arquivo_ausente_nao_levanta_erro(tmp_path):
    c = carregar("previsao", pasta=tmp_path)
    assert not c.ok and "não encontrado" in c.erros[0]


def test_selo_de_dado_velho_depois_de_45_dias():
    f = FONTES["previsao"]
    assert not carregar("previsao", hoje=date.fromordinal(f.publicado.toordinal() + 45)).velho
    assert carregar("previsao", hoje=date.fromordinal(f.publicado.toordinal() + 46)).velho
