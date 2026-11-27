@echo off
chcp 65001 >nul
cd /d "%~dp0"
REM Roda uma vez: cria o icone "Recanto Mini Dogs" na Area de Trabalho.
REM Usa o programa "Recanto Mini Dogs.exe" (janela com letras grandes) se ele existir;
REM senao usa o "Abrir Sistema.bat". Para criar o .exe, rode "Gerar Executavel.bat".
set "ALVO=%~dp0Abrir Sistema.bat"
if exist "%~dp0Recanto Mini Dogs.exe" set "ALVO=%~dp0Recanto Mini Dogs.exe"
powershell -NoProfile -Command "$alvo=$env:ALVO; $s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Recanto Mini Dogs.lnk'); $s.TargetPath=$alvo; $s.WorkingDirectory='%~dp0'; if ($alvo -like '*.exe') { $s.IconLocation=$alvo } else { $s.IconLocation=$env:SystemRoot+'\System32\shell32.dll,13' }; $s.Description='Abrir o sistema do Recanto Mini Dogs'; $s.Save()"
if errorlevel 1 (
    echo Nao consegui criar o atalho.
) else (
    echo Pronto! O icone "Recanto Mini Dogs" foi criado na Area de Trabalho.
)
if not defined RECANTO_SEM_PAUSA pause
