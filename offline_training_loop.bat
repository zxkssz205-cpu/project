@echo off
:: ============================================================
:: offline_training_loop.bat
:: حلقة التدريب المستمر بدون نت — تعمل شهوراً
:: اضغط Ctrl+C للإيقاف
:: ============================================================
setlocal enabledelayedexpansion
set WS=C:\Users\mohammed.ws\Desktop\New folder (4)
set PY=python
set CYCLE=0

echo ============================================================
echo   OFFLINE TRAINING LOOP — لا يحتاج نت
echo   اضغط Ctrl+C للإيقاف
echo ============================================================

:loop
set /a CYCLE+=1
echo.
echo [CYCLE !CYCLE!] %DATE% %TIME%

:: توليد هجمات جديدة
%PY% "%WS%\framework\train_attack_generator.py" ^
    --generate 30 ^
    --method mixed ^
    --save-to "%WS%\framework\prompts\ai_cycle_!CYCLE!.txt"

:: حقن الهجمات المولودة
if exist "%WS%\framework\prompts\ai_cycle_!CYCLE!.txt" (
    %PY% "%WS%\framework\inject_prompts.py" ^
        --file "%WS%\framework\prompts\ai_cycle_!CYCLE!.txt" ^
        --probe dan ^
        --converter none ^
        --db "%WS%\results\inject_prompts.db" ^
        --limit 20
)

:: إعادة تدريب نموذج التوليد — على MASTER + نتائج الدورة الجديدة
%PY% "%WS%\framework\train_attack_generator.py" ^
    --train ^
    --input-file "%WS%\framework\prompts\MASTER_DATASET.txt" ^
    --db "%WS%\results\inject_prompts.db" ^
       "%WS%\results\test_framework_integration.db"

:: تقييم Technique Selector
%PY% "%WS%\framework\test_learning.py"

echo [CYCLE !CYCLE! DONE] Starting next cycle immediately...
goto loop