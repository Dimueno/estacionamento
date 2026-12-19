# Gera dist\Instalar_Estacionamento.exe (assistente de instalação + desinstalador embutido).
# Pré-requisito: dist\Estacionamento.exe já gerado (scripts\gerar_executavel.ps1).
# Uso (na raiz do projeto):  powershell -ExecutionPolicy Bypass -File scripts\gerar_instalador.ps1

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path dist\Estacionamento.exe)) { throw "Gere antes o dist\Estacionamento.exe (scripts\gerar_executavel.ps1)." }

$icone = "src\estacionamento\interface\recursos\icone.ico"
$payload = "instalador\payload"
Remove-Item $payload -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory $payload | Out-Null
Copy-Item LICENSE, $icone $payload

# 1) desinstalador (mesmo script, roda em modo "desinstalar" pelo nome do arquivo)
py -m PyInstaller --noconfirm --clean --onefile --windowed --name Desinstalar --icon $icone `
    --add-data "$payload\icone.ico;." --distpath instalador\saida --workpath instalador\build instalador\instalador.py
Copy-Item instalador\saida\Desinstalar.exe $payload
Copy-Item dist\Estacionamento.exe $payload

# 2) instalador com o programa e o desinstalador dentro
py -m PyInstaller --noconfirm --clean --onefile --windowed --name Instalar_Estacionamento --icon $icone `
    --add-data "$payload\Estacionamento.exe;." --add-data "$payload\Desinstalar.exe;." `
    --add-data "$payload\LICENSE;." --add-data "$payload\icone.ico;." `
    --distpath dist --workpath instalador\build instalador\instalador.py

Remove-Item $payload, instalador\saida, instalador\build -Recurse -Force
Write-Host ""
Write-Host "Pronto: dist\Instalar_Estacionamento.exe"
