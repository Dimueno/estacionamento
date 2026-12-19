"""Repositórios SQLite: implementam as portas definidas no núcleo."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime
from decimal import Decimal

from ...nucleo.entidades import (
    Caixa, Cliente, Configuracao, FormaPagamento, NotaFiscal, OrigemPagamento, Pagamento, Perfil, PlanoMensal,
    Sexo, TabelaPrecos, Ticket, TipoCliente, Tomador, Usuario, Veiculo,
)
from ...nucleo.excecoes import ErroDeRegra
from .conexao import Banco


# --------------------------------------------------------------- conversões
def centavos(valor: Decimal | None) -> int | None:
    return None if valor is None else int((valor * 100).to_integral_value())


def reais(centavos_: int | None) -> Decimal | None:
    return None if centavos_ is None else (Decimal(centavos_) / 100).quantize(Decimal("0.01"))


def _dt(valor: datetime | None) -> str | None:
    return None if valor is None else valor.isoformat(sep=" ", timespec="seconds")


def _para_dt(texto: str | None) -> datetime | None:
    return None if texto is None else datetime.fromisoformat(texto)


def _para_data(texto: str | None) -> date | None:
    return None if texto is None else date.fromisoformat(texto)


class _Base:
    def __init__(self, banco: Banco) -> None:
        self._banco = banco
        self._c = banco.conexao


# ----------------------------------------------------------------- usuários
class RepositorioUsuariosSqlite(_Base):
    @staticmethod
    def _montar(l) -> Usuario:
        return Usuario(
            id=l["id"], login=l["login"], nome=l["nome"], perfil=Perfil(l["perfil"]),
            senha_hash=l["senha_hash"], ativo=bool(l["ativo"]),
            deve_trocar_senha=bool(l["deve_trocar_senha"]),
            codigo_recuperacao_hash=l["codigo_recuperacao_hash"],
        )

    def salvar(self, u: Usuario) -> Usuario:
        dados = (u.login, u.nome, u.perfil.value, u.senha_hash, int(u.ativo), int(u.deve_trocar_senha),
                 u.codigo_recuperacao_hash)
        if u.id is None:
            u.id = self._c.execute(
                "INSERT INTO usuarios (login, nome, perfil, senha_hash, ativo, deve_trocar_senha, "
                "codigo_recuperacao_hash) VALUES (?,?,?,?,?,?,?)", dados).lastrowid
        else:
            self._c.execute(
                "UPDATE usuarios SET login=?, nome=?, perfil=?, senha_hash=?, ativo=?, "
                "deve_trocar_senha=?, codigo_recuperacao_hash=? WHERE id=?", (*dados, u.id))
        return u

    def buscar_por_login(self, login: str) -> Usuario | None:
        l = self._c.execute("SELECT * FROM usuarios WHERE login = ?", (login,)).fetchone()
        return self._montar(l) if l else None

    def listar(self) -> list[Usuario]:
        return [self._montar(l) for l in self._c.execute("SELECT * FROM usuarios ORDER BY nome")]


# ----------------------------------------------------------------- clientes
class RepositorioClientesSqlite(_Base):
    def _montar(self, l) -> Cliente:
        plano = None
        if l["plano_nome"] is not None:
            plano = PlanoMensal(
                plano=l["plano_nome"], valor=reais(l["plano_valor_centavos"]),
                dia_vencimento=l["plano_dia_vencimento"],
                proximo_vencimento=_para_data(l["plano_proximo_vencimento"]),
            )
        veiculos = [Veiculo(id=v["id"], cliente_id=v["cliente_id"], placa=v["placa"], modelo=v["modelo"], cor=v["cor"])
                    for v in self._c.execute("SELECT * FROM veiculos WHERE cliente_id=? ORDER BY id", (l["id"],))]
        return Cliente(
            id=l["id"], nome=l["nome"], data_nascimento=_para_data(l["data_nascimento"]),
            telefone=l["telefone"], email=l["email"], sexo=Sexo(l["sexo"]), ativo=bool(l["ativo"]),
            veiculos=veiculos, plano_mensal=plano, cpf=l["cpf"],
        )

    def salvar(self, c: Cliente) -> Cliente:
        p = c.plano_mensal
        dados = (
            c.nome, _para_texto(c.data_nascimento), c.telefone, c.email, c.sexo.value, int(c.ativo),
            p.plano if p else None, centavos(p.valor) if p else None,
            p.dia_vencimento if p else None, _para_texto(p.proximo_vencimento) if p else None, c.cpf,
        )
        try:
            with self._banco.transacao():
                if c.id is None:
                    c.id = self._c.execute(
                        "INSERT INTO clientes (nome, data_nascimento, telefone, email, sexo, ativo, plano_nome, "
                        "plano_valor_centavos, plano_dia_vencimento, plano_proximo_vencimento, cpf) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?)", dados).lastrowid
                else:
                    self._c.execute(
                        "UPDATE clientes SET nome=?, data_nascimento=?, telefone=?, email=?, sexo=?, ativo=?, "
                        "plano_nome=?, plano_valor_centavos=?, plano_dia_vencimento=?, plano_proximo_vencimento=?, cpf=? "
                        "WHERE id=?", (*dados, c.id))
                self._salvar_veiculos(c)
        except sqlite3.IntegrityError as erro:
            if "veiculos.placa" in str(erro):
                raise ErroDeRegra("Uma das placas já está cadastrada para outro cliente.") from None
            raise
        return c

    def _salvar_veiculos(self, c: Cliente) -> None:
        manter = [v.id for v in c.veiculos if v.id is not None]
        existentes = [l["id"] for l in self._c.execute("SELECT id FROM veiculos WHERE cliente_id=?", (c.id,))]
        for vid in existentes:
            if vid not in manter:
                self._c.execute("DELETE FROM veiculos WHERE id=?", (vid,))
        for v in c.veiculos:
            v.cliente_id = c.id
            if v.id is None:
                v.id = self._c.execute(
                    "INSERT INTO veiculos (cliente_id, placa, modelo, cor) VALUES (?,?,?,?)",
                    (c.id, v.placa, v.modelo, v.cor)).lastrowid
            else:
                self._c.execute("UPDATE veiculos SET placa=?, modelo=?, cor=? WHERE id=?",
                                (v.placa, v.modelo, v.cor, v.id))

    def buscar_por_id(self, cliente_id: int) -> Cliente | None:
        l = self._c.execute("SELECT * FROM clientes WHERE id=?", (cliente_id,)).fetchone()
        return self._montar(l) if l else None

    def buscar_por_placa(self, placa: str) -> Cliente | None:
        l = self._c.execute(
            "SELECT c.* FROM clientes c JOIN veiculos v ON v.cliente_id = c.id WHERE v.placa = ?", (placa,)).fetchone()
        return self._montar(l) if l else None

    def listar(self, apenas_ativos: bool = True, busca: str = "") -> list[Cliente]:
        consulta = "SELECT * FROM clientes WHERE 1=1"
        parametros: list = []
        if apenas_ativos:
            consulta += " AND ativo = 1"
        if busca:
            termo = f"%{busca}%"
            placa = f"%{busca.upper().replace('-', '').replace(' ', '')}%"
            consulta += (" AND (nome LIKE ? OR telefone LIKE ? OR email LIKE ? OR cpf LIKE ? OR id IN "
                         "(SELECT cliente_id FROM veiculos WHERE placa LIKE ?))")
            parametros += [termo, termo, termo, termo, placa]
        return [self._montar(l) for l in self._c.execute(consulta + " ORDER BY nome", parametros)]


def _para_texto(valor: date | None) -> str | None:
    return None if valor is None else valor.isoformat()


# ------------------------------------------------------------------ tickets
class RepositorioTicketsSqlite(_Base):
    @staticmethod
    def _montar(l) -> Ticket:
        return Ticket(
            id=l["id"], placa=l["placa"], modelo=l["modelo"], cor=l["cor"],
            tipo_cliente=TipoCliente(l["tipo_cliente"]), entrada=_para_dt(l["entrada"]),
            saida=_para_dt(l["saida"]), valor=reais(l["valor_centavos"]), desconto=reais(l["desconto_centavos"]),
            forma_pagamento=FormaPagamento(l["forma_pagamento"]) if l["forma_pagamento"] else None,
            cliente_id=l["cliente_id"], usuario_id=l["usuario_id"], saida_usuario_id=l["saida_usuario_id"],
        )

    def salvar(self, t: Ticket) -> Ticket:
        dados = (
            t.placa, t.modelo, t.cor, t.tipo_cliente.value, _dt(t.entrada), _dt(t.saida),
            centavos(t.valor), centavos(t.desconto), t.forma_pagamento.value if t.forma_pagamento else None,
            t.cliente_id, t.usuario_id, t.saida_usuario_id,
        )
        try:
            if t.id is None:
                t.id = self._c.execute(
                    "INSERT INTO tickets (placa, modelo, cor, tipo_cliente, entrada, saida, valor_centavos, "
                    "desconto_centavos, forma_pagamento, cliente_id, usuario_id, saida_usuario_id) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", dados).lastrowid
            else:
                self._c.execute(
                    "UPDATE tickets SET placa=?, modelo=?, cor=?, tipo_cliente=?, entrada=?, saida=?, "
                    "valor_centavos=?, desconto_centavos=?, forma_pagamento=?, cliente_id=?, usuario_id=?, "
                    "saida_usuario_id=? WHERE id=?", (*dados, t.id))
        except sqlite3.IntegrityError:
            raise ErroDeRegra(f"O veículo {t.placa} já está no pátio.") from None
        return t

    def buscar_por_id(self, ticket_id: int) -> Ticket | None:
        l = self._c.execute("SELECT * FROM tickets WHERE id=?", (ticket_id,)).fetchone()
        return self._montar(l) if l else None

    def buscar_aberto_por_placa(self, placa: str) -> Ticket | None:
        l = self._c.execute("SELECT * FROM tickets WHERE placa=? AND saida IS NULL", (placa,)).fetchone()
        return self._montar(l) if l else None

    def contar_abertos(self) -> int:
        return self._c.execute("SELECT COUNT(*) FROM tickets WHERE saida IS NULL").fetchone()[0]

    def listar_abertos(self) -> list[Ticket]:
        return [self._montar(l) for l in
                self._c.execute("SELECT * FROM tickets WHERE saida IS NULL ORDER BY entrada")]

    def listar_no_periodo(self, inicio: datetime, fim: datetime) -> list[Ticket]:
        consulta = ("SELECT * FROM tickets WHERE entrada < ? AND (saida IS NULL OR saida >= ?) "
                    "ORDER BY entrada")
        return [self._montar(l) for l in self._c.execute(consulta, (_dt(fim), _dt(inicio)))]

    def contar_usos(self, cliente_id: int, tipo: TipoCliente, inicio: datetime, fim: datetime) -> int:
        return self._c.execute(
            "SELECT COUNT(*) FROM tickets WHERE cliente_id=? AND tipo_cliente=? AND entrada >= ? AND entrada < ?",
            (cliente_id, tipo.value, _dt(inicio), _dt(fim))).fetchone()[0]

    def contar_usos_por_placa(self, placa: str, tipo: TipoCliente, inicio: datetime, fim: datetime) -> int:
        return self._c.execute(
            "SELECT COUNT(*) FROM tickets WHERE placa=? AND tipo_cliente=? AND entrada >= ? AND entrada < ?",
            (placa, tipo.value, _dt(inicio), _dt(fim))).fetchone()[0]


# -------------------------------------------------------------------- caixa
class RepositorioCaixaSqlite(_Base):
    @staticmethod
    def _montar_caixa(l) -> Caixa:
        return Caixa(
            id=l["id"], usuario_id=l["usuario_id"], aberto_em=_para_dt(l["aberto_em"]),
            valor_abertura=reais(l["valor_abertura_centavos"]), fechado_em=_para_dt(l["fechado_em"]),
            valor_contado=reais(l["valor_contado_centavos"]), fechado_por_id=l["fechado_por_id"],
        )

    @staticmethod
    def _montar_pagamento(l) -> Pagamento:
        return Pagamento(
            id=l["id"], caixa_id=l["caixa_id"], valor=reais(l["valor_centavos"]),
            forma=FormaPagamento(l["forma"]), origem=OrigemPagamento(l["origem"]),
            tipo_cliente=TipoCliente(l["tipo_cliente"]), data_hora=_para_dt(l["data_hora"]),
            descricao=l["descricao"], referencia_id=l["referencia_id"],
            valor_recebido=reais(l["valor_recebido_centavos"]), troco=reais(l["troco_centavos"]),
            autorizacao=l["autorizacao"], referencia_externa=l["referencia_externa"],
        )

    def salvar_caixa(self, c: Caixa) -> Caixa:
        dados = (c.usuario_id, _dt(c.aberto_em), centavos(c.valor_abertura), _dt(c.fechado_em),
                 centavos(c.valor_contado), c.fechado_por_id)
        try:
            if c.id is None:
                c.id = self._c.execute(
                    "INSERT INTO caixas (usuario_id, aberto_em, valor_abertura_centavos, fechado_em, "
                    "valor_contado_centavos, fechado_por_id) VALUES (?,?,?,?,?,?)", dados).lastrowid
            else:
                self._c.execute(
                    "UPDATE caixas SET usuario_id=?, aberto_em=?, valor_abertura_centavos=?, fechado_em=?, "
                    "valor_contado_centavos=?, fechado_por_id=? WHERE id=?", (*dados, c.id))
        except sqlite3.IntegrityError:
            raise ErroDeRegra("Este usuário já tem um caixa aberto.") from None
        return c

    def buscar_caixa_aberto_do_usuario(self, usuario_id: int) -> Caixa | None:
        l = self._c.execute("SELECT * FROM caixas WHERE usuario_id=? AND fechado_em IS NULL", (usuario_id,)).fetchone()
        return self._montar_caixa(l) if l else None

    def buscar_caixa(self, caixa_id: int) -> Caixa | None:
        l = self._c.execute("SELECT * FROM caixas WHERE id=?", (caixa_id,)).fetchone()
        return self._montar_caixa(l) if l else None

    def listar_caixas_abertos(self) -> list[Caixa]:
        return [self._montar_caixa(l) for l in
                self._c.execute("SELECT * FROM caixas WHERE fechado_em IS NULL ORDER BY aberto_em")]

    def registrar_pagamento(self, p: Pagamento) -> Pagamento:
        p.id = self._c.execute(
            "INSERT INTO pagamentos (caixa_id, valor_centavos, forma, origem, tipo_cliente, data_hora, "
            "descricao, referencia_id, valor_recebido_centavos, troco_centavos, autorizacao, referencia_externa) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (p.caixa_id, centavos(p.valor), p.forma.value, p.origem.value, p.tipo_cliente.value,
             _dt(p.data_hora), p.descricao, p.referencia_id, centavos(p.valor_recebido), centavos(p.troco),
             p.autorizacao, p.referencia_externa)).lastrowid
        return p

    def listar_pagamentos_do_caixa(self, caixa_id: int) -> list[Pagamento]:
        return [self._montar_pagamento(l) for l in self._c.execute(
            "SELECT * FROM pagamentos WHERE caixa_id=? ORDER BY data_hora", (caixa_id,))]

    def listar_pagamentos_no_periodo(self, inicio: datetime, fim: datetime,
                                     usuario_id: int | None = None) -> list[Pagamento]:
        consulta = "SELECT p.* FROM pagamentos p JOIN caixas c ON c.id = p.caixa_id WHERE p.data_hora >= ? AND p.data_hora < ?"
        parametros: list = [_dt(inicio), _dt(fim)]
        if usuario_id is not None:
            consulta += " AND c.usuario_id = ?"
            parametros.append(usuario_id)
        return [self._montar_pagamento(l) for l in self._c.execute(consulta + " ORDER BY p.data_hora", parametros)]

    def listar_caixas_no_periodo(self, inicio: datetime, fim: datetime) -> list[Caixa]:
        return [self._montar_caixa(l) for l in self._c.execute(
            "SELECT * FROM caixas WHERE aberto_em >= ? AND aberto_em < ? ORDER BY aberto_em",
            (_dt(inicio), _dt(fim)))]


# -------------------------------------------------------------- notas fiscais
class RepositorioNotasSqlite(_Base):
    @staticmethod
    def _montar(l) -> NotaFiscal:
        return NotaFiscal(
            id=l["id"], ticket_id=l["ticket_id"], numero=l["numero"], serie=l["serie"], status=l["status"],
            tomador=Tomador(**json.loads(l["tomador_json"])), valor=reais(l["valor_centavos"]),
            descricao=l["descricao"], emitida_em=_para_dt(l["emitida_em"]), ambiente=l["ambiente"],
            provedor=l["provedor"], codigo_verificacao=l["codigo_verificacao"], erro=l["erro"],
            usuario_id=l["usuario_id"])

    def salvar(self, n: NotaFiscal) -> NotaFiscal:
        from dataclasses import asdict
        dados = (n.ticket_id, n.numero, n.serie, n.status, json.dumps(asdict(n.tomador), ensure_ascii=False),
                 centavos(n.valor), n.descricao, _dt(n.emitida_em), n.ambiente, n.provedor,
                 n.codigo_verificacao, n.erro, n.usuario_id)
        try:
            if n.id is None:
                n.id = self._c.execute(
                    "INSERT INTO notas_fiscais (ticket_id, numero, serie, status, tomador_json, valor_centavos, "
                    "descricao, emitida_em, ambiente, provedor, codigo_verificacao, erro, usuario_id) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", dados).lastrowid
            else:
                self._c.execute(
                    "UPDATE notas_fiscais SET ticket_id=?, numero=?, serie=?, status=?, tomador_json=?, valor_centavos=?, "
                    "descricao=?, emitida_em=?, ambiente=?, provedor=?, codigo_verificacao=?, erro=?, usuario_id=? "
                    "WHERE id=?", (*dados, n.id))
        except sqlite3.IntegrityError:
            raise ErroDeRegra("Este ticket já possui nota fiscal.") from None
        return n

    def buscar_por_ticket(self, ticket_id: int) -> NotaFiscal | None:
        l = self._c.execute("SELECT * FROM notas_fiscais WHERE ticket_id=? AND status <> 'CANCELADA'", (ticket_id,)).fetchone()
        return self._montar(l) if l else None

    def proximo_numero(self, serie: str, ambiente: str) -> int:
        return (self._c.execute("SELECT COALESCE(MAX(numero),0) FROM notas_fiscais WHERE serie=? AND ambiente=?",
                                (serie, ambiente)).fetchone()[0]) + 1

    def listar_no_periodo(self, inicio: datetime, fim: datetime) -> list[NotaFiscal]:
        return [self._montar(l) for l in self._c.execute(
            "SELECT * FROM notas_fiscais WHERE emitida_em >= ? AND emitida_em < ? ORDER BY emitida_em",
            (_dt(inicio), _dt(fim)))]


# ------------------------------------------------------------------ tomadores
class RepositorioTomadoresSqlite(_Base):
    """Quem já pediu nota fiscal: salvo uma vez, reaproveitado sempre (inclusive pela placa)."""

    _CAMPOS = ("nome", "email", "telefone", "cep", "logradouro", "numero", "complemento", "bairro", "cidade", "uf",
               "inscricao_municipal")

    @staticmethod
    def _montar(l) -> Tomador:
        return Tomador(documento=l["documento"], **{c: l[c] for c in RepositorioTomadoresSqlite._CAMPOS})

    def salvar(self, t: Tomador) -> Tomador:
        """Cadastra ou atualiza (o CPF/CNPJ é a chave: o mesmo cliente nunca é duplicado)."""
        valores = [getattr(t, c) for c in self._CAMPOS]
        existe = self._c.execute("SELECT id FROM tomadores WHERE documento=?", (t.documento,)).fetchone()
        if existe:
            self._c.execute("UPDATE tomadores SET " + ", ".join(f"{c}=?" for c in self._CAMPOS) + " WHERE documento=?",
                            (*valores, t.documento))
        else:
            self._c.execute("INSERT INTO tomadores (documento, " + ", ".join(self._CAMPOS) + ") VALUES (?,"
                            + ",".join("?" * len(self._CAMPOS)) + ")", (t.documento, *valores))
        return t

    def vincular_placa(self, placa: str, documento: str) -> None:
        linha = self._c.execute("SELECT id FROM tomadores WHERE documento=?", (documento,)).fetchone()
        if linha and placa:
            self._c.execute("INSERT INTO tomador_placas (placa, tomador_id) VALUES (?,?) "
                            "ON CONFLICT(placa) DO UPDATE SET tomador_id=excluded.tomador_id", (placa, linha["id"]))

    def buscar_por_placa(self, placa: str) -> Tomador | None:
        l = self._c.execute("SELECT t.* FROM tomadores t JOIN tomador_placas p ON p.tomador_id = t.id WHERE p.placa=?",
                            (placa,)).fetchone()
        return self._montar(l) if l else None

    def buscar(self, texto: str, limite: int = 30) -> list[Tomador]:
        """Por parte do nome, do CPF/CNPJ ou de uma placa vinculada."""
        texto = (texto or "").strip()
        digitos = "".join(c for c in texto if c.isdigit())
        placa = texto.replace("-", "").upper()
        consulta = ("SELECT DISTINCT t.* FROM tomadores t LEFT JOIN tomador_placas p ON p.tomador_id = t.id WHERE 1=1")
        parametros: list = []
        if texto:
            partes, parametros = ["UPPER(t.nome) LIKE ?", "p.placa LIKE ?"], [f"%{texto.upper()}%", f"%{placa}%"]
            if digitos:
                partes.append("t.documento LIKE ?")
                parametros.append(f"%{digitos}%")
            consulta += " AND (" + " OR ".join(partes) + ")"
        return [self._montar(l) for l in self._c.execute(consulta + " ORDER BY t.nome LIMIT ?", (*parametros, limite))]


# ------------------------------------------------------------ configuração
PADRAO_TABELA = TabelaPrecos(
    primeira_hora=Decimal("8.00"), hora_adicional=Decimal("5.00"), tolerancia_minutos=10,
    diaria=Decimal("45.00"), mensalidade=Decimal("320.00"),
)
PADRAO_CONFIGURACAO = Configuracao(total_vagas=50, bloquear_mensalista_atrasado=False, usar_hora_internet=True)


class RepositorioConfiguracaoSqlite(_Base):
    def _ler(self, chave: str, padrao: str) -> str:
        l = self._c.execute("SELECT valor FROM configuracao WHERE chave=?", (chave,)).fetchone()
        return l["valor"] if l else padrao

    def _gravar(self, chave: str, valor: str) -> None:
        self._c.execute(
            "INSERT INTO configuracao (chave, valor) VALUES (?, ?) "
            "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor", (chave, valor))

    def obter_tabela_precos(self) -> TabelaPrecos:
        p = PADRAO_TABELA
        return TabelaPrecos(
            primeira_hora=Decimal(self._ler("primeira_hora", str(p.primeira_hora))),
            hora_adicional=Decimal(self._ler("hora_adicional", str(p.hora_adicional))),
            tolerancia_minutos=int(self._ler("tolerancia_minutos", str(p.tolerancia_minutos))),
            diaria=Decimal(self._ler("diaria", str(p.diaria))),
            mensalidade=Decimal(self._ler("mensalidade", str(p.mensalidade))),
            fracao_minutos=int(self._ler("fracao_minutos", str(p.fracao_minutos))),
        )

    def salvar_tabela_precos(self, t: TabelaPrecos) -> None:
        with self._banco.transacao():
            for chave in ("primeira_hora", "hora_adicional", "tolerancia_minutos", "diaria", "mensalidade", "fracao_minutos"):
                self._gravar(chave, str(getattr(t, chave)))

    def obter_configuracao(self) -> Configuracao:
        return Configuracao(
            total_vagas=int(self._ler("total_vagas", str(PADRAO_CONFIGURACAO.total_vagas))),
            bloquear_mensalista_atrasado=self._ler("bloquear_mensalista_atrasado", "0") == "1",
            usar_hora_internet=self._ler("usar_hora_internet", "1") == "1",
        )

    def salvar_configuracao(self, c: Configuracao) -> None:
        with self._banco.transacao():
            self._gravar("total_vagas", str(c.total_vagas))
            self._gravar("bloquear_mensalista_atrasado", "1" if c.bloquear_mensalista_atrasado else "0")
            self._gravar("usar_hora_internet", "1" if c.usar_hora_internet else "0")

    def obter_secao(self, nome: str) -> dict | None:
        bruto = self._ler(f"secao:{nome}", "")
        if not bruto:
            return None
        try:
            return json.loads(bruto)
        except json.JSONDecodeError:
            return None

    def salvar_secao(self, nome: str, dados: dict) -> None:
        self._gravar(f"secao:{nome}", json.dumps(dados, ensure_ascii=False))
