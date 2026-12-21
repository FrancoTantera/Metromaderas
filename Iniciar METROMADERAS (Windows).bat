@echo off
rem METROMADERAS - doble clic para abrir. Es el unico arrancador que hace falta.
rem 1) Se actualiza solo desde GitHub (sin tocar working-files: clientes, presupuestos, sueldos, gastos).
rem 2) Abre el programa en esta PC y lo deja abierto para las otras PCs de la red del taller.
rem 3) Mientras esta abierto, si sale una version nueva se actualiza solo (cuando nadie esta cargando datos).
rem Cerrar esta ventana apaga el programa para todos.
title METROMADERAS
cd /d "%~dp0"
set "NOABRIR="
if /i "%~1"=="reinicio" set "NOABRIR=--sin-navegador"
if not exist "%~dp0pyproject.toml" (
  echo.
  echo Este archivo esta solo, sin el resto del programa.
  echo Pasa cuando se abre desde adentro del zip sin descomprimirlo. Hace clic derecho en el zip,
  echo "Extraer todo", y abri este archivo desde la carpeta extraida.
  echo.
  pause
  exit /b 1
)
setlocal enabledelayedexpansion

where uv >nul 2>nul
if errorlevel 1 if exist "%USERPROFILE%\.local\bin\uv.exe" set "PATH=%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>nul
if errorlevel 1 (
  echo.
  echo El programa necesita "uv": una herramienta chica que baja Python y las librerias.
  echo Se instala en tu carpeta de usuario, no toca el resto de la PC.
  echo.
  set /p yn="Instalar uv ahora? [s/N] "
  if /i not "!yn!"=="s" (
    echo No se instalo nada. Podes instalar uv a mano desde https://docs.astral.sh/uv/
    pause
    exit /b 1
  )
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
  set "PATH=%USERPROFILE%\.local\bin;%PATH%"
  where uv >nul 2>nul
  if errorlevel 1 (
    echo No se pudo instalar uv. Instalalo desde https://docs.astral.sh/uv/ y volve a abrir este archivo.
    pause
    exit /b 1
  )
)

echo Buscando si hay una version nueva de Metromaderas...
rem Todo en una linea: si la actualizacion cambio este mismo archivo, se abre el nuevo y este se cierra.
if exist "%~dp0actualizar-metromaderas.ps1" powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0actualizar-metromaderas.ps1" "%~f0" & if errorlevel 3 (start "" "%~f0" %* & exit)
echo.
echo Preparando el programa. La primera vez baja Python y las librerias: puede tardar
echo unos 10 minutos. Despues arranca rapido.
uv sync --python 3.12 --extra cad
if errorlevel 1 (
  echo.
  echo No se pudo preparar el programa. Revisa la conexion a internet y volve a intentar.
  pause
  exit /b 1
)

if not exist "proyectos" mkdir "proyectos"
set "LAMINA_LIBRARY=%~dp0proyectos"
set "LAMINA_TTL_HOURS=0"
set "METROMADERAS_AUTOACTUALIZAR=1"

echo.
echo ================================================================
echo   En ESTA PC se abre solo: http://localhost:8000
echo   Desde las otras PCs del taller:
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do for /f "tokens=*" %%b in ("%%a") do echo      http://%%b:8000/admin
echo   Si Windows pregunta por el firewall, permiti el acceso en redes privadas.
echo   Deja esta ventana abierta mientras se use el programa.
echo   Si sale una version nueva, se instala sola y esta ventana se vuelve a abrir.
echo ================================================================
echo.
rem Todo en una linea: la app sale con 75 para actualizarse; entonces se abre este arrancador de nuevo y este se cierra.
uv run --python 3.12 --extra cad lamina3d --red %NOABRIR% & if errorlevel 75 if not errorlevel 76 (start "" "%~f0" reinicio & exit)
echo.
echo El programa se cerro. Si no fuiste vos, copia las lineas de arriba y mandamelas.
pause
