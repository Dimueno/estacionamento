"""Tabela de preços, dados da empresa, impressão, leitor, descontos e parâmetros do estacionamento."""

from __future__ import annotations

from dataclasses import asdict, fields
from decimal import Decimal

from ..entidades import (
    ConfigDescontos, ConfigFiscal, ConfigImpressao, ConfigLeitor, ConfigPagamentos, Configuracao,
    DadosEstacionamento, ModoImpressao, RegraDesconto, TabelaPrecos, Usuario,
)
from ..excecoes import ErroDeRegra
from ..portas import RepositorioConfiguracao, RepositorioTickets
from ..regras.permissoes import Permissao, exigir
from ..regras.validacao import formatar_cnpj, validar_cnpj, validar_percentual, validar_texto


class ServicoConfiguracao:
    """Leitura liberada a todos os usuários; alterações só para o administrador."""

    def __init__(self, config: RepositorioConfiguracao, tickets: RepositorioTickets) -> None:
        self._config = config
        self._tickets = tickets

    # ---- preços e parâmetros gerais
    def tabela_precos(self) -> TabelaPrecos:
        return self._config.obter_tabela_precos()

    def configuracao(self) -> Configuracao:
        return self._config.obter_configuracao()

    def atualizar_tabela_precos(self, ator: Usuario, tabela: TabelaPrecos) -> None:
        exigir(ator, Permissao.CONFIGURAR_SISTEMA)
        self._config.salvar_tabela_precos(tabela)

    def atualizar_configuracao(self, ator: Usuario, configuracao: Configuracao) -> None:
        exigir(ator, Permissao.CONFIGURAR_SISTEMA)
        ocupadas = self._tickets.contar_abertos()
        if configuracao.total_vagas < ocupadas:
            raise ErroDeRegra(
                f"Há {ocupadas} veículo(s) no pátio; o total de vagas não pode ser menor que isso."
            )
        self._config.salvar_configuracao(configuracao)

    # ---- dados da empresa
    def dados_estacionamento(self) -> DadosEstacionamento:
        bruto = self._config.obter_secao("dados_estacionamento") or {}
        padrao = DadosEstacionamento()
        return DadosEstacionamento(**{
            f.name: str(bruto.get(f.name, getattr(padrao, f.name))) for f in fields(DadosEstacionamento)})

    def atualizar_dados_estacionamento(self, ator: Usuario, dados: DadosEstacionamento) -> None:
        exigir(ator, Permissao.CONFIGURAR_SISTEMA)
        validar_texto(dados.nome, "o nome do estacionamento", 60)
        dados = DadosEstacionamento(**{**asdict(dados), "cnpj": formatar_cnpj(validar_cnpj(dados.cnpj))})
        validar_texto(dados.endereco, "o endereço", 90, obrigatorio=False)
        validar_texto(dados.telefone, "o telefone", 25, obrigatorio=False)
        validar_texto(dados.email, "o e-mail", 60, obrigatorio=False)
        validar_texto(dados.horario_funcionamento, "o horário de funcionamento", 60, obrigatorio=False)
        validar_texto(dados.regras, "as regras do recibo", 600, obrigatorio=False)
        self._config.salvar_secao("dados_estacionamento", asdict(dados))

    # ---- impressão
    def config_impressao(self) -> ConfigImpressao:
        b = self._config.obter_secao("impressao") or {}
        padrao = ConfigImpressao()
        try:
            modo = ModoImpressao(b.get("modo", padrao.modo.value))
        except ValueError:
            modo = padrao.modo
        return ConfigImpressao(
            modo=modo, impressora=str(b.get("impressora", padrao.impressora)),
            colunas=int(b.get("colunas", padrao.colunas)),
            imprimir_automaticamente=bool(b.get("imprimir_automaticamente", padrao.imprimir_automaticamente)),
        )

    def atualizar_config_impressao(self, ator: Usuario, config: ConfigImpressao) -> None:
        exigir(ator, Permissao.CONFIGURAR_SISTEMA)
        self._config.salvar_secao("impressao", {
            "modo": config.modo.value, "impressora": config.impressora, "colunas": config.colunas,
            "imprimir_automaticamente": config.imprimir_automaticamente})

    # ---- leitor de código de barras / QR
    def config_leitor(self) -> ConfigLeitor:
        b = self._config.obter_secao("leitor") or {}
        padrao = ConfigLeitor()
        return ConfigLeitor(bool(b.get("habilitado", padrao.habilitado)),
                            bool(b.get("abrir_saida_ao_ler", padrao.abrir_saida_ao_ler)))

    def atualizar_config_leitor(self, ator: Usuario, config: ConfigLeitor) -> None:
        exigir(ator, Permissao.CONFIGURAR_SISTEMA)
        self._config.salvar_secao("leitor", asdict(config))

    # ---- descontos de fidelidade (por categoria)
    def config_descontos(self) -> ConfigDescontos:
        b = self._config.obter_secao("descontos") or {}

        def regra(chave: str) -> RegraDesconto:
            d = b.get(chave) or {}
            padrao = RegraDesconto()
            return RegraDesconto(
                ativo=bool(d.get("ativo", padrao.ativo)),
                minimo_usos=int(d.get("minimo_usos", padrao.minimo_usos)),
                percentual=Decimal(str(d.get("percentual", padrao.percentual))),
            )
        return ConfigDescontos(horista=regra("horista"), diarista=regra("diarista"), mensalista=regra("mensalista"))

    def atualizar_config_descontos(self, ator: Usuario, config: ConfigDescontos) -> None:
        exigir(ator, Permissao.CONFIGURAR_SISTEMA)
        def para_dict(r: RegraDesconto) -> dict:
            return {"ativo": r.ativo, "minimo_usos": r.minimo_usos, "percentual": str(r.percentual)}
        self._config.salvar_secao("descontos", {
            "horista": para_dict(config.horista), "diarista": para_dict(config.diarista),
            "mensalista": para_dict(config.mensalista)})

    # ---- pagamentos (Pix e cartão)
    def config_pagamentos(self) -> ConfigPagamentos:
        b = self._config.obter_secao("pagamentos") or {}
        padrao = ConfigPagamentos()
        return ConfigPagamentos(**{f.name: str(b.get(f.name, getattr(padrao, f.name))) for f in fields(ConfigPagamentos)})

    def atualizar_config_pagamentos(self, ator: Usuario, config: ConfigPagamentos) -> None:
        exigir(ator, Permissao.CONFIGURAR_SISTEMA)
        validar_texto(config.chave_pix, "a chave Pix", 77, obrigatorio=False)
        validar_texto(config.nome_recebedor, "o nome do recebedor", 25, obrigatorio=False)
        validar_texto(config.cidade_recebedor, "a cidade do recebedor", 15, obrigatorio=False)
        self._config.salvar_secao("pagamentos", asdict(config))

    # ---- fiscal (nota fiscal de serviço)
    def config_fiscal(self) -> ConfigFiscal:
        b = self._config.obter_secao("fiscal") or {}
        p = ConfigFiscal()
        return ConfigFiscal(
            emissao_habilitada=bool(b.get("emissao_habilitada", p.emissao_habilitada)),
            ambiente=str(b.get("ambiente", p.ambiente)), provedor=str(b.get("provedor", p.provedor)),
            inscricao_municipal=str(b.get("inscricao_municipal", p.inscricao_municipal)),
            regime_tributario=str(b.get("regime_tributario", p.regime_tributario)),
            codigo_servico=str(b.get("codigo_servico", p.codigo_servico)),
            descricao_servico=str(b.get("descricao_servico", p.descricao_servico)),
            aliquota_iss=Decimal(str(b.get("aliquota_iss", p.aliquota_iss))),
            municipio=str(b.get("municipio", p.municipio)), uf=str(b.get("uf", p.uf)),
            token_api=str(b.get("token_api", p.token_api)),
        )

    def atualizar_config_fiscal(self, ator: Usuario, c: ConfigFiscal) -> None:
        exigir(ator, Permissao.CONFIGURAR_SISTEMA)
        if c.ambiente not in ("HOMOLOGACAO", "PRODUCAO"):
            raise ErroDeRegra("Ambiente fiscal inválido.")
        validar_percentual(c.aliquota_iss, "Alíquota do ISS")
        validar_texto(c.codigo_servico, "o código do serviço", 10)
        validar_texto(c.descricao_servico, "a descrição do serviço", 120)
        dados = asdict(c)
        dados["aliquota_iss"] = str(c.aliquota_iss)
        self._config.salvar_secao("fiscal", dados)

    # ---- logo
    def definir_logo(self, ator: Usuario, nome_arquivo: str) -> None:
        exigir(ator, Permissao.CONFIGURAR_SISTEMA)
        atual = self.dados_estacionamento()
        self.atualizar_dados_estacionamento(ator, DadosEstacionamento(**{**asdict(atual), "logo": nome_arquivo}))
