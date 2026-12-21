@echo off
rem METROMADERAS - servidor compartido para la red de la oficina.
rem Doble clic en la computadora PRINCIPAL. Corre la app desde ESTA carpeta (con tus modificaciones) y guarda los
rem proyectos en la carpeta "proyectos" de aqui al lado. Cualquier otra computadora de la misma red abre la direccion
rem que se muestra abajo y ve los mismos proyectos. Cerrar esta ventana apaga la app para todos.
title METROMADERAS - servidor
cd /d "%~dp0"
setlocal enabledelayedexpansion

where uv >nul 2>nul
if errorlevel 1 (
  set "PATH=%USERPROFILE%\.local\bin;%PATH%"
)
where uv >nul 2>nul
if errorlevel 1 (
  echo.
  echo La app necesita "uv", una herramienta que descarga Python y las librerias.
  echo Se instala en tu carpeta de usuario.
  echo.
  set /p yn="Instalar uv ahora? [s/N] "
  if /i not "!yn!"=="s" (
    echo No se instalo nada. Podes instalar uv desde https://docs.astral.sh/uv/
    pause
    exit /b 1
  )
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
  set "PATH=%USERPROFILE%\.local\bin;%PATH%"
  where uv >nul 2>nul || (
    echo No se pudo instalar uv. Instalalo desde https://docs.astral.sh/uv/ y volve a abrir este archivo.
    pause
    exit /b 1
  )
)

if not exist "proyectos" mkdir "proyectos"
set "LAMINA_LIBRARY=%~dp0proyectos"
set "LAMINA_TTL_HOURS=0"
set "WEB_CONCURRENCY=2"

set "IP="
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' -and $_.InterfaceAlias -notmatch 'vEthernet|VirtualBox|VMware|Loopback' } | Select-Object -First 1).IPAddress"`) do set "IP=%%i"

echo.
echo Preparando la app. La primera vez descarga Python y las librerias: puede tardar unos minutos.
echo.
echo ================================================================
echo   En ESTA computadora:   http://localhost:8000
echo   En la OTRA computadora: http://%COMPUTERNAME%:8000
if defined IP echo                      o bien: http://!IP!:8000
echo   Proyectos guardados en: %~dp0proyectos
echo ================================================================
echo   Si Windows pregunta por el firewall, marca "Redes privadas" y Permitir.
echo   Deja esta ventana abierta mientras se use la app.
echo.
start "" cmd /c "timeout /t 8 >nul & start http://localhost:8000"
uv run --no-dev --python 3.12 uvicorn web.app:app --host 0.0.0.0 --port 8000
echo.
echo La app se detuvo. Si no fuiste vos, copia el error de arriba.
pause
