# Lamina para Metromaderas

Esta carpeta es una copia propia (fork) de [Lamina](https://github.com/marcelfarres/lamina),
versión 0.4.2, con lo del taller agregado encima.

## Las pantallas

- **Inicio** (`http://localhost:8000/inicio`, la que abre el arrancador): accesos a cada sección, trabajos
  recientes y lo que falta cobrar. Arriba, en todas las pantallas, el header con Inicio, Administración (el «+»
  abre sus secciones), Diseño CNC, el usuario y «Trabajo nuevo».

- **Administración** (`http://localhost:8000/admin`): pedido y piezas, placas a comprar, presupuesto,
  **Cartera** de clientes y ajustes (placas, laca, herrajes, textos del presupuesto).
  - *Pedido*: las piezas y los **extras** (herrajes, flete, colocación; se suman al presupuesto). El botón
    **⟳ Actualizar** guarda, trae lo que cargaron las otras PCs y recalcula placas y presupuesto (además lo
    hace solo cada 20 segundos cuando nadie está escribiendo).
  - *Mesa del router* (Ajustes → Placas y precios): con la medida cargada, una placa más grande que la mesa
    sale en rojo en Pedido, Placas y Ajustes.
  - *Cartera* (pestaña 4): todos los clientes, marcados como **Particular** o **Estudio** de arquitectura
    (se elige en la ficha del cliente o en Presupuesto → «Tipo de cliente»). Arriba, lo aprobado, lo abonado
    y lo que falta cobrar, separado entre particulares y estudios; se filtra por tipo y «Solo con saldo
    pendiente». En cada presupuesto se anota cuánto **abonaron**. Planillas y copias están en «Más».
  - *Resumen* (pestaña 5, sólo administración): filtro **semanal, mensual, anual o todo**, con ‹ › para ir a
    períodos anteriores. Arriba: vendido, cobrado (ingresos), gastos (egresos), resultado, ticket promedio y % de
    presupuestos aprobados. Tortas interactivas (pasar el mouse muestra el valor; tocar la leyenda saca o vuelve
    a poner una porción; **tocar la torta la abre grande en 3D**, se gira e inclina arrastrando y Esc la cierra): ingresos y egresos, egresos por rubro, ventas por tipo de cliente, cobranza de lo
    vendido, presupuestos aprobados/enviados/rechazados y cómo se reparte cada venta (placas, mecanizado, laca,
    extras, ganancia, IVA). Los **gastos** se cargan ahí mismo (fecha, rubro, detalle, monto). Lo cobrado cuenta
    el día en que se anota el abonado en la Cartera; lo abonado antes de esta versión, el día del presupuesto.
  - *Precio de la placa* (Presupuesto → «Placa: se cobra»): por defecto **hasta el corte**: un corte recto
    pasando la última pieza; el retazo rectangular que queda del otro lado no se cobra (si es más chico que el
    «retazo mínimo», se cobra la placa entera). Las piezas se acomodan juntas hacia un lado para que el retazo
    salga grande. También se puede cobrar solo los m² de las piezas o las placas enteras.
  - *Presupuesto para el cliente* → «Cómo se presenta»: por defecto **un solo ítem** con el nombre del mueble
    (p. ej. «Amoblamiento para horno», con todo incluido); o **detallado** (materiales, mecanizado, laca, extras),
    siempre sin medidas ni espesores de placa. Los ítems se traen del cálculo, se cargan a mano o se escriben de
    corrido. **Corregir ortografía** los arregla (usa LanguageTool por internet) y **Exportar PDF**
    los pone en la plantilla de Metromaderas (en la ventana de impresión: *Guardar como PDF*).
  - *Guardar en Cartera* suma el presupuesto a la ficha del cliente: cuánto gastó y cuántos m² de
    placa y de laca lleva consumidos. Se exporta a planilla (CSV para Excel) y a copia de seguridad.
  - Todo se guarda en esta PC, en `working-files\metromaderas`. Conviene copiar esa carpeta (o bajar
    la copia de seguridad) cada tanto.
  - **Usuarios** (portada de entrada): la app abre con una portada que pide usuario y contraseña, tanto
    en Administración como en Diseño CNC. La primera vez pide crear el usuario de administración; los
    demás se crean en Ajustes → Usuarios. Hay dos roles: **Administración** (ve todo) y **Taller** (ve
    Pedido, Placas, Ajustes sin precios y Diseño CNC; Presupuesto 🔒 y Cartera 🔒 piden entrar con un
    usuario de administración). La sesión dura 12 horas o hasta «Salir», arriba a la derecha.
    En la PC del taller los usuarios valen para todas las computadoras que entran a ella. Si se olvidan
    todas las contraseñas, se borra `working-files\metromaderas\usuarios.json` y la app pide crear uno nuevo.
  - En la **versión web** los usuarios se guardan en cada navegador: en cada computadora hay que crearlos
    de nuevo, y es más débil (frena al que no tiene usuario, no a alguien que sepa usar las herramientas
    del navegador).
  - **Varias PCs**: `Iniciar Lamina Metromaderas (Windows).bat` atiende sólo a la PC donde se abre. Para
    que entren las demás PCs del taller, abrí en la PC principal
    `Iniciar Lamina Metromaderas - red del taller (Windows).bat`: muestra la dirección
    (`http://192.168.x.x:8000/admin`) que se escribe en las otras. Windows puede preguntar por el
    firewall: permití el acceso en redes privadas.
  - **Se actualiza solo**: los dos arrancadores, al abrirse, se fijan en GitHub si hay una versión nueva
    y la copian encima (`actualizar-metromaderas.ps1`). No tocan `working-files` (clientes, presupuestos,
    trabajos) ni los propios `.bat`. Sin internet arranca con la versión que ya está. Para tomar un cambio:
    cerrar la ventana negra y volver a abrir el arrancador; las otras PCs sólo recargan la página.
- **Diseño CNC** (`http://localhost:8000`): Lamina, con el **Mueble paramétrico** en *Technique*:
  medidas, fondo, techo, zócalo, divisiones, estantes, puertas y unión tarugo, minifix, confirmat o
  **Genifix** (todo de cara, sin agujeros de canto).
  Arriba: techo entero, **dos fajas** (bajo mesada) **echadas** o **verticales** (paradas de canto, adelante y
  atrás, con su ancho a elección), o sin techo.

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
