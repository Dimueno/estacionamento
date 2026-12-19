"""Esquema do banco SQLite (versão 2). Valores em dinheiro são guardados em centavos (inteiros)."""

VERSAO_ESQUEMA = 5

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    login TEXT NOT NULL UNIQUE COLLATE NOCASE,
    nome TEXT NOT NULL,
    perfil TEXT NOT NULL CHECK (perfil IN ('OPERADOR', 'ADMINISTRADOR')),
    senha_hash TEXT NOT NULL,
    ativo INTEGER NOT NULL DEFAULT 1,
    deve_trocar_senha INTEGER NOT NULL DEFAULT 0,
    codigo_recuperacao_hash TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS configuracao (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    data_nascimento TEXT,
    telefone TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    sexo TEXT NOT NULL DEFAULT 'NAO_INFORMADO',
    ativo INTEGER NOT NULL DEFAULT 1,
    plano_nome TEXT,
    plano_valor_centavos INTEGER,
    plano_dia_vencimento INTEGER CHECK (plano_dia_vencimento IS NULL OR plano_dia_vencimento BETWEEN 1 AND 28),
    plano_proximo_vencimento TEXT,
    cpf TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS veiculos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id INTEGER NOT NULL REFERENCES clientes (id) ON DELETE CASCADE,
    placa TEXT NOT NULL UNIQUE,
    modelo TEXT NOT NULL DEFAULT '',
    cor TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    placa TEXT NOT NULL,
    modelo TEXT NOT NULL DEFAULT '',
    cor TEXT NOT NULL DEFAULT '',
    tipo_cliente TEXT NOT NULL CHECK (tipo_cliente IN ('HORISTA', 'DIARISTA', 'MENSALISTA')),
    entrada TEXT NOT NULL,
    saida TEXT,
    valor_centavos INTEGER,
    desconto_centavos INTEGER,
    forma_pagamento TEXT,
    cliente_id INTEGER REFERENCES clientes (id),
    usuario_id INTEGER REFERENCES usuarios (id),
    saida_usuario_id INTEGER REFERENCES usuarios (id)
);
CREATE INDEX IF NOT EXISTS ix_tickets_placa ON tickets (placa);
CREATE INDEX IF NOT EXISTS ix_tickets_entrada ON tickets (entrada);
CREATE INDEX IF NOT EXISTS ix_tickets_cliente ON tickets (cliente_id, tipo_cliente, entrada);
CREATE UNIQUE INDEX IF NOT EXISTS ux_tickets_placa_aberta
    ON tickets (placa) WHERE saida IS NULL;

CREATE TABLE IF NOT EXISTS caixas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios (id),
    aberto_em TEXT NOT NULL,
    valor_abertura_centavos INTEGER NOT NULL,
    fechado_em TEXT,
    valor_contado_centavos INTEGER,
    fechado_por_id INTEGER REFERENCES usuarios (id)
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_caixa_aberto_por_usuario
    ON caixas (usuario_id) WHERE fechado_em IS NULL;

CREATE TABLE IF NOT EXISTS pagamentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    caixa_id INTEGER NOT NULL REFERENCES caixas (id),
    valor_centavos INTEGER NOT NULL CHECK (valor_centavos >= 0),
    forma TEXT NOT NULL,
    origem TEXT NOT NULL,
    tipo_cliente TEXT NOT NULL,
    data_hora TEXT NOT NULL,
    descricao TEXT NOT NULL DEFAULT '',
    referencia_id INTEGER,
    valor_recebido_centavos INTEGER,
    troco_centavos INTEGER,
    autorizacao TEXT NOT NULL DEFAULT '',
    referencia_externa TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_pagamentos_data ON pagamentos (data_hora);

