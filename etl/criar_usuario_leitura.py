"""Cria (ou renova) o usuário do painel, que só pode ler o banco (RNF04).

Uso:  python -m etl.criar_usuario_leitura

A senha é sorteada aqui e gravada apenas no .env (DATABASE_URL_LEITURA), que o Git ignora.
Rodar de novo troca a senha: depois disso, atualize também o segredo do painel publicado.
"""

import secrets
import sys

from psycopg import sql
from sqlalchemy.engine import make_url

from etl import config
from etl.carregar import conectar

USUARIO = "painel_leitura"
TABELAS = ["dim_escola", "dim_contexto", "dim_tempo", "fato_desempenho_escolar"]


def gravar_no_env(chave: str, valor: str) -> None:
    arquivo = config.RAIZ / ".env"
    linhas = [x for x in arquivo.read_text(encoding="utf-8").splitlines() if not x.startswith(f"{chave}=")]
    arquivo.write_text("\n".join([*linhas, f"{chave}={valor}"]) + "\n", encoding="utf-8")


def main() -> int:
    url = config.url_banco()
    if not url:
        print("ERRO: defina DATABASE_URL no arquivo .env.")
        return 2
    senha = secrets.token_urlsafe(32)
    usuario = sql.Identifier(USUARIO)
    with conectar(url).begin() as con, con.connection.cursor() as cur:
        existe = cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (USUARIO,)).fetchone()
        comando = "ALTER ROLE {} WITH LOGIN PASSWORD {}" if existe else "CREATE ROLE {} WITH LOGIN PASSWORD {}"
        cur.execute(sql.SQL(comando).format(usuario, sql.Literal(senha)))
        cur.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(usuario))
        cur.execute(sql.SQL("GRANT SELECT ON {} TO {}").format(
            sql.SQL(", ").join(map(sql.Identifier, TABELAS)), usuario))
        # Segunda barreira: as transações desse usuário já começam em modo somente leitura.
        cur.execute(sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(usuario))
    leitura = make_url(url).set(username=USUARIO, password=senha)
    gravar_no_env("DATABASE_URL_LEITURA", leitura.render_as_string(hide_password=False))
    print(f"Usuário {USUARIO} {'atualizado' if existe else 'criado'}. Conexão gravada no .env (não exibida).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
