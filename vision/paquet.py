"""Fabrique le dossier prêt à l'emploi pour Windows : python paquet.py destination [video.mp4]

Il contient Python, les bibliothèques et le programme : rien à installer, un double-clic sur LANCER.bat suffit.
Marche depuis Linux ou Windows. Python vient du paquet officiel de la Python Software Foundation sur nuget.org, le reste de pypi.org.
"""
import io
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ICI = Path(__file__).parent
PYTHON = "https://api.nuget.org/v3-flatcontainer/python/3.12.10/python.3.12.10.nupkg"
# Liste complète et figée : rapidocr demande sinon une deuxième copie d'OpenCV.
PAQUETS = ["numpy==2.5.3", "opencv-python-headless==5.1.0.95", "onnxruntime==1.29.0", "rapidocr-onnxruntime==1.2.3", "pillow==13.0.0", "shapely==2.2.0",
           "pyclipper==1.4.0", "PyYAML==6.0.3", "six==1.17.0", "flatbuffers==25.12.19", "protobuf==7.36.2", "packaging==26.3"]
INUTILES = ("Lib/site-packages/", "Lib/ensurepip/", "Lib/venv/", "Lib/lib2to3/", "Lib/idlelib/", "Lib/tkinter/", "Lib/test/", "include/", "libs/")
LANCEUR = r"""@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title ARENA AI
if not exist "python\python.exe" goto zip
if not exist "programme\partie.py" goto zip
set "VIDEO=%~1"
if "%VIDEO%"=="" set "VIDEO=%~dp0partie-test.mp4"
set PYTHONHOME=
set PYTHONPATH=
set PYTHONNOUSERSITE=1
set PYTHONUTF8=1
if exist RESULTAT.txt del RESULTAT.txt
echo ARENA AI analyse la partie. Cela peut durer plusieurs minutes.
echo Ne ferme pas cette fenetre : le resultat s ouvrira tout seul.
echo.
start "" /b /wait /belownormal python\python.exe programme\partie.py "%VIDEO%" --nom resultat 2>erreur.txt
if errorlevel 1 goto rate
copy /y programme\sorties\resultat\bilan.txt RESULTAT.txt >nul || goto rate
echo.
echo TERMINE. Envoie le fichier RESULTAT.txt a Claude.
goto montrer
:rate
echo L analyse a echoue. > RESULTAT.txt
type erreur.txt >> RESULTAT.txt
echo.
echo L analyse a echoue. Envoie quand meme le fichier RESULTAT.txt a Claude.
:montrer
if not defined ARENA_ESSAI start "" notepad RESULTAT.txt
pause
if exist erreur.txt findstr /c:"Traceback" erreur.txt >nul && exit /b 1
exit /b 0
:zip
echo Ce fichier a ete ouvert depuis le ZIP.
echo Ferme cette fenetre, fais un clic droit sur le ZIP puis Extraire tout, et recommence dans le dossier extrait.
pause
exit /b 1
"""


def fabriquer(dossier, video=None):
    dossier = Path(dossier)
    if dossier.exists() and any(dossier.iterdir()):
        raise SystemExit(f"{dossier} n'est pas vide.")
    python, prog = dossier / "python", dossier / "programme"
    with urllib.request.urlopen(PYTHON, timeout=120) as r, zipfile.ZipFile(io.BytesIO(r.read())) as z:
        for i in z.infolist():
            if i.filename.startswith("tools/") and not i.is_dir():
                nom = i.filename[len("tools/"):]
                if not nom.startswith(INUTILES):
                    (python / nom).parent.mkdir(parents=True, exist_ok=True)
                    (python / nom).write_bytes(z.read(i))
    pip = [sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--no-deps", "--no-compile", "--only-binary=:all:", "--platform", "win_amd64", "--python-version", "3.12"]
    subprocess.run(pip + ["--target", str(python / "Lib" / "site-packages")] + PAQUETS, check=True)
    # onnxruntime a besoin des bibliothèques Visual C++, absentes d'un Windows neuf.
    subprocess.run(pip + ["--target", str(dossier / "msvc"), "msvc-runtime"], check=True)
    # Toutes de la même version : celles livrées avec Python sont plus anciennes.
    for dll in (dossier / "msvc").rglob("*.dll"):
        if dll.name.startswith(("msvcp140", "vcruntime140", "concrt140")):
            shutil.copy(dll, python / dll.name)
    shutil.rmtree(dossier / "msvc")
    prog.mkdir()
    for f in ICI.iterdir():
        if f.is_file() and f.suffix in (".py", ".onnx", ".gz", ".json", ".csv") and f.name != "paquet.py":
            shutil.copy(f, prog / f.name)
    shutil.copytree(ICI / "police", prog / "police")
    (dossier / "savoir").mkdir()
    for n in ("fiches.py", "importer.py", "brawlers.json", "plans.json"):
        shutil.copy(ICI.parent / "savoir" / n, dossier / "savoir" / n)
    (dossier / "data" / "brawlstars").mkdir(parents=True)
    shutil.copy(ICI.parent / "data" / "brawlstars" / "brawlers.json", dossier / "data" / "brawlstars" / "brawlers.json")
    (dossier / "LANCER.bat").write_bytes(LANCEUR.replace("\n", "\r\n").encode("ascii"))
    if video:
        shutil.copyfile(video, dossier / "partie-test.mp4")


if __name__ == "__main__":
    fabriquer(*sys.argv[1:3])
