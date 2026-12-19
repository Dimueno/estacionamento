"""Entidades do domínio (dataclasses simples, sem dependência de banco)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from ..excecoes import ErroDeValidacao
from ..regras.validacao import validar_inteiro, validar_percentual, validar_valor
from .enums import FormaPagamento, ModoImpressao, OrigemPagamento, Perfil, Sexo, TipoCliente

FRACOES_PERMITIDAS = (60, 30, 20, 15, 10)

REGRAS_PADRAO_RECIBO = (
    "Apresente este comprovante para retirar o veículo.\n"
    "Em caso de perda, apresente documento do veículo e do condutor.\n"
    "Não nos responsabilizamos por objetos deixados no interior do veículo."
)


@dataclass(frozen=True)
class TabelaPrecos:
    """Preços do estacionamento. Todos os valores em reais."""

    primeira_hora: Decimal
    hora_adicional: Decimal
    tolerancia_minutos: int
    diaria: Decimal
    mensalidade: Decimal
    fracao_minutos: int = 60       # após a 1ª hora: 60 = hora cheia; 30/20/15/10 = fração proporcional

    def __post_init__(self) -> None:
        if self.fracao_minutos not in FRACOES_PERMITIDAS:
            raise ErroDeValidacao("A fração de cobrança deve ser 10, 15, 20, 30 ou 60 minutos.")
        validar_valor(self.primeira_hora, "Valor da primeira hora")
        validar_valor(self.hora_adicional, "Valor da hora adicional")
        validar_valor(self.diaria, "Valor da diária")
        validar_valor(self.mensalidade, "Valor da mensalidade")
        validar_inteiro(self.tolerancia_minutos, "Tolerância (minutos)", 0, 120)


@dataclass(frozen=True)
class Configuracao:
    total_vagas: int
    bloquear_mensalista_atrasado: bool = False
    usar_hora_internet: bool = True

    def __post_init__(self) -> None:
        validar_inteiro(self.total_vagas, "Total de vagas", 1, 10000)


@dataclass(frozen=True)
class DadosEstacionamento:
    """Dados da empresa, impressos no cabeçalho do recibo."""

    nome: str = "Meu Estacionamento"
    cnpj: str = ""
    endereco: str = ""
    telefone: str = ""
    email: str = ""
    horario_funcionamento: str = "Seg a Sex 07:00 às 19:00"
    regras: str = REGRAS_PADRAO_RECIBO
    logo: str = ""                  # nome do arquivo da logo na pasta de dados (vazio = sem logo)


@dataclass(frozen=True)
class ConfigImpressao:
    modo: ModoImpressao = ModoImpressao.WINDOWS      # impressora padrão do Windows
    impressora: str = ""
    colunas: int = 48                       # 48 = papel de 80 mm; 32 = papel de 58 mm
    imprimir_automaticamente: bool = False  # imprime ao confirmar, sem apertar o botão

    def __post_init__(self) -> None:
        validar_inteiro(self.colunas, "Colunas do papel", 24, 64)


@dataclass(frozen=True)
class ConfigLeitor:
    habilitado: bool = True
    abrir_saida_ao_ler: bool = True


@dataclass(frozen=True)
class RegraDesconto:
    """Desconto de fidelidade: a partir de `minimo_usos` no mês, `percentual` de desconto."""

    ativo: bool = False
    minimo_usos: int = 5
    percentual: Decimal = Decimal("10.00")

    def __post_init__(self) -> None:
        validar_inteiro(self.minimo_usos, "Número mínimo de usos no mês", 1, 500)
        validar_percentual(self.percentual, "Percentual de desconto")


@dataclass(frozen=True)
class ConfigDescontos:
    horista: RegraDesconto = field(default_factory=RegraDesconto)
    diarista: RegraDesconto = field(default_factory=RegraDesconto)
    mensalista: RegraDesconto = field(default_factory=RegraDesconto)


@dataclass
class Veiculo:
    placa: str
    modelo: str = ""
    cor: str = ""
    id: int | None = None
    cliente_id: int | None = None


@dataclass
class PlanoMensal:
    plano: str
    valor: Decimal
    dia_vencimento: int
    proximo_vencimento: date


@dataclass
class Cliente:
    """Cliente cadastrado (opcional). Pode ter qualquer número de veículos e um plano mensal."""

    nome: str
    id: int | None = None
    data_nascimento: date | None = None
    telefone: str = ""
    email: str = ""
    sexo: Sexo = Sexo.NAO_INFORMADO
    ativo: bool = True
    veiculos: list[Veiculo] = field(default_factory=list)
    plano_mensal: PlanoMensal | None = None
    cpf: str = ""                            # só os 11 dígitos

    @property
    def placas(self) -> list[str]:
        return [v.placa for v in self.veiculos]


@dataclass
class Ticket:
    """Uma passagem do veículo pelo estacionamento (entrada e, depois, saída)."""

    placa: str
    tipo_cliente: TipoCliente
    entrada: datetime
    modelo: str = ""
    cor: str = ""
    id: int | None = None
    saida: datetime | None = None
    valor: Decimal | None = None             # valor final cobrado (já com desconto)
    desconto: Decimal | None = None          # valor do desconto em reais
    forma_pagamento: FormaPagamento | None = None
    cliente_id: int | None = None
    usuario_id: int | None = None            # quem registrou a entrada
    saida_usuario_id: int | None = None      # quem registrou a saída

    @property
    def aberto(self) -> bool:
        return self.saida is None


@dataclass
class Usuario:
    login: str
    nome: str
    perfil: Perfil
    senha_hash: str
    ativo: bool = True
    deve_trocar_senha: bool = False
    id: int | None = None
    codigo_recuperacao_hash: str = ""      # hash do código de recuperação (o código em si nunca é guardado)


@dataclass
class Caixa:
    usuario_id: int
    aberto_em: datetime
    valor_abertura: Decimal
    id: int | None = None
    fechado_em: datetime | None = None
    valor_contado: Decimal | None = None
    fechado_por_id: int | None = None

    @property
    def aberto(self) -> bool:
        return self.fechado_em is None


@dataclass
class Pagamento:
    caixa_id: int
    valor: Decimal
    forma: FormaPagamento
    origem: OrigemPagamento
    tipo_cliente: TipoCliente
    data_hora: datetime
    descricao: str = ""
    referencia_id: int | None = None
    id: int | None = None
    valor_recebido: Decimal | None = None    # dinheiro: quanto o cliente entregou; cartão: valor passado na máquina
    troco: Decimal | None = None
    autorizacao: str = ""                    # cartão: código de autorização
    referencia_externa: str = ""             # Pix: txid; cartão: NSU


@dataclass(frozen=True)
class DetalhesPagamento:
    """O que o operador informa/recebe da forma de pagamento (troco, autorização, txid)."""

    valor_recebido: Decimal | None = None
    autorizacao: str = ""
    referencia: str = ""


@dataclass(frozen=True)
class Tomador:
    """Quem recebe a nota fiscal (pessoa física ou jurídica)."""

    nome: str
    documento: str                 # CPF (11) ou CNPJ (14), só dígitos
    email: str = ""
    telefone: str = ""
    cep: str = ""
    logradouro: str = ""
    numero: str = ""
    complemento: str = ""
    bairro: str = ""
    cidade: str = ""
    uf: str = ""
    inscricao_municipal: str = ""

    @property
    def tipo(self) -> str:
        return "PJ" if len(self.documento) == 14 else "PF"


@dataclass
class NotaFiscal:
    ticket_id: int
    tomador: Tomador
    valor: Decimal
    descricao: str
    emitida_em: datetime
    ambiente: str                  # HOMOLOGACAO | PRODUCAO
    provedor: str                  # SIMULADO | (futuro: NFE.IO, FOCUS, ...)
    status: str = "EMITIDA"        # EMITIDA | PENDENTE | CANCELADA
    numero: int | None = None
    serie: str = "1"
    codigo_verificacao: str = ""
    erro: str = ""
    usuario_id: int | None = None
    id: int | None = None


@dataclass(frozen=True)
class ConfigPagamentos:
    chave_pix: str = ""
    nome_recebedor: str = ""
    cidade_recebedor: str = ""
    provedor_pix: str = "SIMULADO"       # futuro: PSP (Efí, Mercado Pago, Asaas, banco)
    provedor_cartao: str = "SIMULADO"    # futuro: TEF / maquininha integrada


@dataclass(frozen=True)
class ConfigFiscal:
    emissao_habilitada: bool = True
    ambiente: str = "HOMOLOGACAO"
    provedor: str = "SIMULADO"
    inscricao_municipal: str = ""
    regime_tributario: str = "SIMPLES NACIONAL"
    codigo_servico: str = "11.01"        # LC 116/2003: estacionamento de veículos
    descricao_servico: str = "SERVICO DE ESTACIONAMENTO DE VEICULOS"
    aliquota_iss: Decimal = Decimal("2.00")
    municipio: str = ""
    uf: str = ""
    token_api: str = ""


@dataclass(frozen=True)
class Tabela:
    """Dados tabulares prontos para exibir ou exportar (CSV/XLSX)."""

    titulo: str
    cabecalhos: tuple[str, ...]
    linhas: tuple[tuple, ...] = field(default_factory=tuple)
