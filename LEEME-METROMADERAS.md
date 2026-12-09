# Lamina para Metromaderas

Esta carpeta es una copia propia (fork) de [Lamina](https://github.com/marcelfarres/lamina),
versión 0.4.2, sin cambios en el programa. Sobre esta base vamos a ir agregando lo del taller.

## Instalar y abrir en la PC del taller (Windows)

1. Copiá esta carpeta entera a la PC, por ejemplo a `C:\Metromaderas\Lamina`.
2. Doble clic en **`Iniciar Lamina Metromaderas (Windows).bat`**.
   - La primera vez pregunta si instala **uv** (respondé `s`) y baja Python y las librerías.
     Tarda unos 10 minutos y necesita internet. Las veces siguientes arranca en segundos.
3. Se abre el navegador en `http://localhost:8000`. Dejá abierta la ventana negra mientras lo usás;
   cerrarla apaga Lamina.

Usá este archivo y no `Start Lamina (Windows).bat`: el original baja la versión oficial de internet
y no tendría nuestros cambios.

Todo corre en la PC: los modelos no salen de la máquina.

## Qué archivos se pueden cargar

| Desde | Cómo exportar | Formato |
|---|---|---|
| Fusion | Archivo → Exportar → STEP (o STL / 3MF / OBJ) | `.step` `.stp` `.stl` `.3mf` `.obj` |
| Vectric Aspire | Exportar el modelo 3D como STL | `.stl` |
| Esculturas, escaneos, modelos bajados | Tal cual | `.stl` `.obj` `.3mf` `.ply` `.glb` |

Todavía no lee vectores 2D (DXF, SVG o EPS de VCarve/Aspire): es uno de los próximos agregados.

## Licencia

Lamina es software libre con licencia AGPL-3.0 (ver `LICENSE`). Para uso interno del taller no hay
ninguna obligación. Si algún día se ofrece a otras personas por internet, el código con los cambios
tiene que quedar disponible para ellas.
