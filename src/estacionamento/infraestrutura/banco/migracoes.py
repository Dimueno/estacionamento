"""Migrações do banco entre versões do esquema (preservam os dados existentes)."""

from __future__ import annotations

import sqlite3

from .esquema import ESQUEMA


def migrar_1_para_2(conexao: sqlite3.Connection) -> None:
    """v1 -> v2: mensalistas viram clientes (com veículo e plano), tickets e caixas ganham colunas.

    Os ids são preservados (cliente.id = mensalista.id), então os tickets antigos continuam ligados.
    O caixa único vira um caixa aberto por usuário.
    """
    conexao.execute("PRAGMA foreign_keys = OFF")        # precisa ficar fora da transação
    try:
        conexao.execute("BEGIN")
        comandos = [
            # estrutura nova (somente o que ainda não existe)
            *[c for c in _comandos(ESQUEMA) if c.lstrip().upper().startswith(("CREATE TABLE IF NOT EXISTS CLIENTES",
                                                                              "CREATE TABLE IF NOT EXISTS VEICULOS"))],
            """INSERT INTO clientes (id, nome, telefone, sexo, ativo, plano_nome, plano_valor_centavos,
                                    plano_dia_vencimento, plano_proximo_vencimento)
               SELECT id, nome, telefone, 'NAO_INFORMADO', ativo,
                      CASE WHEN ativo = 1 THEN plano END, CASE WHEN ativo = 1 THEN valor_centavos END,
                      CASE WHEN ativo = 1 THEN dia_vencimento END, CASE WHEN ativo = 1 THEN proximo_vencimento END
               FROM mensalistas""",
            "INSERT OR IGNORE INTO veiculos (cliente_id, placa, modelo, cor) SELECT id, placa, modelo, cor FROM mensalistas ORDER BY ativo DESC, id",
            # tickets: reconstrói a tabela com as colunas novas
            """CREATE TABLE tickets_novo (
                id INTEGER PRIMARY KEY AUTOINCREMENT, placa TEXT NOT NULL, modelo TEXT NOT NULL DEFAULT '',
                cor TEXT NOT NULL DEFAULT '',
                tipo_cliente TEXT NOT NULL CHECK (tipo_cliente IN ('HORISTA', 'DIARISTA', 'MENSALISTA')),
                entrada TEXT NOT NULL, saida TEXT, valor_centavos INTEGER, desconto_centavos INTEGER,
                forma_pagamento TEXT, cliente_id INTEGER REFERENCES clientes (id),
                usuario_id INTEGER REFERENCES usuarios (id), saida_usuario_id INTEGER REFERENCES usuarios (id))""",
            """INSERT INTO tickets_novo (id, placa, modelo, cor, tipo_cliente, entrada, saida, valor_centavos,
                                       desconto_centavos, forma_pagamento, cliente_id, usuario_id, saida_usuario_id)
               SELECT id, placa, modelo, cor, tipo_cliente, entrada, saida, valor_centavos,
                      CASE WHEN saida IS NULL THEN NULL ELSE 0 END, forma_pagamento, mensalista_id, usuario_id,
                      CASE WHEN saida IS NULL THEN NULL ELSE usuario_id END
               FROM tickets""",
            "DROP TABLE tickets",
            "ALTER TABLE tickets_novo RENAME TO tickets",
            "CREATE INDEX ix_tickets_placa ON tickets (placa)",
            "CREATE INDEX ix_tickets_entrada ON tickets (entrada)",
            "CREATE INDEX ix_tickets_cliente ON tickets (cliente_id, tipo_cliente, entrada)",
            "CREATE UNIQUE INDEX ux_tickets_placa_aberta ON tickets (placa) WHERE saida IS NULL",
            # caixas: um aberto por usuário + quem fechou
            "DROP INDEX IF EXISTS ux_caixa_unico_aberto",
            "ALTER TABLE caixas ADD COLUMN fechado_por_id INTEGER REFERENCES usuarios (id)",
            "UPDATE caixas SET fechado_por_id = usuario_id WHERE fechado_em IS NOT NULL",
            "CREATE UNIQUE INDEX ux_caixa_aberto_por_usuario ON caixas (usuario_id) WHERE fechado_em IS NULL",
            "DROP TABLE mensalistas",
            "PRAGMA user_version = 2",
        ]
        for comando in comandos:
            conexao.execute(comando)
        conexao.execute("COMMIT")
    except BaseException:
        if conexao.in_transaction:
            conexao.execute("ROLLBACK")
        raise
    finally:
        conexao.execute("PRAGMA foreign_keys = ON")


