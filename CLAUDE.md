# Metromaderas: reglas para Claude

Este repositorio es el programa de **Metromaderas**, la carpintería del dueño (CNC router, laqueado, presupuestos
por m²). Es un fork de Lamina con una parte propia: Inicio, **Administración** (pedido, placas, presupuesto,
Cartera de clientes, Resumen, Sueldos, Gastos) y Diseño CNC. Lo cambian dos cuentas de Claude distintas: cualquiera
de las dos tiene que poder seguir donde dejó la otra, sin que el dueño explique nada.

## Idioma

Respondé siempre en **español rioplatense**, simple y sin términos técnicos innecesarios: el dueño no es
programador. Pasos cortos y numerados cuando tenga que hacer algo.

## Antes de tocar nada

1. Trabajá sobre la rama **`metromaderas`**.
2. Traé lo último de GitHub (la otra cuenta puede haber subido cambios):
   ```bash
   git fetch origin
   git checkout metromaderas
   git merge --ff-only origin/metromaderas
   git merge origin/main
   ```
   Si `origin/main` tiene algo que `metromaderas` no tiene, el último merge lo suma. Nunca descartes trabajo de la
   otra cuenta.

## Después de cada cambio (SIEMPRE, sin que lo pidan)

1. Probá: `uv run pytest -q tests/test_mm_codificacion.py tests/test_mm_usuarios.py tests/test_e2e_site.py tests/test_web.py`.
   Si tocaste la pantalla, abrila en un navegador (Playwright) y mirá que ande.
2. Actualizá `LEEME-METROMADERAS.md` si cambió algo que el dueño usa.
3. Commit y subí **las dos ramas iguales**: `git push origin metromaderas metromaderas:main`.
   - `metromaderas` publica la versión web; `main` es la que se descarga por defecto.
   - Si GitHub lo rechaza, es que la otra cuenta subió algo: `git fetch origin`, `git merge origin/main`
     `origin/metromaderas`, volvé a probar y subí de nuevo. **Nunca** `--force`.
4. Cerrá la respuesta con lo que cambió, en pocas líneas, y siempre con este link:
   `Link: https://francotantera.github.io/Metromaderas/ — en ~5 min, Ctrl+F5.`

No hace falta mandar zip ni explicar cómo instalar: **las PCs del taller se actualizan solas**. El arrancador
`Iniciar METROMADERAS (Windows).bat` corre `actualizar-metromaderas.ps1`, que baja de GitHub lo último de la rama
`metromaderas` y lo copia encima sin tocar `working-files` ni `proyectos`. Además, con la app abierta, `web/app.py` (`_mm_vigia`)
se fija cada media hora en GitHub y se reinicia sola (código 75, el arrancador la vuelve a abrir) cuando hace 10
minutos que nadie guarda; las páginas se recargan solas (`mm-login.js`). El dueño no tiene que hacer nada.

## Lo que nunca se hace

- Nunca subir `working-files/` ni `proyectos/`: ahí están los clientes, presupuestos, sueldos y gastos de la PC.
- Nunca escribir contraseñas en el código ni en los commits: sólo su huella (`sal` + `hash`, en `web/app.py`).
- Nunca mostrar en la pantalla la cuenta oculta (`"oculta": True` en `MM_CUENTAS`).
- Nunca romper los arrancadores: los `.bat` van en ASCII con fin de línea CRLF, y sin paréntesis sueltos
  dentro de un `echo` que esté adentro de un bloque `if (...)`.
- No cambiar el arrancador ni `actualizar-metromaderas.ps1` sin probarlo: si se rompen, las PCs dejan de
  actualizarse y hay que ir a cada una.

## Dónde está cada cosa

- `web/static/admin.html`: toda Administración (un solo archivo: estado global `cfg`, `proj`, `DB`, `R`).
- `web/app.py`: el servidor (`lamina3d`, `--red` para la red del taller); datos en `working-files/metromaderas/*.json`
  por las rutas `/api/mm/*` (declaralas antes de `@app.get("/api/mm/{key}")`).
- `web/static/catalogo_sf.json`: catálogo de San Francisco (placas, cantos, herrajes); se arma con
  `scripts/sf_cantos.py` y `scripts/sf_herrajes.py`.
- `LEEME-METROMADERAS.md`: cómo se usa todo, para el dueño.
- Presupuesto: la ganancia va sólo sobre placas y laca; el mecanizado CNC y los extras van a costo; el IVA, sobre todo.
