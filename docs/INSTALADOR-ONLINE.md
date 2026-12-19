# Alternativa futura: instalador pequeno que baixa o programa de uma Release

**Status:** ideia documentada, ainda **não implementada**. Hoje o `Instalar_Estacionamento.exe` (~31 MB) leva o programa dentro dele.

## A ideia
Um instalador de poucos MB que, ao rodar, **baixa o `Estacionamento.exe` pronto** da última Release do GitHub e faz a mesma instalação de hoje (pasta, atalhos, registro, desinstalador). Não clona o repositório nem compila nada: quem instala **não precisa de Python nem de Git**, só de internet.

| | Instalador completo (hoje) | Instalador que baixa (alternativa) |
|---|---|---|
| Tamanho do instalador | ~31 MB | ~8 a 10 MB (só Python + Tkinter) |
| Funciona sem internet | sim | não |
| Programa sempre na última versão | não (versão embutida) | sim |
| Depende de uma Release publicada | não | **sim** |

> Compilar na máquina do cliente (clonar + build) foi avaliado e descartado: exigiria Python, Git e o PyInstaller lá, levaria minutos e poderia falhar.

## Passo a passo para implementar

1. **Publicar uma Release** com o programa:
   * gere `dist\Estacionamento.exe` (`scripts\gerar_executavel.ps1`);
   * em https://github.com/Dimueno/estacionamento/releases/new crie a tag `v1.0.0` e anexe o `Estacionamento.exe` e o arquivo `Estacionamento.exe.sha256` (gerado com `Get-FileHash dist\Estacionamento.exe -Algorithm SHA256`).
2. **Criar o instalador leve** (`instalador/instalar_online.py`, reaproveitando `src/estacionamento/instalador.py`):
   * trocar `_copiar` por um download de `https://github.com/Dimueno/estacionamento/releases/latest/download/Estacionamento.exe` (`urllib.request`, com **barra de progresso** real: ler `Content-Length` e atualizar a barra);
   * baixar também o `.sha256` e **conferir o hash** antes de instalar (apagar o arquivo e avisar se não bater);
   * tratar falhas: sem internet, proxy, Release inexistente (HTTP 404), disco cheio; mostrar mensagem clara e não deixar instalação pela metade (baixar para uma pasta temporária e só então mover);
   * manter as orientações de uso na tela durante o download.
3. **Gerar** com o PyInstaller sem embutir o programa e excluindo módulos não usados:
   ```powershell
   py -m PyInstaller --noconfirm --clean --onefile --windowed --name Instalar_Estacionamento_Online `
       --icon src\estacionamento\interface\recursos\icone.ico --paths src `
       --exclude-module PIL --exclude-module openpyxl --exclude-module segno `
       --add-data "LICENSE;." instalador\instalar_online.py
   ```
4. **Testar**: instalar com internet; sem internet (deve falhar com aviso e sem sujeira); com hash errado (deve recusar); desinstalar e conferir que não sobrou nada (pasta, atalhos, registro).
5. **Documentar** no README os dois instaladores e qual escolher.

## Observações
* O instalador baixa sempre a **última** Release; para fixar uma versão use `.../releases/download/v1.0.0/Estacionamento.exe`.
* O aviso do SmartScreen continua (o instalador não é assinado). Um certificado de assinatura de código é a única forma de eliminá-lo.
* Automação opcional: um workflow do **GitHub Actions** pode compilar o programa e anexar o `.exe` e o `.sha256` à Release a cada nova tag, sem depender da sua máquina.
