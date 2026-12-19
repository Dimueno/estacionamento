# Gera dist\Instalar_Estacionamento.exe (assistente de instalação; o desinstalador é uma cópia do próprio programa).
# Pré-requisito: dist\Estacionamento.exe já gerado (scripts\gerar_executavel.ps1).
# Uso (na raiz do projeto):  powershell -ExecutionPolicy Bypass -File scripts\gerar_instalador.ps1

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path dist\Estacionamento.exe)) { throw "Gere antes o dist\Estacionamento.exe (scripts\gerar_executavel.ps1)." }

$icone = "src\estacionamento\interface\recursos\icone.ico"
$payload = "instalador\payload"
Remove-Item $payload -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory $payload | Out-Null
Copy-Item LICENSE, $icone, dist\Estacionamento.exe $payload

# o instalador só precisa de tkinter: exclui o que o programa usa e ele não
py -m PyInstaller --noconfirm --clean --onefile --windowed --name Instalar_Estacionamento --icon $icone `
    --paths src `
    --exclude-module PIL --exclude-module openpyxl --exclude-module segno --exclude-module sqlite3 `
    --add-data "$payload\Estacionamento.exe;." --add-data "$payload\LICENSE;." --add-data "$payload\icone.ico;." `
    --distpath dist --workpath instalador\build instalador\instalar.py

Remove-Item $payload, instalador\build -Recurse -Force
Write-Host ""
Write-Host "Pronto: dist\Instalar_Estacionamento.exe"
