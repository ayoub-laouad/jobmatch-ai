@echo off
REM Installation (a lancer une seule fois)
echo === Backend Python ===
cd /d "%~dp0backend" || exit /b 1
if not exist .venv (
  python -m venv .venv || (echo Python introuvable : installe Python 3.10+ ou lance ce script depuis l'Anaconda Prompt. & pause & exit /b 1)
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements-dev.txt || (echo Echec de l'installation Python. & pause & exit /b 1)
if not exist .env copy .env.example .env >nul
echo === Frontend Node ===
cd /d "%~dp0frontend" || exit /b 1
call npm install || (echo Node.js 20.19 ou plus recent est requis : https://nodejs.org & pause & exit /b 1)
echo.
echo Installation terminee.
echo Etape suivante : colle ta cle Groq dans backend\.env (LLM_API_KEY=...) puis lance demarrer.bat
pause
