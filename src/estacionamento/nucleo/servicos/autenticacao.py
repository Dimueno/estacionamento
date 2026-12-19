"""Login, usuários e perfis."""

from __future__ import annotations

import secrets
import time

from ..entidades import Perfil, Usuario
from ..excecoes import AutenticacaoInvalida, ErroDeRegra, NaoEncontrado
from ..portas import HasheadorSenha, RepositorioUsuarios
from ..regras.permissoes import Permissao, exigir
from ..regras.validacao import validar_login, validar_senha, validar_texto

SENHA_INICIAL = "admin123"
_ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"      # sem letras/números que se confundem (O/0, I/1)
MAX_TENTATIVAS = 5
BLOQUEIO_SEGUNDOS = 120


def normalizar_codigo(codigo: str) -> str:
    return "".join(c for c in (codigo or "").upper() if c.isalnum())


def formatar_codigo(bruto: str) -> str:
    return "-".join(bruto[i:i + 4] for i in range(0, len(bruto), 4))


class ServicoAutenticacao:
    def __init__(self, usuarios: RepositorioUsuarios, hasheador: HasheadorSenha) -> None:
        self._usuarios = usuarios
        self._hasheador = hasheador
        self._falhas: dict[str, tuple[int, float]] = {}      # login -> (tentativas erradas, bloqueado até)

    def garantir_administrador_inicial(self) -> None:
        """Na primeira execução cria 'admin' com senha provisória (troca obrigatória)."""
        if self._usuarios.listar():
            return
        self._usuarios.salvar(Usuario(
            login="admin", nome="Administrador", perfil=Perfil.ADMINISTRADOR,
            senha_hash=self._hasheador.gerar(SENHA_INICIAL), deve_trocar_senha=True,
        ))

    def administrador_com_senha_provisoria(self) -> bool:
        """Usado na tela de login para lembrar o acesso inicial (admin / admin123)."""
        return any(u.login == "admin" and u.deve_trocar_senha and u.ativo for u in self._usuarios.listar())

    def entrar(self, login: str, senha: str) -> Usuario:
        usuario = self._usuarios.buscar_por_login((login or "").strip().lower())
        if (usuario is None or not usuario.ativo
                or not self._hasheador.verificar(senha or "", usuario.senha_hash)):
            raise AutenticacaoInvalida("Usuário ou senha inválidos.")
        return usuario

    def alterar_propria_senha(self, usuario: Usuario, senha_atual: str, nova_senha: str) -> None:
        if not self._hasheador.verificar(senha_atual or "", usuario.senha_hash):
            raise AutenticacaoInvalida("A senha atual está incorreta.")
        validar_senha(nova_senha)
        if nova_senha == senha_atual:
            raise ErroDeRegra("A nova senha deve ser diferente da atual.")
        usuario.senha_hash = self._hasheador.gerar(nova_senha)
        usuario.deve_trocar_senha = False
        self._usuarios.salvar(usuario)

    # ---- administração de usuários (somente administrador)
    def listar(self, ator: Usuario) -> list[Usuario]:
        exigir(ator, Permissao.GERENCIAR_USUARIOS)
        return self._usuarios.listar()

    def criar(self, ator: Usuario, login: str, nome: str, senha: str, perfil: Perfil) -> Usuario:
        exigir(ator, Permissao.GERENCIAR_USUARIOS)
        login = validar_login(login)
        nome = validar_texto(nome, "o nome", 60)
        validar_senha(senha)
        if self._usuarios.buscar_por_login(login):
            raise ErroDeRegra(f"Já existe um usuário '{login}'.")
        return self._usuarios.salvar(Usuario(
            login=login, nome=nome, perfil=perfil,
            senha_hash=self._hasheador.gerar(senha), deve_trocar_senha=True,
        ))

    def redefinir_senha(self, ator: Usuario, login: str, nova_senha: str) -> None:
        exigir(ator, Permissao.GERENCIAR_USUARIOS)
        validar_senha(nova_senha)
        alvo = self._obter(login)
        alvo.senha_hash = self._hasheador.gerar(nova_senha)
        alvo.deve_trocar_senha = True
        self._usuarios.salvar(alvo)

    def definir_ativo(self, ator: Usuario, login: str, ativo: bool) -> None:
        exigir(ator, Permissao.GERENCIAR_USUARIOS)
        alvo = self._obter(login)
        if not ativo:
            if alvo.id == ator.id:
                raise ErroDeRegra("Você não pode desativar o próprio usuário.")
            outros = [u for u in self._usuarios.listar()
                      if u.ativo and u.perfil is Perfil.ADMINISTRADOR and u.id != alvo.id]
            if alvo.perfil is Perfil.ADMINISTRADOR and not outros:
                raise ErroDeRegra("É preciso manter ao menos um administrador ativo.")
        alvo.ativo = ativo
        self._usuarios.salvar(alvo)

    # ---- recuperação de senha
    def gerar_codigo_recuperacao(self, usuario: Usuario, senha_atual: str) -> str:
        """Cria um novo código de recuperação (o anterior deixa de valer). Só aparece nesta chamada."""
        if not self._hasheador.verificar(senha_atual or "", usuario.senha_hash):
            raise AutenticacaoInvalida("A senha atual está incorreta.")
        return self._emitir_codigo(usuario)

    def _emitir_codigo(self, usuario: Usuario) -> str:
        bruto = "".join(secrets.choice(_ALFABETO) for _ in range(16))
        usuario.codigo_recuperacao_hash = self._hasheador.gerar(bruto)
        self._usuarios.salvar(usuario)
        return formatar_codigo(bruto)

    def emitir_codigo_se_faltar(self, usuario: Usuario) -> str | None:
        """Usado após a troca obrigatória de senha: garante que o usuário tenha um código guardado."""
        return None if usuario.codigo_recuperacao_hash else self._emitir_codigo(usuario)

    def tem_codigo_recuperacao(self, login: str) -> bool:
        u = self._usuarios.buscar_por_login((login or "").strip().lower())
        return bool(u and u.codigo_recuperacao_hash)

    def recuperar_senha(self, login: str, codigo: str, nova_senha: str) -> str:
        """Esqueci minha senha: confere o código, define a nova senha e devolve um NOVO código (o usado é invalidado)."""
        chave = (login or "").strip().lower()
        falhas, bloqueado_ate = self._falhas.get(chave, (0, 0.0))
        if time.monotonic() < bloqueado_ate:
            espera = int(bloqueado_ate - time.monotonic()) + 1
            raise ErroDeRegra(f"Muitas tentativas. Aguarde {espera} segundos e tente de novo.")
        validar_senha(nova_senha)
        usuario = self._usuarios.buscar_por_login(chave)
        valido = bool(usuario and usuario.ativo and usuario.codigo_recuperacao_hash
                      and self._hasheador.verificar(normalizar_codigo(codigo), usuario.codigo_recuperacao_hash))
        if not valido:
            falhas += 1
            self._falhas[chave] = (0, time.monotonic() + BLOQUEIO_SEGUNDOS) if falhas >= MAX_TENTATIVAS else (falhas, 0.0)
            raise AutenticacaoInvalida("Usuário ou código de recuperação inválidos.")
        self._falhas.pop(chave, None)
        usuario.senha_hash = self._hasheador.gerar(nova_senha)
        usuario.deve_trocar_senha = False
        return self._emitir_codigo(usuario)

    def redefinir_localmente(self, login: str, nova_senha: str) -> None:
        """Último recurso, só com acesso à máquina (script ou arquivo na pasta de dados): senha provisória."""
        validar_senha(nova_senha)
        alvo = self._obter(login)
        alvo.senha_hash = self._hasheador.gerar(nova_senha)
        alvo.deve_trocar_senha = True
        alvo.ativo = True
        alvo.codigo_recuperacao_hash = ""      # o código antigo é cancelado; um novo é emitido na troca da senha
        self._falhas.pop(alvo.login, None)
        self._usuarios.salvar(alvo)

    def _obter(self, login: str) -> Usuario:
        usuario = self._usuarios.buscar_por_login((login or "").strip().lower())
        if usuario is None:
            raise NaoEncontrado(f"Usuário '{login}' não encontrado.")
        return usuario
