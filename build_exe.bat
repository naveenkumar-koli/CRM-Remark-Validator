@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo   CRM Remark Quality Validator - Building Windows EXE
echo ============================================================

if not exist .venv\Scripts\python.exe (
  echo ERROR: Virtual environment not found. Run setup_windows_cpu.bat first.
  pause
  exit /b 1
)

echo [1/3] Checking PyInstaller...
.venv\Scripts\python.exe -m pip install pyinstaller --quiet

echo [2/3] Compiling with PyInstaller (crm_validator.spec)...
.venv\Scripts\pyinstaller.exe crm_validator.spec --noconfirm --clean
if errorlevel 1 (
  echo ERROR: Build failed. Check the output above.
  pause
  exit /b 1
)

echo [3/3] Preparing distribution folder and models...
if not exist dist\crm_validater_v2\models mkdir dist\crm_validater_v2\models

if exist models\all-MiniLM-L6-v2 (
  if not exist dist\crm_validater_v2\models\all-MiniLM-L6-v2 (
    echo   - Copying all-MiniLM-L6-v2 model into dist\crm_validater_v2\models\ ...
    xcopy /E /I /Q /Y models\all-MiniLM-L6-v2 dist\crm_validater_v2\models\all-MiniLM-L6-v2 >nul
  )
)

if exist models\deberta-v3-xsmall-zeroshot-v1.1-all-33 (
  if not exist dist\crm_validater_v2\models\deberta-v3-xsmall-zeroshot-v1.1-all-33 (
    echo   - Copying deberta-v3-xsmall-zeroshot-v1.1-all-33 model into dist\crm_validater_v2\models\ ...
    xcopy /E /I /Q /Y models\deberta-v3-xsmall-zeroshot-v1.1-all-33 dist\crm_validater_v2\models\deberta-v3-xsmall-zeroshot-v1.1-all-33 >nul
  )
)

if not exist dist\crm_validater_v2\.env (
  if exist .env (
    copy /Y .env dist\crm_validater_v2\.env >nul
    echo   - Copied .env into dist\crm_validater_v2\
  ) else (
    copy /Y .env.example dist\crm_validater_v2\.env >nul
    echo   - Copied .env.example as .env into dist\crm_validater_v2\
  )
)

echo.
echo ============================================================
echo   BUILD SUCCESSFUL!
echo ============================================================
echo   Executable location:
echo     dist\crm_validater_v2\crm_validater_v2.exe
echo.
echo   To test locally:
echo     dist\crm_validater_v2\crm_validater_v2.exe
echo.
echo   To deploy to another system:
echo     1. Copy the entire 'dist\crm_validater_v2' folder to the other system.
echo     2. Set LOCAL_LLM_PATH in its .env to the Qwen 3.5 GGUF path on that system.
echo     3. Make sure the 'models' folder contains all-MiniLM-L6-v2 and deberta-v3-xsmall-zeroshot-v1.1-all-33.
echo     4. Run 'crm_validater_v2.exe' (listens on http://127.0.0.1:8027)
echo ============================================================
echo.
endlocal
pause
