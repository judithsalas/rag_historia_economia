@echo off
rem Windows: doble clic para abrir la aplicacion en el navegador. Para cerrarla, se cierra esta ventana.
cd /d "%~dp0"
set PYTHONUTF8=1
for %%B in ("%USERPROFILE%\miniconda3" "%USERPROFILE%\anaconda3" "%USERPROFILE%\miniforge3" "%LOCALAPPDATA%\miniconda3" "%LOCALAPPDATA%\miniforge3" "%ProgramData%\miniconda3" "%ProgramData%\anaconda3" "%ProgramData%\miniforge3") do (
  if exist "%%~B\envs\rag\python.exe" (
    call "%%~B\Scripts\activate.bat" rag
    python src\5_servir.py --abrir
    pause
    exit /b
  )
)
echo No encuentro el entorno "rag". Sigue la puesta en marcha del README.
pause
