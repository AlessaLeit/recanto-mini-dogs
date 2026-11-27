@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Recanto Mini Dogs - liberar acesso na rede

REM Precisa de permissao de administrador (firewall e energia)
net session >nul 2>&1
if errorlevel 1 (
    echo Pedindo permissao de administrador...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

echo.
echo  ==========================================================
echo    Usar ESTE computador como servidor na rede da casa/canil
echo  ==========================================================
echo.
echo  Este script vai:
echo    1. Permitir que OUTROS computadores da mesma rede abram o sistema
echo       ^(somente a rede local, nunca a internet^).
echo    2. Marcar a rede atual como "Privada" ^(rede domestica de confianca^).
echo    3. Impedir que este computador durma ou desligue a tela da tomada.
echo.
echo  Use apenas em uma rede de CONFIANCA ^(Wi-Fi de casa/canil com senha^).
echo  Para desfazer: "Voltar ao Modo Local.bat".
echo.
choice /c SN /m "Continuar"
if errorlevel 2 exit /b 0

if not exist ".env" (
    echo [!] Nao encontrei o arquivo .env nesta pasta.
    if not defined RECANTO_SEM_PAUSA pause
    exit /b 1
)

echo.
echo [1/5] Configurando o sistema para aceitar a rede...
powershell -NoProfile -Command "$p='.env'; $l=@(Get-Content $p -Encoding UTF8); if ($l -match '^FRONTEND_BIND=') { $l=$l -replace '^FRONTEND_BIND=.*','FRONTEND_BIND=0.0.0.0' } else { $l+='FRONTEND_BIND=0.0.0.0' }; [IO.File]::WriteAllLines((Join-Path (Get-Location) $p),$l,(New-Object Text.UTF8Encoding $false))"

echo [2/5] Liberando a porta 80 no firewall ^(somente rede privada e local^)...
netsh advfirewall firewall delete rule name="Recanto Mini Dogs (rede local)" >nul 2>&1
netsh advfirewall firewall add rule name="Recanto Mini Dogs (rede local)" dir=in action=allow protocol=TCP localport=80 profile=private remoteip=localsubnet >nul

echo [3/5] Marcando a rede atual como Privada...
powershell -NoProfile -Command "Get-NetConnectionProfile | Where-Object { $_.IPv4Connectivity -ne 'Disconnected' } | Set-NetConnectionProfile -NetworkCategory Private"

echo [4/5] Ajustando energia ^(nao dormir quando na tomada^)...
powercfg /change standby-timeout-ac 0 >nul 2>&1
powercfg /change hibernate-timeout-ac 0 >nul 2>&1
powercfg /change monitor-timeout-ac 15 >nul 2>&1
powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0 >nul 2>&1
powercfg /setactive SCHEME_CURRENT >nul 2>&1

echo [5/5] Reiniciando o sistema com o novo acesso...
docker compose -f docker-compose.local.yml up -d frontend >nul 2>&1
if errorlevel 1 (
    echo [!] O Docker nao respondeu. Abra o "Recanto Mini Dogs" primeiro e rode este script de novo.
    if not defined RECANTO_SEM_PAUSA pause
    exit /b 1
)

REM Descobre o endereco deste computador na rede e cria o atalho para o outro PC
for /f "delims=" %%I in ('powershell -NoProfile -Command "(Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -ne $null -and $_.NetAdapter.Status -eq 'Up' } | Select-Object -First 1).IPv4Address.IPAddress"') do set MEUIP=%%I
(
    echo [InternetShortcut]
    echo URL=http://%MEUIP%/
) > "Recanto Mini Dogs - abrir no outro PC.url"

echo.
echo  ==========================================================
echo    PRONTO! No OUTRO computador, abra o navegador e digite:
echo.
echo        http://%MEUIP%
echo.
echo    ^(ou use o arquivo "Recanto Mini Dogs - abrir no outro PC.url"
echo     que foi criado nesta pasta: copie para o outro PC^)
echo  ==========================================================
echo.
echo  IMPORTANTE: este computador precisa ficar LIGADO e com o Docker
echo  aberto. Se o endereco mudar, rode este script de novo.
echo.
if not defined RECANTO_SEM_PAUSA pause
