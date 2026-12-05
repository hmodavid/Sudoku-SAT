@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
rem Inicializador do SudokuSAT (Windows).
rem Uso: executar.bat              abre o app
rem      executar.bat --sem-mouse  abre o app sem captura do mouse
rem      executar.bat passo        passo a passo em texto (Enter avanca)
rem      executar.bat texto        resolve e imprime
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto sempython
if exist ".venv\Scripts\python.exe" goto pronto
echo Preparando o ambiente - so na primeira vez...
%PY% -m venv .venv
if errorlevel 1 goto falhavenv
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
if errorlevel 1 goto falhapip
:pronto
if /i "%~1"=="passo" goto passo
if /i "%~1"=="texto" goto texto
".venv\Scripts\python.exe" app.py %*
goto fim
:passo
shift
".venv\Scripts\python.exe" sudoku_sat.py --passo %1 %2 %3
goto fim
:texto
shift
".venv\Scripts\python.exe" sudoku_sat.py %1 %2 %3
goto fim
:sempython
echo Python 3.9 ou mais novo nao encontrado. Instale em https://www.python.org/downloads/
pause
exit /b 1
:falhavenv
echo Falha ao criar o ambiente virtual.
if exist .venv rmdir /s /q .venv
pause
exit /b 1
:falhapip
echo Falha ao instalar o python-sat. Verifique a internet.
if exist .venv rmdir /s /q .venv
pause
exit /b 1
:fim
if errorlevel 1 pause
