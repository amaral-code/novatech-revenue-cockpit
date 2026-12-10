"""Login com senha em hash bcrypt e bloqueio depois de 5 erros seguidos."""
import os
import threading
import time
import tomllib
from collections.abc import Callable, Mapping

import bcrypt

from cockpit.contratos import RAIZ
from cockpit.dados import Usuario

MAX_ERROS = 5
BLOQUEIO_S = 15 * 60
DEMO = RAIZ / "config" / "usuarios_demo.toml"

# Contado no processo do servidor, e não na sessão: abrir outra aba não zera os erros.
_erros: dict[str, tuple[int, float]] = {}
_trava = threading.Lock()


def carregar_usuarios(secrets: Mapping | None = None) -> dict[str, dict]:
    """Ordem: st.secrets["usuarios"]; a variável COCKPIT_USUARIOS (TOML, no container); os usuários de demonstração."""
    if secrets and "usuarios" in secrets:
        return {k: dict(v) for k, v in secrets["usuarios"].items()}
    if os.environ.get("COCKPIT_USUARIOS"):
        return tomllib.loads(os.environ["COCKPIT_USUARIOS"])["usuarios"]
    return tomllib.loads(DEMO.read_text(encoding="utf-8"))["usuarios"]


def hash_de(senha: str) -> str:
    return bcrypt.hashpw(senha.encode(), bcrypt.gensalt(rounds=12)).decode()


def bloqueado_ate(login: str, agora: Callable[[], float] = time.time) -> float | None:
    with _trava:
        n, ate = _erros.get(login, (0, 0.0))
    return ate if n >= MAX_ERROS and ate > agora() else None


def entrar(login: str, senha: str, usuarios: dict[str, dict], agora: Callable[[], float] = time.time) -> tuple[Usuario | None, str]:
    login = login.strip().lower()
    if bloqueado_ate(login, agora):
        return None, "bloqueado"
    u = usuarios.get(login)
    # compara com um hash qualquer quando o usuário não existe, para o tempo de resposta não revelar quem existe
    alvo = u["senha_hash"] if u else "$2b$12$Q7Mdyu6qul.Vk4p6RC.khemUE6sjsCBvdmjoPlArCWAYcCy7Fp3ke"
    ok = bcrypt.checkpw(senha.encode(), alvo.encode()) if senha else False
    with _trava:
        if ok and u:
            _erros.pop(login, None)
            return Usuario(login, u["nome"], u["papel"], u.get("regiao"), u.get("rep_id")), "ok"
        n, _ = _erros.get(login, (0, 0.0))
        n = 0 if n >= MAX_ERROS else n  # depois de um bloqueio vencido, recomeça a contagem
        _erros[login] = (n + 1, agora() + BLOQUEIO_S)
        return None, "bloqueado" if n + 1 >= MAX_ERROS else "senha"
