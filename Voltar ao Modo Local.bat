@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Recanto Mini Dogs - voltar ao modo local

net session >nul 2>&1
if errorlevel 1 (
    echo Pedindo permissao de administrador...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

echo.
echo  Voltando ao modo local: so ESTE computador abre o sistema.
echo.
if exist ".env" (
    powershell -NoProfile -Command "$p='.env'; $l=@(Get-Content $p -Encoding UTF8); $l=$l -replace '^FRONTEND_BIND=.*','FRONTEND_BIND=127.0.0.1'; [IO.File]::WriteAllLines((Join-Path (Get-Location) $p),$l,(New-Object Text.UTF8Encoding $false))"
)
netsh advfirewall firewall delete rule name="Recanto Mini Dogs (rede local)" >nul 2>&1
docker compose -f docker-compose.local.yml up -d frontend >nul 2>&1
if exist "Recanto Mini Dogs - abrir no outro PC.url" del "Recanto Mini Dogs - abrir no outro PC.url"

echo  Pronto. O acesso pela rede foi desligado.
echo  ^(A rede continua marcada como Privada e a energia nao foi alterada.^)
echo.
if not defined RECANTO_SEM_PAUSA pause