def _comandos(script: str) -> list[str]:
    return [c.strip() for c in script.split(";") if c.strip()]


def migrar_2_para_3(conexao: sqlite3.Connection) -> None:
    """v2 -> v3: usuários ganham o código de recuperação de senha (guardado só como hash)."""
    colunas = {l[1] for l in conexao.execute("PRAGMA table_info(usuarios)")}
    if "codigo_recuperacao_hash" not in colunas:
        conexao.execute("ALTER TABLE usuarios ADD COLUMN codigo_recuperacao_hash TEXT NOT NULL DEFAULT ''")
    conexao.execute("PRAGMA user_version = 3")


def migrar_4_para_5(conexao: sqlite3.Connection) -> None:
    """v4 -> v5: cadastro salvo de tomadores de nota fiscal e vínculo com as placas."""
    for comando in _comandos(ESQUEMA):
        if "tomadores" in comando or "tomador_placas" in comando:
            conexao.execute(comando)
    # reaproveita quem já pediu nota antes desta versão (a mais recente vence) e liga o cadastro à placa
    import json
    campos = ("nome", "email", "telefone", "cep", "logradouro", "numero", "complemento", "bairro", "cidade", "uf",
              "inscricao_municipal")
    for linha in conexao.execute(
            "SELECT n.tomador_json, t.placa FROM notas_fiscais n JOIN tickets t ON t.id = n.ticket_id "
            "ORDER BY n.id").fetchall():
        dados = json.loads(linha[0])
        doc = dados.get("documento", "")
        if not doc:
            continue
        valores = [dados.get(c, "") for c in campos]
        if conexao.execute("SELECT 1 FROM tomadores WHERE documento=?", (doc,)).fetchone():
            conexao.execute("UPDATE tomadores SET " + ", ".join(f"{c}=?" for c in campos) + " WHERE documento=?",
                            (*valores, doc))
        else:
            conexao.execute("INSERT INTO tomadores (documento, " + ", ".join(campos) + ") VALUES (?,"
                            + ",".join("?" * len(campos)) + ")", (doc, *valores))
        conexao.execute("INSERT INTO tomador_placas (placa, tomador_id) SELECT ?, id FROM tomadores WHERE documento=? "
                        "ON CONFLICT(placa) DO UPDATE SET tomador_id=excluded.tomador_id", (linha[1], doc))
    conexao.execute("PRAGMA user_version = 5")


def migrar_3_para_4(conexao: sqlite3.Connection) -> None:
    """v3 -> v4: CPF do cliente, detalhes do pagamento (troco/autorização/txid) e notas fiscais."""
    def tem(tabela: str, coluna: str) -> bool:
        return coluna in {l[1] for l in conexao.execute(f"PRAGMA table_info({tabela})")}
    if not tem("clientes", "cpf"):
        conexao.execute("ALTER TABLE clientes ADD COLUMN cpf TEXT NOT NULL DEFAULT ''")
    for coluna, definicao in (("valor_recebido_centavos", "INTEGER"), ("troco_centavos", "INTEGER"),
                              ("autorizacao", "TEXT NOT NULL DEFAULT ''"),
                              ("referencia_externa", "TEXT NOT NULL DEFAULT ''")):
        if not tem("pagamentos", coluna):
            conexao.execute(f"ALTER TABLE pagamentos ADD COLUMN {coluna} {definicao}")
    for comando in _comandos(ESQUEMA):
        if "notas_fiscais" in comando or "ux_nota_por_ticket" in comando:
            conexao.execute(comando)
    conexao.execute("PRAGMA user_version = 4")
