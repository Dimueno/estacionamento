"""Erros de domínio. Todas as mensagens são pensadas para serem exibidas ao usuário."""


class ErroDeDominio(Exception):
    """Base de todos os erros previstos pelas regras de negócio."""


class ErroDeValidacao(ErroDeDominio):
    """Dado de entrada inválido (placa, horário, valor...)."""


class ErroDeRegra(ErroDeDominio):
    """Operação não permitida pelas regras (sem vaga, caixa fechado...)."""


class NaoEncontrado(ErroDeDominio):
    """Registro procurado não existe."""


class AcessoNegado(ErroDeDominio):
    """Perfil do usuário não permite a operação."""


class AutenticacaoInvalida(ErroDeDominio):
    """Usuário ou senha incorretos."""
