[![English](https://img.shields.io/badge/Read_in-English-009C3B?style=flat)](README.en.md)

# 🅿 Sistema de Estacionamento (Desktop)

Sistema de gerenciamento de **um estacionamento**, para computador, instalável no Windows, com banco de dados local (SQLite).
Projeto de portfólio com **regra de negócio real** e arquitetura em camadas: o **núcleo de regras não depende da interface nem do banco**, então pode ser reaproveitado, sem reescrever, em uma versão web.

![Pátio](docs/prints/02-patio.png)

## Funcionalidades

| # | Recurso | Detalhes |
|---|---------|----------|
| 1 | **Pátio (página principal)** | Entrada **só com a placa**; ao clicar em *Registrar entrada* aparece, dentro do próprio quadro, a escolha do serviço (Horista · Diarista · Mensalista), com data/hora automáticas (com segundos), saída por placa (lista dos veículos no pátio) ou por **leitor de QR Code / código de barras**, e lista dos veículos estacionados em tempo real, com **filtros** (busca por placa/veículo/cliente, serviço, tempo de permanência e com/sem cadastro) |
| 2 | **Hora da internet** | O relógio é sincronizado com a hora mundial (lendo o cabeçalho `Date` de google/cloudflare/microsoft; nenhum dado seu é enviado). Sem internet, usa o relógio do computador sozinho |
| 3 | **Clientes (cadastro opcional)** | Nome, nascimento, contato, e-mail, sexo e **quantas placas precisar** (botão *Incluir placa*). Ao digitar uma placa sem cadastro, o sistema pergunta se deseja cadastrar |
| 4 | **Horista, diarista e mensalista** | Escolhidos na hora da entrada. Diarista e mensalista **exigem cliente cadastrado**; mensalista exige plano. A antiga aba de mensalistas virou parte do fluxo do pátio |
| 5 | **Recibos térmicos** | Prévia na tela e botão **Imprimir**: dados do estacionamento, **placa em destaque**, entrada com segundos, horário de funcionamento, regras curtas e **QR Code** do ticket. A saída gera outro recibo com tempo total, desconto e forma de pagamento |
| 6 | **Pagamento** | Dinheiro, cartão de crédito, cartão de débito e Pix. Mensalistas têm o **pagamento mensal fixo** (vencimento avança um mês; atraso destacado; bloqueio opcional de entrada) |
| 7 | **Caixa por usuário** | O caixa **precisa ser aberto no primeiro login do dia** (bloqueia o uso até abrir). Ao fechar o programa, um **lembrete não bloqueante** pede para fechar o caixa. Fica registrado quem abriu e quem fechou. Ao escolher *Sim, fechar o caixa* ao sair, o sistema leva à tela do Caixa para a conferência completa. O campo do troco já abre selecionado |
| 8 | **Perfis** | **Administrador**: tudo (configurações, empresa, relatórios, caixas de todos, usuários). **Usuário comum**: entrada/saída, clientes e o próprio caixa |
| 9 | **Configurações (só administrador)** | Dados da empresa e regras do recibo, preços, **desconto de fidelidade** por categoria, impressoras, leitor e usuários |
| 10 | **Desconto de fidelidade** | Quem usar o serviço **N vezes no mês** ganha **X% de desconto**; vale para **horista (contado pela placa), diarista e mensalista**; cada categoria liga/desliga e é configurável separadamente |
| 11 | **Relatórios** | Faturamento por período, por tipo de cliente e ocupação por horário, com exportação em **CSV** e **XLSX** |
| 12 | **Backup e restauração** | Backup com um clique (API de backup do SQLite) e **restauração** pela tela *Configurações › Backup e atualização*, com validação do arquivo e cópia de segurança antes de substituir |
| 13 | **Histórico permanente de caixas** | Todos os caixas ficam guardados **sem limite**, com cada lançamento: placa, cliente, entrada/saída, forma de pagamento e valor (consulta por período e exportação) |
| 15 | **Recuperação de senha** | (1) **Código de recuperação** de 16 caracteres, mostrado uma única vez após a primeira troca de senha (guardado só como hash; pode ser gerado de novo no menu lateral) e usado em *Esqueci minha senha* na tela de login, com bloqueio após 5 tentativas erradas; (2) o **administrador redefine** a senha de qualquer funcionário; (3) **último recurso** (exige acesso ao computador): arquivo `REDEFINIR_SENHA_ADMIN.txt` na pasta de dados com a nova senha provisória, ou `py scripts\redefinir_senha.py` |
| 16 | **Cadastro validado** | Tudo em **CAIXA ALTA** (menos o e-mail); **CPF** com dígito verificador e máscara `000.000.000-00`; data `DD/MM/AAAA` com máscara e **avisos** para idade muito alta ou muito baixa; telefone formatado como `(00) 9 0000-0000` (celular) ou `(00) 0000-0000` (fixo); e-mail validado |
| 17 | **Pagamento na saída** | **Dinheiro**: informa o valor recebido e mostra o **troco**. **Pix**: gera o **QR Code (BR Code)** da conta com o valor e o "copia e cola". **Cartão**: valor, débito/crédito e **código de autorização** (máquina avulsa ou simulador de TEF). Tudo vai no recibo, junto com o **nome do operador** |
| 18 | **Nota fiscal (NFS-e)** | Opção *Cliente quer nota fiscal* na saída abre o cadastro do tomador (CPF/CNPJ, endereço, e-mail…, tudo validado e em caixa alta). Funciona hoje em **ambiente de teste (simulado, sem valor fiscal)**, com o encaixe pronto para um emissor real; se o emissor falhar, a nota fica **PENDENTE** e a saída é registrada mesmo assim |
| 19 | **Logo da empresa** | *Configurações › Estacionamento*: escolha uma imagem e ela passa a sair no topo dos recibos (tela e impressora térmica) |
| 20 | **Backup automático ao fechar** | Toda vez que o sistema é encerrado ele gera uma cópia em `backups/` (`backup_fechamento_AAAAMMDD_HHMMSS.db`) com **barra de progresso**, confere a integridade da cópia, mostra **o caminho onde salvou** (com botão *Abrir pasta*) e só então libera o botão **Encerrar**. Mantém as 30 cópias mais recentes |
| 21 | **2ª via de recibo e de nota fiscal** | *Caixa › 2ª via (recibo / nota)*: filtro por **nome ou placa** e período, lista as compras (saídas e mensalidades) e reimprime o **recibo** (marcado *2ª VIA*, com o operador original) ou a **nota fiscal**. Se a compra não teve nota, oferece emitir na hora; se está pendente, tenta reenviar |
| 22 | **Cadastro salvo de quem pede nota** | Quem pede nota fica salvo (CPF/CNPJ é a chave, sem duplicar) e **ligado à placa**: na próxima saída da mesma placa os dados já vêm preenchidos. A janela tem um campo para **buscar** (nome, CPF/CNPJ ou placa) e o botão **＋ Novo cadastro** |
| 14 | **Atualizações sem perder dados** | Os dados ficam fora do `.exe`: basta trocar o executável. Mudanças de estrutura do banco são aplicadas sozinhas, após guardar uma cópia em `backups/`; um banco mais novo que o programa é recusado com aviso |

Segurança e qualidade: senhas com **hash scrypt + sal**, troca obrigatória da senha provisória, validação de placa (**antiga `ABC-1234` e Mercosul `ABC1D23`**), valores em `Decimal` (sem erros de centavos) e gravações compostas em **transação** (saída + pagamento: tudo ou nada).

## Regras de cobrança

Com tolerância **T** (minutos):

* **Horista** – **sem tolerância e sem período gratuito**: a 1ª hora já é devida na entrada, e cada hora iniciada soma a hora adicional (1ª hora R$ 8, adicional R$ 8: 1h05 já são 2 horas = R$ 16). **Fração opcional** (*Configurações › Preços*: 10, 15, 20 ou 30 min): a 1ª hora é **fechada**; depois dela, cada fração iniciada custa `hora_adicional × minutos ÷ 60`. Ex. (1ª hora R$ 8, adicional R$ 8, fração de 30 min): entrou R$ 8; 1h R$ 8; 1h01 R$ 12; 1h31 R$ 16. Com fração de 20 min cada fração custa 1/3 da adicional; com 15 min, 1/4.
* **Diarista** – `dias = teto((permanência − T) / 24 h)`, no mínimo 1; `valor = dias × diária`. Com o desconto de fidelidade ligado, a partir do N-ésimo uso no mês (contando o atual) aplica-se o percentual configurado.
* **Mensalista** – sem cobrança na saída; a receita vem da mensalidade. Está **atrasado** quando a data de hoje passa do vencimento; pagar quita o vencimento mais antigo e avança um mês. O desconto de fidelidade, se ligado, incide na mensalidade conforme os usos no mês.

## Impressão, leitor e hora da internet

* **Impressora térmica (ESC/POS)**: *Configurações › Impressão e leitor*. Escolha o modo **Impressora térmica**, a impressora instalada no Windows e a largura do papel (58 mm ou 80 mm). Imprime QR Code e código de barras e corta o papel. Para testar sem impressora, use **Salvar em arquivo de texto**; também há o modo **Impressora comum do Windows** (texto).
* **Leitor de QR Code / código de barras**: leitores USB funcionam como um teclado (digitam o código e apertam Enter), sem driver. Na saída, clique no ícone de código de barras e leia o ticket; ou apenas digite a placa.
* **Hora da internet**: liga/desliga em *Configurações › Preços e descontos*.
* **Modelo e cor por placa**: não existe API pública gratuita e confiável; por isso o veículo é informado manualmente no cadastro (a arquitetura permite plugar um serviço de consulta depois).

> Observação honesta: a impressão em equipamento físico depende do modelo da impressora (ESC/POS é o padrão da maioria das térmicas, mas pode variar). Se algo sair desalinhado, ajuste a largura do papel ou use o modo texto.

## Arquitetura

```
estacionamento/
├── iniciar.py / executar.bat        # atalhos para rodar
├── pyproject.toml, requirements*.txt
├── instalador/instalar.py           # ponto de entrada do instalador
├── (src/estacionamento/instalador.py: assistente de instalação e desinstalador, Tkinter)
├── scripts/
│   ├── popular_dados_exemplo.py     # dados de exemplo (14 dias de movimento)
│   ├── gerar_executavel.ps1         # build do .exe (PyInstaller)
│   ├── gerar_instalador.ps1         # build do instalador (assistente + desinstalador)
│   └── gerar_prints.py              # prints das telas para este README
├── docs/prints/
├── src/estacionamento/
│   ├── nucleo/                      # REGRAS DE NEGÓCIO (Python puro, sem Tkinter/SQLite)
│   │   ├── entidades/               # Ticket, Cliente, Veículo, Usuário, Caixa, TabelaPrecos...
│   │   ├── regras/                  # cobranca, descontos, mensalidade, vagas, caixa, recibo, validacao, permissoes
│   │   ├── portas/                  # interfaces (Protocol) que a infraestrutura implementa
│   │   └── servicos/                # estacionamento, clientes, caixa, relatorios,
│   │                                #   autenticacao, configuracao, impressao, backup
│   ├── infraestrutura/              # implementa as portas
│   │   ├── banco/                   # conexão, esquema + migração v1→v2, repositórios SQLite
│   │   ├── seguranca/hash_senha.py  # scrypt
│   │   ├── impressao.py             # ESC/POS (RAW no spooler), texto, arquivo; QR Code
│   │   ├── relogio.py               # relógio do sistema / sincronizado com a internet
│   │   └── exportacao.py            # CSV e XLSX
│   ├── interface/                   # telas Tkinter (menu lateral; só chamam os serviços)
│   ├── composicao.py                # monta as camadas
│   └── main.py
└── tests/                           # pytest: núcleo e integração com SQLite em memória
```

Fluxo de dependência: `interface → nucleo ← infraestrutura`. Na versão web, basta trocar `interface/` por uma API/HTTP e implementar as portas com outro banco; `nucleo/` segue igual. O recibo é descrito no núcleo (`Recibo`) e renderizado pela infraestrutura (texto/ESC/POS) e pela interface (prévia).

## Instalação (para usar o programa)

Gere o **`Instalar_Estacionamento.exe`** com `scripts\gerar_instalador.ps1` (veja *Como gerar o executável*) e dê dois cliques nele. **Não precisa de Python nem de administrador**: a instalação é por usuário, em `%LOCALAPPDATA%\Programs\Estacionamento`.

| 1. Boas-vindas | 2. Licença | 3. Opções |
|---|---|---|
| ![Boas-vindas](docs/prints/20-instalador-boas-vindas.png) | ![Licença](docs/prints/21-instalador-licenca.png) | ![Opções](docs/prints/22-instalador-opcoes.png) |

| 4. Instalando (com orientações de uso) | 5. Concluído |
|---|---|
| ![Progresso](docs/prints/23-instalador-progresso.png) | ![Concluído](docs/prints/24-instalador-concluido.png) |

**Passo a passo**
1. Execute `Instalar_Estacionamento.exe` (o Windows pode mostrar o aviso *SmartScreen* por o arquivo não ter assinatura digital: clique em *Mais informações › Executar assim mesmo*).
2. Leia e aceite a licença e escolha a pasta de destino (ou mantenha a sugerida).
3. Marque o que desejar: **atalho na Área de Trabalho**, **atalhos no Menu Iniciar** (programa e desinstalador), **iniciar com o Windows** e **abrir ao concluir**.
4. Clique em **Instalar**. Enquanto os arquivos são copiados, o assistente mostra **orientações de uso** (primeiro acesso, caixa, entrada e saída, nota fiscal, backup).
5. Ao concluir, abra o **Estacionamento** pelo atalho. Primeiro acesso: **`admin` / `admin123`**; o sistema pede a troca da senha.

**Atualizar:** rode o instalador novo por cima; o programa é trocado e **os dados continuam intactos** (ficam em `%LOCALAPPDATA%\Estacionamento`, fora da pasta do programa).

### Desinstalar (remove tudo)
* **Configurações do Windows › Aplicativos › Estacionamento › Desinstalar**, ou
* atalho **Desinstalar Estacionamento** no Menu Iniciar, ou
* `Desinstalar.exe` na pasta do programa (uma cópia do próprio programa que roda em modo desinstalar; modo silencioso para TI: `Desinstalar.exe --silencioso`, e `--manter-dados` para guardar o banco).

Remove o programa, o desinstalador, os atalhos, a inicialização com o Windows e **todas as chaves de registro**. Uma caixa marcada por padrão apaga também **os seus dados** (banco, backups, recibos e logotipo); desmarque para guardá-los. O programa não deixa nada no registro além das chaves de instalação, e ao desinstalar a pasta é apagada por completo.

## Manual de uso

1. **Entrar:** use `admin` / `admin123` no primeiro acesso e troque a senha. Em *Configurações › Usuários* crie um usuário para cada operador (o administrador vê tudo; o comum opera pátio, clientes e o próprio caixa). O ícone de **olho** mostra a senha digitada; esqueceu? *Esqueci minha senha* usa o código de recuperação.
2. **Configurar (administrador):** em *Configurações* preencha os dados da empresa, preços, regras de hora (hora cheia ou frações de 15/20/30 min), descontos de fidelidade, logotipo, impressora/leitor e *Pagamentos e fiscal* (chave Pix, nota fiscal).
3. **Abrir o caixa:** no primeiro login do dia informe o **troco inicial**; sem caixa aberto o pátio fica bloqueado.
4. **Registrar a entrada:** no **Pátio**, digite a placa e clique em *Registrar entrada*; escolha **Horista**, **Diarista** ou **Mensalista** no próprio quadro (diarista e mensalista pedem cliente cadastrado). O recibo de entrada sai com **QR Code**.
5. **Registrar a saída:** escolha a placa na lista (ou leia o QR Code/código de barras do ticket) e clique em *Registrar saída*. Veja o valor e escolha o pagamento: **dinheiro** (informe o recebido e veja o troco), **Pix** (QR Code + copia e cola) ou **cartão** (débito/crédito e autorização). Marque *Cliente quer nota fiscal* se for o caso.
6. **Nota fiscal:** na janela de dados, **busque um cadastro já salvo** (nome, CPF/CNPJ ou placa) ou clique em **＋ Novo cadastro**. O CEP preenche o endereço sozinho. O cliente fica salvo e, na próxima vez que a **mesma placa** sair, os dados já vêm preenchidos.
7. **2ª via:** em **Caixa › 2ª via (recibo / nota)** filtre por **nome ou placa** e período, selecione a compra e reimprima o **recibo** ou a **nota fiscal** (se não houver nota, o sistema oferece emitir).
8. **Filtrar o pátio:** a barra acima da lista busca por placa/veículo/cliente e filtra por serviço, tempo de permanência e com/sem cadastro.
9. **Fechar o caixa:** ao fim do turno, em **Caixa › Fechar caixa**, informe o valor contado; o sistema compara com o esperado. Tudo fica no **histórico permanente**.
10. **Relatórios e backup:** *Relatórios* exporta CSV/XLSX; *Configurações › Backup e atualização* faz e restaura backups. Ao **fechar o programa** é gerado um backup automático (barra de progresso, caminho salvo e botão *Encerrar*).

## Como rodar a partir do código (desenvolvimento)

Requisitos: **Windows**, **Python 3.10+** (com Tkinter, que já vem no instalador oficial).

```powershell
git clone <url-do-repositorio> estacionamento
cd estacionamento
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements-dev.txt
```

## Pix, cartão e nota fiscal: o que é real e o que é simulado

| Recurso | Hoje | Para produção |
|---|---|---|
| **Pix** | QR Code no padrão BR Code (CRC16) com a chave configurada; recebimento confirmado à mão | API de cobrança Pix de um PSP/banco (Efí, Mercado Pago, Asaas, Itaú, Bradesco…): `POST /cob` + **webhook** de confirmação |
| **Cartão** | Máquina avulsa (digita a autorização) ou simulador | **TEF** integrado (Stone, Cielo, Rede, Paygo, SiTef) ou Mercado Pago Point |
| **Nota fiscal** | Simulada, sem valor fiscal | Estacionamento é **serviço (NFS-e, LC 116 item 11.01)**: certificado digital + provedor (Nuvem Fiscal, Focus NFe, eNotas, PlugNotas, NFe.io) ou o padrão nacional da NFS-e |

Os três ficam atrás de *portas* (`ProvedorPix`, `ProvedorCartao`, `EmissorNotaFiscal`): trocar o simulador por um provedor real não mexe nas regras nem na tela. Ajustes em *Configurações › Pagamentos e fiscal*.

## Como rodar

```powershell
py iniciar.py        # ou dê dois cliques em executar.bat
```

Na **primeira execução o banco é criado automaticamente** em `%LOCALAPPDATA%\Estacionamento\estacionamento.db`
(para usar outra pasta, defina a variável de ambiente `ESTACIONAMENTO_DADOS`). O acesso inicial é **`admin` / `admin123`**, e o sistema exige a troca da senha no primeiro login. Em seguida o caixa do dia precisa ser aberto.

**Atualizando da versão anterior:** bancos criados na versão 1 são **migrados automaticamente** na primeira abertura (os mensalistas viram clientes com plano mensal; histórico e caixas são preservados).

### Dados de exemplo

```powershell
py scripts/popular_dados_exemplo.py            # popula o banco (se estiver vazio)
py scripts/popular_dados_exemplo.py --recriar  # apaga o banco e popula de novo
```

```powershell
py scripts/popular_dados_exemplo.py --complementar   # NÃO apaga nada: só acrescenta o usuário atendente e estadias de hoje
```

Cria 3 usuários (`admin` / `admin123`, `operador` / `operador123` e o usuário comum `atendente` / `atendente123`), 5 clientes (3 mensalistas, 1 atrasado, vários com mais de uma placa), dados da empresa, desconto de fidelidade para diaristas, 14 dias de movimento, caixas fechados e veículos no pátio — inclusive estadias **finalizadas e em aberto** de horista, diarista e mensalista abertas pelo `atendente`.

> Essas credenciais são só de **demonstração**; troque as senhas antes de usar de verdade.

### Testes

```powershell
py -m pytest
```

Cobrem cobrança, descontos de fidelidade, mensalidades, validações (placas antiga/Mercosul), vagas, caixa por usuário, permissões dos dois perfis, código do ticket/QR, recibos, bytes ESC/POS, impressão em arquivo, relógio com fallback, migração v1→v2, backup, exportação e os fluxos completos de entrada, saída e pagamento.

## Como gerar o executável (Windows)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\gerar_executavel.ps1
```

O script instala as dependências, roda os testes e executa o PyInstaller. O resultado fica em **`dist\Estacionamento.exe`** (arquivo único, sem janela de console). Para distribuir, basta copiar o `.exe`; o banco é criado sozinho na máquina de destino.

Depois, gere o **instalador** (assistente + desinstalador, feitos em Tkinter e empacotados com o PyInstaller; não depende de Inno Setup nem de NSIS):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\gerar_instalador.ps1
```

O resultado é **`dist\Instalar_Estacionamento.exe`**, o arquivo que deve ser entregue ao cliente (código em `src/estacionamento/instalador.py`; o desinstalador é uma cópia do próprio programa, por isso o instalador tem só ~31 MB). O instalador não é versionado no repositório: gere-o localmente ou anexe-o a uma Release. Há também um plano para um instalador pequeno que baixa o programa de uma Release: [docs/INSTALADOR-ONLINE.md](docs/INSTALADOR-ONLINE.md).

## Telas

| | |
|---|---|
| ![Login](docs/prints/01-login.png) **Login** | ![Pátio](docs/prints/02-patio.png) **Pátio (entrada só com placa, saída, lista)** |
| ![Serviço](docs/prints/03-patio-servico.png) **Tipo de serviço escolhido já na entrada** | ![Cadastro](docs/prints/04-cadastro-cliente.png) **Cadastro de cliente (várias placas, plano mensal)** |
| ![Recibo de entrada](docs/prints/05-recibo-entrada.png) **Recibo de entrada com QR Code** | ![Saída](docs/prints/06-saida-dinheiro-troco.png) **Saída: dinheiro com troco** |
| ![Recibo de saída](docs/prints/07-recibo-saida.png) **Recibo de saída** | ![Leitor](docs/prints/08-leitor.png) **Leitor de QR Code / código de barras** |
| ![Clientes](docs/prints/09-clientes.png) **Clientes** | ![Caixa](docs/prints/10-caixa.png) **Caixa** |
| ![Relatórios](docs/prints/11-relatorios.png) **Relatórios** | ![Configurações](docs/prints/12-configuracoes.png) **Configurações – estacionamento** |
| ![Preços](docs/prints/13-config-precos-descontos.png) **Preços e descontos de fidelidade** | ![Impressão](docs/prints/14-config-impressao.png) **Impressão e leitor** |
| ![Pix](docs/prints/06b-saida-pix-qrcode.png) **Saída: Pix com QR Code** | ![Cartão](docs/prints/06c-saida-cartao.png) **Saída: cartão com autorização** |
| ![Nota](docs/prints/07b-nota-fiscal-tomador.png) **Dados para a nota fiscal** | ![Fiscal](docs/prints/18-config-pagamentos-fiscal.png) **Pagamentos e fiscal** |
| ![Histórico](docs/prints/15-caixa-historico.png) **Histórico permanente de caixas** | ![Backup](docs/prints/17-config-backup.png) **Backup, restauração e atualização** |
| ![2ª via](docs/prints/19-caixa-segunda-via.png) **2ª via de recibo e nota fiscal** | ![Usuários](docs/prints/16-config-usuarios.png) **Usuários** |


### Licença
MIT — veja o arquivo [LICENSE](LICENSE).

### Contato do desenvolvedor
[![WhatsApp](https://img.shields.io/badge/WhatsApp-25D366?style=flat&logo=whatsapp&logoColor=white)](https://wa.me/5531999791000)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=flat&logo=linkedin&logoColor=white)](https://linkedin.com/in/nanndocruz)
[![Gmail](https://img.shields.io/badge/Gmail-EA4335?style=flat&logo=gmail&logoColor=white)](mailto:fernandocruzreis@gmail.com)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=flat&logo=github&logoColor=white)](https://github.com/Dimueno)

---
© 2026 Fernando Cruz · [GitHub](https://github.com/Dimueno)
