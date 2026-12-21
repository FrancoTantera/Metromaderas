#!/bin/sh
# METROMADERAS - servidor compartido para la red de la oficina.
# Doble clic en la computadora PRINCIPAL. Corre la app desde ESTA carpeta (con tus modificaciones) y guarda los
# proyectos en la carpeta "proyectos" de aqui al lado. Otra computadora de la misma red abre la direccion que se
# muestra abajo y ve los mismos proyectos. Cerrar esta ventana apaga la app para todos.
# Si no abre: en Terminal, chmod +x "Iniciar METROMADERAS (Mac).command"
cd "$(dirname "$0")" || exit 1

command -v uv >/dev/null 2>&1 || export PATH="$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
  echo
  echo 'La app necesita "uv", una herramienta que descarga Python y las librerias.'
  printf 'Instalar uv ahora? [s/N] '
  read -r yn
  case "$yn" in
    [Ss]*) curl -LsSf https://astral.sh/uv/install.sh | sh ;;
    *) echo 'No se instalo nada. Ver https://docs.astral.sh/uv/'; exit 1 ;;
  esac
  export PATH="$HOME/.local/bin:$PATH"
  command -v uv >/dev/null 2>&1 || { echo 'No se pudo instalar uv: ver https://docs.astral.sh/uv/'; exit 1; }
fi

mkdir -p proyectos
export LAMINA_LIBRARY="$PWD/proyectos" LAMINA_TTL_HOURS=0 WEB_CONCURRENCY=2
IP=$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || hostname -I 2>/dev/null | awk '{print $1}')

echo
echo 'Preparando la app. La primera vez descarga Python y las librerias: puede tardar unos minutos.'
echo
echo '================================================================'
echo '  En ESTA computadora:    http://localhost:8000'
[ -n "$IP" ] && echo "  En la OTRA computadora: http://$IP:8000"
echo "  Proyectos guardados en: $PWD/proyectos"
echo '================================================================'
echo '  Deja esta ventana abierta mientras se use la app.'
echo
(sleep 8; open http://localhost:8000 2>/dev/null || xdg-open http://localhost:8000 2>/dev/null) &
uv run --no-dev --python 3.12 uvicorn web.app:app --host 0.0.0.0 --port 8000
