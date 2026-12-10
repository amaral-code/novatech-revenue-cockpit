"""Ninguém vê linha de outro dono: os 15 vendedores, as 4 regiões e o filtro da tela."""
import pandas as pd
import pytest

from cockpit import dados as D

REPS = D.reps()


def tabelas() -> dict[str, pd.DataFrame]:
    cg = D.cargas()
    return {"oportunidades": D.oportunidades(), "leads": D.leads(cg["leads"]), "risco": D.risco(cg["churn"]),
            "cross": D.cross(cg["cross"])}


TABELAS = tabelas()


def test_toda_linha_tem_dono_e_regiao():
    for nome, t in TABELAS.items():
        assert t.rep_id.notna().all() and t.regiao.notna().all(), nome


@pytest.mark.parametrize("rep_id", list(REPS.rep_id))
def test_vendedor_ve_so_o_que_e_dele(rep_id):
    u = D.Usuario("v", "v", "vendedor", rep_id=rep_id)
    for nome, t in TABELAS.items():
        vis = D.aplicar_escopo(t, u)
        assert (vis.rep_id == rep_id).all(), nome
        assert len(vis) == (t.rep_id == rep_id).sum(), nome


@pytest.mark.parametrize("regiao", sorted(REPS.regiao.unique()))
def test_gerente_ve_so_a_sua_regiao(regiao):
    u = D.Usuario("g", "g", "gerente", regiao=regiao)
    for nome, t in TABELAS.items():
        vis = D.aplicar_escopo(t, u)
        assert (vis.regiao == regiao).all(), nome
        assert len(vis) == (t.regiao == regiao).sum(), nome


def test_as_carteiras_somam_a_empresa():
    for nome, t in TABELAS.items():
        soma = sum(len(D.aplicar_escopo(t, D.Usuario("v", "v", "vendedor", rep_id=r))) for r in REPS.rep_id)
        assert soma == len(t), nome


def test_filtro_de_outro_vendedor_devolve_zero_linhas():
    u = D.Usuario("v", "v", "vendedor", rep_id="REP-000004")
    for nome, t in TABELAS.items():
        assert D.aplicar_escopo(t, u, D.Filtro(reps=("REP-000001",))).empty, nome


def test_filtro_de_outra_regiao_devolve_zero_linhas():
    u = D.Usuario("g", "g", "gerente", regiao="Norte")
    for nome, t in TABELAS.items():
        assert D.aplicar_escopo(t, u, D.Filtro(regioes=("Sul",))).empty, nome


def test_papel_desconhecido_nao_ve_nada():
    for t in TABELAS.values():
        assert D.aplicar_escopo(t, D.Usuario("x", "x", "estagiario")).empty


def test_opcoes_do_filtro_respeitam_o_papel():
    regioes, reps = D.opcoes(D.Usuario("g", "g", "gerente", regiao="Sul"))
    assert regioes == ["Sul"] and set(reps.regiao) == {"Sul"}
