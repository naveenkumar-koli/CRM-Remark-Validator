@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Virtual environment not found. Run setup_windows_cpu.bat first.
  exit /b 1
)
if not exist .env (
  copy /Y .env.example .env >nul
  echo Created .env from .env.example. Add OPENAI_API_KEY for GPT-4o suggestions.
)

echo ============================================================
echo   CRM Remark Quality Validator - Starting
echo ============================================================
echo   UI       : http://127.0.0.1:8000
echo   API Docs : http://127.0.0.1:8000/docs
echo   Health   : http://127.0.0.1:8000/api/v1/health
echo ============================================================
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
endlocal
