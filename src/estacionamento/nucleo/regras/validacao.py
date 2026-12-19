"""Validação e conversão de entradas: placa, horários, valores e textos."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from ..excecoes import ErroDeValidacao

CENTAVO = Decimal("0.01")

_PLACA_ANTIGA = re.compile(r"^[A-Z]{3}[0-9]{4}$")
_PLACA_MERCOSUL = re.compile(r"^[A-Z]{3}[0-9][A-Z][0-9]{2}$")
_LOGIN = re.compile(r"^[a-zA-Z0-9_.-]{3,30}$")


# ----------------------------------------------------------------- placa
def normalizar_placa(texto: str | None) -> str:
    """Remove espaços e hífen e põe em maiúsculas."""
    return re.sub(r"[\s\-]", "", texto or "").upper()


def validar_placa(texto: str | None) -> str:
    """Valida placa no padrão antigo (ABC-1234) ou Mercosul (ABC1D23).

    Devolve a placa normalizada (sem hífen, maiúscula).
    """
    placa = normalizar_placa(texto)
    if not placa:
        raise ErroDeValidacao("Informe a placa do veículo.")
    if not (_PLACA_ANTIGA.match(placa) or _PLACA_MERCOSUL.match(placa)):
        raise ErroDeValidacao(
            f"Placa '{texto}' inválida. Use o padrão antigo (ABC-1234) "
            "ou o Mercosul (ABC1D23)."
        )
    return placa


def tipo_placa(placa: str) -> str:
    """Devolve 'ANTIGA' ou 'MERCOSUL' para uma placa já válida."""
    return "ANTIGA" if _PLACA_ANTIGA.match(normalizar_placa(placa)) else "MERCOSUL"


def formatar_placa(placa: str) -> str:
    """ABC1234 -> ABC-1234; placas Mercosul ficam como estão."""
    p = normalizar_placa(placa)
    return f"{p[:3]}-{p[3:]}" if _PLACA_ANTIGA.match(p) else p


# ---------------------------------------------------------------- dinheiro
def converter_dinheiro(valor: str | int | float | Decimal, campo: str = "Valor") -> Decimal:
    """Converte '12,50', '1.234,50', 'R$ 8' ou números em Decimal com 2 casas."""
    if isinstance(valor, Decimal):
        numero = valor
    elif isinstance(valor, (int, float)):
        numero = Decimal(str(valor))
    else:
        texto = (valor or "").replace("R$", "").replace(" ", "").strip()
        if not texto:
            raise ErroDeValidacao(f"{campo}: informe um valor.")
        if "," in texto:
            texto = texto.replace(".", "").replace(",", ".")
        try:
            numero = Decimal(texto)
        except InvalidOperation:
            raise ErroDeValidacao(
                f"{campo}: '{valor}' não é um valor válido. Exemplo: 12,50."
            ) from None
    if not numero.is_finite():
        raise ErroDeValidacao(f"{campo}: valor inválido.")
    return numero.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def validar_valor(
    valor: Decimal, campo: str = "Valor", minimo: Decimal = Decimal("0"),
    maximo: Decimal = Decimal("1000000"),
) -> Decimal:
    """Garante que o valor monetário esteja dentro dos limites."""
    if valor < minimo:
        raise ErroDeValidacao(f"{campo} não pode ser menor que R$ {minimo:.2f}.".replace(".", ","))
    if valor > maximo:
        raise ErroDeValidacao(f"{campo} não pode ser maior que R$ {maximo:.2f}.".replace(".", ","))
    return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def validar_percentual(valor: Decimal, campo: str = "Percentual") -> Decimal:
    if not Decimal("0") <= valor <= Decimal("100"):
        raise ErroDeValidacao(f"{campo} deve estar entre 0 e 100.")
    return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def validar_inteiro(valor: int | str, campo: str, minimo: int, maximo: int) -> int:
    try:
        numero = int(str(valor).strip())
    except ValueError:
        raise ErroDeValidacao(f"{campo}: '{valor}' não é um número inteiro.") from None
    if not minimo <= numero <= maximo:
        raise ErroDeValidacao(f"{campo} deve estar entre {minimo} e {maximo}.")
    return numero


# ---------------------------------------------------------------- horários
_FORMATOS_DATA_HORA = ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M")


def converter_data(texto: str, campo: str = "Data") -> date:
    try:
        return datetime.strptime((texto or "").strip(), "%d/%m/%Y").date()
    except ValueError:
        raise ErroDeValidacao(f"{campo}: use o formato dd/mm/aaaa (ex.: 31/12/2026).") from None


def converter_horario(texto: str, referencia: date | None = None, campo: str = "Horário") -> datetime:
    """Aceita 'dd/mm/aaaa hh:mm' ou, se houver data de referência, apenas 'hh:mm'."""
    texto = (texto or "").strip()
    for formato in _FORMATOS_DATA_HORA:
        try:
            return datetime.strptime(texto, formato)
        except ValueError:
            pass
    if referencia is not None:
        try:
            hora = datetime.strptime(texto, "%H:%M").time()
            return datetime.combine(referencia, hora)
        except ValueError:
            pass
    raise ErroDeValidacao(f"{campo}: use o formato dd/mm/aaaa hh:mm (ex.: 31/12/2026 14:30).")


def validar_permanencia(entrada: datetime, saida: datetime) -> None:
    if saida < entrada:
        raise ErroDeValidacao("O horário de saída não pode ser anterior ao de entrada.")


def validar_periodo(inicio: date, fim: date) -> None:
    if fim < inicio:
        raise ErroDeValidacao("A data final não pode ser anterior à data inicial.")


# ------------------------------------------------------------------ textos
def validar_texto(texto: str | None, campo: str, maximo: int = 60, obrigatorio: bool = True) -> str:
    limpo = (texto or "").strip()
    if not limpo and obrigatorio:
        raise ErroDeValidacao(f"Informe {campo}.")
    if len(limpo) > maximo:
        raise ErroDeValidacao(f"{campo[0].upper() + campo[1:]} deve ter no máximo {maximo} caracteres.")
    return limpo


def validar_login(login: str | None) -> str:
    limpo = (login or "").strip()
    if not _LOGIN.match(limpo):
        raise ErroDeValidacao(
            "Usuário deve ter de 3 a 30 caracteres (letras, números, ponto, hífen ou sublinhado)."
        )
    return limpo.lower()


def validar_senha(senha: str | None) -> str:
    if not senha or len(senha) < 6:
        raise ErroDeValidacao("A senha deve ter pelo menos 6 caracteres.")
    if len(senha) > 128:
        raise ErroDeValidacao("A senha deve ter no máximo 128 caracteres.")
    return senha


def converter_data_opcional(texto: str | None, campo: str = "Data de nascimento",
                            hoje: date | None = None) -> date | None:
    """Data dd/mm/aaaa opcional (em branco = None). Não pode ser futura nem anterior a 1900."""
    if not (texto or "").strip():
        return None
    dia = converter_data(texto, campo)
    if dia > (hoje or date.today()) or dia.year < 1900:
        raise ErroDeValidacao(f"{campo}: data fora do intervalo permitido.")
    return dia


_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validar_email(texto: str | None) -> str:
    """E-mail é opcional; se informado, precisa ter formato válido."""
    limpo = (texto or "").strip()
    if limpo and not _EMAIL.match(limpo):
        raise ErroDeValidacao(f"E-mail '{limpo}' inválido. Exemplo: nome@dominio.com.")
    return limpo


def validar_telefone(texto: str | None) -> str:
    """Telefone é opcional; se informado, precisa ter 10 ou 11 dígitos."""
    digitos = re.sub(r"\D", "", texto or "")
    if not digitos:
        return ""
    if len(digitos) not in (10, 11):
        raise ErroDeValidacao("Telefone deve ter 10 ou 11 dígitos (com DDD).")
    return digitos


# --------------------------------------------------------- documentos e contato
def somente_digitos(texto: str | None) -> str:
    return re.sub(r"\D", "", texto or "")


def _digito_cpf(base: str) -> str:
    soma = sum(int(d) * p for d, p in zip(base, range(len(base) + 1, 1, -1)))
    resto = (soma * 10) % 11
    return str(0 if resto == 10 else resto)


def validar_cpf(texto: str | None, obrigatorio: bool = False) -> str:
    """Valida o CPF pelos dígitos verificadores. Devolve só os 11 dígitos ('' se opcional e vazio)."""
    d = somente_digitos(texto)
    if not d:
        if obrigatorio:
            raise ErroDeValidacao("Informe o CPF.")
        return ""
    if len(d) != 11 or d == d[0] * 11:
        raise ErroDeValidacao(f"CPF '{texto}' inválido.")
    d9 = d[:9]
    d10 = _digito_cpf(d9)
    d11 = _digito_cpf(d9 + d10)
    if d[9:] != d10 + d11:
        raise ErroDeValidacao(f"CPF '{texto}' inválido (dígitos verificadores não conferem).")
    return d


def formatar_cpf(texto: str | None) -> str:
    d = somente_digitos(texto)
    return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}" if len(d) == 11 else (texto or "")


def validar_cnpj(texto: str | None, obrigatorio: bool = False) -> str:
    d = somente_digitos(texto)
    if not d:
        if obrigatorio:
            raise ErroDeValidacao("Informe o CNPJ.")
        return ""
    if len(d) != 14 or d == d[0] * 14:
        raise ErroDeValidacao(f"CNPJ '{texto}' inválido.")

    def dv(base: str) -> str:
        pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2] if len(base) == 12 else [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        resto = sum(int(a) * b for a, b in zip(base, pesos)) % 11
        return str(0 if resto < 2 else 11 - resto)
    d13 = dv(d[:12])
    d14 = dv(d[:12] + d13)
    if d[12:] != d13 + d14:
        raise ErroDeValidacao(f"CNPJ '{texto}' inválido (dígitos verificadores não conferem).")
    return d


def formatar_cnpj(texto: str | None) -> str:
    d = somente_digitos(texto)
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}" if len(d) == 14 else (texto or "")


def formatar_documento(texto: str | None) -> str:
    d = somente_digitos(texto)
    return formatar_cnpj(d) if len(d) == 14 else formatar_cpf(d)


def formatar_telefone(texto: str | None) -> str:
    """Celular (11 dígitos): (00) 0 0000-0000; fixo (10 dígitos): (00) 0000-0000."""
    d = somente_digitos(texto)
    if len(d) == 11:
        return f"({d[:2]}) {d[2]} {d[3:7]}-{d[7:]}"
    if len(d) == 10:
        return f"({d[:2]}) {d[2:6]}-{d[6:]}"
    return texto or ""


def validar_cep(texto: str | None, obrigatorio: bool = False) -> str:
    d = somente_digitos(texto)
    if not d:
        if obrigatorio:
            raise ErroDeValidacao("Informe o CEP.")
        return ""
    if len(d) != 8:
        raise ErroDeValidacao("CEP deve ter 8 dígitos (00000-000).")
    return d


def formatar_cep(texto: str | None) -> str:
    d = somente_digitos(texto)
    return f"{d[:5]}-{d[5:]}" if len(d) == 8 else (texto or "")


def caixa_alta(texto: str | None) -> str:
    """Padroniza textos cadastrais em CAIXA ALTA (menos e-mail), tirando espaços repetidos."""
    return " ".join((texto or "").split()).upper()


def avisos_data_nascimento(nascimento: date | None, hoje: date | None = None,
                           idade_maxima: int = 100, idade_minima: int = 16) -> list[str]:
    """Alertas (não bloqueiam) para datas muito antigas ou muito recentes; o usuário confirma na tela."""
    if nascimento is None:
        return []
    hoje = hoje or date.today()
    idade = hoje.year - nascimento.year - ((hoje.month, hoje.day) < (nascimento.month, nascimento.day))
    avisos = []
    if idade > idade_maxima:
        avisos.append(f"A data de nascimento indica {idade} anos. Confirma que está correta?")
    elif idade < idade_minima:
        avisos.append(f"A data de nascimento indica {idade} anos (menor que {idade_minima}). Confirma que está correta?")
    return avisos
