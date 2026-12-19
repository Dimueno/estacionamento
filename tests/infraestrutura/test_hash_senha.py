from estacionamento.infraestrutura.seguranca.hash_senha import HasheadorScrypt


def test_hash_nao_guarda_senha_em_texto_puro():
    h = HasheadorScrypt()
    resultado = h.gerar("minhaSenha123")
    assert "minhaSenha123" not in resultado
    assert resultado.startswith("scrypt$")


def test_verifica_senha_correta_e_incorreta():
    h = HasheadorScrypt()
    resultado = h.gerar("minhaSenha123")
    assert h.verificar("minhaSenha123", resultado)
    assert not h.verificar("outraSenha", resultado)


def test_mesma_senha_gera_hashes_diferentes_por_causa_do_sal():
    h = HasheadorScrypt()
    assert h.gerar("abc12345") != h.gerar("abc12345")


def test_hash_corrompido_nao_valida_nem_quebra():
    assert not HasheadorScrypt().verificar("x", "lixo")
    assert not HasheadorScrypt().verificar("x", "scrypt$a$b$c$d$e")
