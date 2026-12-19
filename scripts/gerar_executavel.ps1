# Gera dist\Estacionamento.exe (um único arquivo, sem console) com o PyInstaller.
# Uso (na raiz do projeto):  powershell -ExecutionPolicy Bypass -File scripts\gerar_executavel.ps1

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

py -m pip install -r requirements-dev.txt
py -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Os testes falharam; executável não gerado." }

py -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name Estacionamento `
    --paths src `
    --hidden-import openpyxl `
    --hidden-import segno `
    --hidden-import PIL `
    --collect-submodules segno `
    --icon src\estacionamento\interface\recursos\icone.ico `
    --add-data "src\estacionamento\interface\recursos;estacionamento\interface\recursos" `
    iniciar.py

Write-Host ""
Write-Host "Pronto: dist\Estacionamento.exe"
