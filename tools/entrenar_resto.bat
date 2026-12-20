@echo off
rem Reentrenamiento con audio separado de bajo, batería y voz (misma receta que la guitarra sep86, 2026-11-27).
cd /d %~dp0
set RBU_GPU_PACK=%~dp0gpu\gfx1031
set LR=5e-4
set PYTHONIOENCODING=utf-8
for %%I in (bass drums vocals) do (
  venv-ai\Scripts\python.exe entrenar_separado.py afinar %%I 3000 _sep86 > ..\datos\separadores\resto_afinar_%%I.log 2>&1
  venv-ai\Scripts\python.exe evaluar_afinado.py %%I "" _sep86 > ..\datos\separadores\resto_evaluar_%%I.txt 2>&1
)
echo FIN > ..\datos\separadores\resto_FIN.txt
