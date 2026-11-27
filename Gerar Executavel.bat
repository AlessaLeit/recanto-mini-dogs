@echo off
chcp 65001 >nul
cd /d "%~dp0"
REM Cria "Recanto Mini Dogs.exe" nesta pasta usando o compilador que ja vem no Windows.
REM Rode de novo se mudar o arquivo launcher\Recanto.cs.
set CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe
if not exist "%CSC%" set CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe
if not exist "%CSC%" (
    echo Nao encontrei o compilador do Windows ^(.NET Framework 4^).
    pause
    exit /b 1
)
"%CSC%" /nologo /target:winexe /optimize+ /out:"Recanto Mini Dogs.exe" /win32icon:launcher\icone.ico /r:System.Windows.Forms.dll /r:System.Drawing.dll launcher\Recanto.cs
if errorlevel 1 (
    echo.
    echo Erro ao criar o programa.
    pause
    exit /b 1
)
echo.
echo Pronto! Foi criado "Recanto Mini Dogs.exe" nesta pasta.
echo Para criar o icone na Area de Trabalho, rode "Criar atalho na Area de Trabalho.bat".
pause
