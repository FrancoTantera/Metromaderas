@echo off
rem Lamina para el taller de Metromaderas. Doble clic para abrir.
rem Corre la copia de Lamina que esta en ESTA carpeta (no baja la version oficial),
rem asi los cambios que le hagamos quedan. Al abrir, se actualiza solo desde GitHub
rem (sin tocar working-files, donde estan los clientes y presupuestos). Abre http://localhost:8000 en el navegador.
rem Esta version atiende tambien a las otras PCs de la red del taller.
title Lamina - Metromaderas (red del taller)
cd /d "%~dp0"
if not exist "%~dp0pyproject.toml" (
  echo.
  echo Este archivo esta solo, sin el resto del programa.
  echo Pasa cuando se abre desde adentro del zip sin descomprimirlo, o cuando el .bat quedo
  echo en otra carpeta. Hace clic derecho en el zip, "Extraer todo", y abri el .bat desde
  echo la carpeta extraida: al lado tienen que estar web, core y pyproject.toml.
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
  echo Lamina necesita "uv": una herramienta chica que baja Python y las librerias.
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
if exist "%~dp0actualizar-metromaderas.ps1" powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0actualizar-metromaderas.ps1"
echo.
echo Preparando Lamina. La primera vez baja Python y las librerias, incluida la
echo lectura de archivos STEP de Fusion: puede tardar unos 10 minutos. Despues arranca rapido.
uv sync --python 3.12 --extra cad
if errorlevel 1 (
  echo.
  echo No se pudo preparar Lamina. Revisa la conexion a internet y volve a intentar.
  pause
  exit /b 1
)

echo.
echo Lamina se abre en http://localhost:8000 en unos segundos.
echo Desde las otras PCs del taller entra con la direccion de esta PC:
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do for /f "tokens=*" %%b in ("%%a") do echo    http://%%b:8000/admin
echo (Si Windows pregunta por el firewall, permiti el acceso en redes privadas.)
echo Deja esta ventana abierta mientras la usas. Cerrala para apagar Lamina.
echo.
uv run --python 3.12 --extra cad lamina3d --red
echo.
echo Lamina se cerro. Si no fuiste vos, copia las lineas de arriba y mandamelas.
pause
