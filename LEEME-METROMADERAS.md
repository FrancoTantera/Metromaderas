# Lamina para Metromaderas

Esta carpeta es una copia propia (fork) de [Lamina](https://github.com/marcelfarres/lamina),
versión 0.4.2, con lo del taller agregado encima.

## Las dos pestañas

- **Administración** (`http://localhost:8000/admin`): pedido y piezas, placas a comprar, presupuesto,
  **Clientes** y ajustes (placas, laca, herrajes, textos del presupuesto).
  - *Presupuesto para el cliente*: los ítems se traen del cálculo, se cargan a mano o se escriben de
    corrido. **Corregir ortografía** los arregla (usa LanguageTool por internet) y **Exportar PDF**
    los pone en la plantilla de Metromaderas (en la ventana de impresión: *Guardar como PDF*).
  - *Guardar en Clientes* suma el presupuesto a la ficha del cliente: cuánto gastó y cuántos m² de
    placa y de laca lleva consumidos. Se exporta a planilla (CSV para Excel) y a copia de seguridad.
  - Todo se guarda en esta PC, en `working-files\metromaderas`. Lo ven todas las computadoras que
    abren la dirección de esta PC. Conviene copiar esa carpeta (o bajar la copia de seguridad) cada tanto.
- **Diseño CNC** (`http://localhost:8000`): Lamina, con el **Mueble paramétrico** en *Technique*:
  medidas, fondo, techo, zócalo, divisiones, estantes, puertas y unión tarugo, minifix, confirmat o
  **Genifix** (todo de cara, sin agujeros de canto).

## Versión web

La misma aplicación corre en el navegador desde GitHub Pages (ver más abajo cómo activarla). En la
versión web lo de Administración queda guardado en ese navegador: bajá la copia de seguridad.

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
