@echo off
rem Glisse la video de ta partie sur ce fichier. La premiere fois, il installe ce qu il faut.
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if "%~1"=="" (
  echo Glisse la video de ta partie sur ce fichier.
  goto fin
)
if not exist .venv\pret.txt (
  echo Premiere utilisation : installation, quelques minutes et environ 500 Mo.
  py -3.12 -m venv .venv 2>nul || py -3 -m venv .venv || goto python
  .venv\Scripts\python -m pip install --disable-pip-version-check -q -r requirements.txt || goto fin
  echo ok> .venv\pret.txt
)
start "" /b /wait /belownormal .venv\Scripts\python partie.py "%~1" %2 %3
goto fin
:python
echo Python manque. Installe Python 3.12 depuis python.org, puis recommence.
:fin
pause