CREATE TABLE IF NOT EXISTS notas_fiscais (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL REFERENCES tickets (id),
    numero INTEGER,
    serie TEXT NOT NULL DEFAULT '1',
    status TEXT NOT NULL,
    tomador_json TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL,
    descricao TEXT NOT NULL DEFAULT '',
    emitida_em TEXT NOT NULL,
    ambiente TEXT NOT NULL,
    provedor TEXT NOT NULL,
    codigo_verificacao TEXT NOT NULL DEFAULT '',
    erro TEXT NOT NULL DEFAULT '',
    usuario_id INTEGER REFERENCES usuarios (id)
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_nota_por_ticket ON notas_fiscais (ticket_id) WHERE status <> 'CANCELADA';

CREATE TABLE IF NOT EXISTS tomadores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    documento TEXT NOT NULL UNIQUE,
    nome TEXT NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    telefone TEXT NOT NULL DEFAULT '',
    cep TEXT NOT NULL DEFAULT '',
    logradouro TEXT NOT NULL DEFAULT '',
    numero TEXT NOT NULL DEFAULT '',
    complemento TEXT NOT NULL DEFAULT '',
    bairro TEXT NOT NULL DEFAULT '',
    cidade TEXT NOT NULL DEFAULT '',
    uf TEXT NOT NULL DEFAULT '',
    inscricao_municipal TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS tomador_placas (
    placa TEXT PRIMARY KEY,
    tomador_id INTEGER NOT NULL REFERENCES tomadores (id)
);
"""

# Esquema da versão 1 (somente para testar a migração).
ESQUEMA_V1 = """
CREATE TABLE usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT, login TEXT NOT NULL UNIQUE COLLATE NOCASE, nome TEXT NOT NULL,
    perfil TEXT NOT NULL CHECK (perfil IN ('OPERADOR', 'ADMINISTRADOR')), senha_hash TEXT NOT NULL,
    ativo INTEGER NOT NULL DEFAULT 1, deve_trocar_senha INTEGER NOT NULL DEFAULT 0);
CREATE TABLE configuracao (chave TEXT PRIMARY KEY, valor TEXT NOT NULL);
CREATE TABLE mensalistas (
    id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL, telefone TEXT NOT NULL DEFAULT '',
    placa TEXT NOT NULL, modelo TEXT NOT NULL, cor TEXT NOT NULL, plano TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL CHECK (valor_centavos >= 0),
    dia_vencimento INTEGER NOT NULL CHECK (dia_vencimento BETWEEN 1 AND 28),
    proximo_vencimento TEXT NOT NULL, ativo INTEGER NOT NULL DEFAULT 1);
CREATE UNIQUE INDEX ux_mensalistas_placa_ativa ON mensalistas (placa) WHERE ativo = 1;
CREATE TABLE tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT, placa TEXT NOT NULL, modelo TEXT NOT NULL, cor TEXT NOT NULL,
    tipo_cliente TEXT NOT NULL CHECK (tipo_cliente IN ('HORISTA', 'DIARISTA', 'MENSALISTA')),
    entrada TEXT NOT NULL, saida TEXT, valor_centavos INTEGER, forma_pagamento TEXT,
    mensalista_id INTEGER REFERENCES mensalistas (id), usuario_id INTEGER REFERENCES usuarios (id));
CREATE INDEX ix_tickets_placa ON tickets (placa);
CREATE INDEX ix_tickets_entrada ON tickets (entrada);
CREATE UNIQUE INDEX ux_tickets_placa_aberta ON tickets (placa) WHERE saida IS NULL;
CREATE TABLE caixas (
    id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id INTEGER NOT NULL REFERENCES usuarios (id),
    aberto_em TEXT NOT NULL, valor_abertura_centavos INTEGER NOT NULL, fechado_em TEXT,
    valor_contado_centavos INTEGER);
CREATE UNIQUE INDEX ux_caixa_unico_aberto ON caixas ((1)) WHERE fechado_em IS NULL;
CREATE TABLE pagamentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT, caixa_id INTEGER NOT NULL REFERENCES caixas (id),
    valor_centavos INTEGER NOT NULL CHECK (valor_centavos >= 0), forma TEXT NOT NULL, origem TEXT NOT NULL,
    tipo_cliente TEXT NOT NULL, data_hora TEXT NOT NULL, descricao TEXT NOT NULL DEFAULT '',
    referencia_id INTEGER);
CREATE INDEX ix_pagamentos_data ON pagamentos (data_hora);
"""
