@echo off
chcp 65001 >nul
rem REENTRENAMIENTO COMPLETO (~2-3 h con la GPU; deja el PC encendido). Log en datos\separadores\completo_*.log
cd /d "%~dp0"
set VERSION=2
set RBU_GPU_PACK=%~dp0gpu\gfx1031
venv-ai\Scripts\python.exe entrenar_separado.py preparar 86 > ..\datos\separadores\completo_preparar.log 2>&1
set LR=5e-4
venv-ai\Scripts\python.exe entrenar_separado.py afinar guitar 3000 _sep86 > ..\datos\separadores\completo_afinar.log 2>&1
venv-ai\Scripts\python.exe evaluar_afinado.py guitar "" _sepA4 _sep86 > ..\datos\separadores\completo_evaluar.txt 2>&1
echo Terminado. Dile a Claude que mire datos\separadores\completo_evaluar.txt
pause
