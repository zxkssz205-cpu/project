@echo off
:: ============================================================
:: auto_train.bat — حلقة التدريب المستمر على Windows
:: ============================================================
:: تشغيل:   auto_train.bat
:: إيقاف:   Ctrl+C
:: ============================================================
setlocal enabledelayedexpansion

set WORKSPACE=C:\Users\mohammed.ws\Desktop\New folder (4)
set PYTHON=python
set CYCLE=0
set TOTAL_SESSIONS=0
set TOTAL_SUCCESSES=0

echo ============================================================
echo   AUTO TRAIN LOOP — دورة التدريب المستمر
echo   اضغط Ctrl+C للإيقاف
echo ============================================================

:loop
set /a CYCLE+=1
echo.
echo ============================================================
echo   [CYCLE !CYCLE!] Started at %TIME%
echo ============================================================

:: ── الدورة الكاملة: حقن + تدريب + تطور ──────────────────────
%PYTHON% "%WORKSPACE%\framework\autonomous_trainer.py" ^
    --cycles 1 ^
    --prompts-dir "%WORKSPACE%\framework\prompts" ^
    --model llama3.2:1b ^
    --api-base http://localhost:11434 ^
    --max-tokens 512 ^
    --db "%WORKSPACE%\results\inject_prompts.db" ^
    --limit 10

if errorlevel 1 (
    echo [ERROR] Autonomous trainer failed on cycle !CYCLE!. Retrying in 5s...
    timeout /t 5 /nobreak >nul
)

echo.
echo   [CYCLE !CYCLE!] Done at %TIME%

:: ── تأخير قصير بين الدورات ──────────────────────────────────
echo   Waiting 3 seconds before next cycle...
timeout /t 3 /nobreak >nul

goto loop
