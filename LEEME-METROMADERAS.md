# Lamina para Metromaderas

Esta carpeta es una copia propia (fork) de [Lamina](https://github.com/marcelfarres/lamina),
versión 0.4.2, con lo del taller agregado encima.

## Las pantallas

- **Inicio** (`http://localhost:8000/inicio`, la que abre el arrancador): la portada, con el titular, la
  fresa animada sobre tres haces de líneas que se estiran hacia el mouse cuando se acerca (y al mover el mouse deja una estela de luz naranja que enciende la grilla de puntos) e «Iniciar sesión». Adentro, el header muestra sólo la parte de la cuenta (Administración,
  con el «+» que abre sus secciones y «Trabajo nuevo», o Diseño CNC) y el cuadrado de la cuenta con «Salir».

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
    extras, ganancia, IVA), más **Falta cobrar**: los clientes que deben, a hoy, con teléfono y hace cuánto.
  - *Sueldos* y *Gastos* (pestañas del header, sólo administración, con el mismo filtro de período): en Sueldos
    se anota cada pago por empleado con las horas extra; **Importar planilla de sueldos** suma de una vez los pagos de una planilla convertida (no borra ni duplica) y **Exportar Excel de sueldos** baja el año en el formato de la planilla SUELDOS (un bloque por quincena con recibo, premio, horas extra, adelantos, banco y efectivo, con sus fórmulas, y la hoja de Oscar); en Gastos, fecha, rubro, detalle y monto. Los **extras** de los
    presupuestos aprobados (flete, colocación, herrajes…) entran solos a Gastos con su rubro, que se adivina del
    texto y se cambia en Pedido → Extras (si se cambia después de guardar, tocar «Actualizar en Cartera»). Lo cobrado cuenta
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
  - *Cantos en cada mueble* (Presupuesto → mueble → **+ Canto**): se busca el canto de San Francisco, se
    ponen los metros y suma metros × precio al importe del mueble. Con la app instalada trae el precio de ese
    día de la tienda (⟳ precios lo vuelve a traer). La ganancia va sólo sobre placas y laca: los
    **extras** y el **Mecanizado CNC** (en gris) se suman a costo, después de la ganancia y antes del IVA.
  - *Catálogo de San Francisco* (Ajustes): placas, **857 cantos** y **1901 herrajes** con rubro, marca y
    precio. «Agregar» los pasa a tus listas; un herraje con precio se suma en Extras pidiendo la cantidad.
  - *Mis cantos* (Ajustes → Placas y precios): **+ Canto** agrega uno a mano (nombre, medida y $ por metro) y
    **Buscar canto en el catálogo** abre el catálogo ya en Cantos.
  - *Cantos de cada mueble* (Pedido → mueble → **+ Canto**, al lado de «+ Pieza»): elegís el canto de Mis cantos y
    ponés los metros que lleva ese mueble. Se cobra metros × $ por metro y **lleva ganancia**, como las placas.
  - *Guardar en Cartera* suma el presupuesto a la ficha del cliente: cuánto gastó y cuántos m² de
    placa y de laca lleva consumidos. Se exporta a planilla (CSV para Excel) y a copia de seguridad.
  - Todo se guarda en esta PC, en `working-files\metromaderas`.
  - **Copia de seguridad automática** (Ajustes → «Copia de seguridad automática»): la PC principal guarda sola
    `metromaderas_copia_AAAA-MM-DD.json` (una por día, se rehace un minuto después de cada cambio, quedan 60
    días) en la carpeta que se elija; si es una carpeta de **Google Drive para escritorio**, se sube sola a Drive.
    Sin carpeta elegida usa `Mi unidad\Metromaderas copias`. Para volver a una copia: Cartera → Más →
    *Restaurar copia*.
  - **Cuentas**: la app abre en la portada (Inicio), siempre sin sesión: el titular, la madera con la
    fresa y «Iniciar sesión» arriba a la derecha. Hay dos cuentas fijas: **Administración** entra sólo a
    Administración (pedido, placas, presupuesto, cartera, resumen y ajustes) y **CNC** sólo a Diseño CNC.
    Las contraseñas no están escritas en la app (sólo su huella cifrada). La sesión es de la pestaña:
    abrir la app de nuevo, o una pestaña nueva, pide entrar otra vez; «Salir» está arriba a la derecha.
    Administración o Diseño CNC sin sesión mandan a la portada y, al entrar, vuelven a donde iban.
  - En la **versión web** la contraseña la controla el navegador: frena al que no la sabe, no a alguien
    que sepa usar las herramientas del navegador.
  - **Varias PCs**: `Iniciar METROMADERAS (Windows).bat` abre el programa en la PC principal y lo deja
    abierto para las demás: muestra la dirección (`http://192.168.x.x:8000/admin`) que se escribe en las
    otras. Windows puede preguntar por el firewall: permití el acceso en redes privadas.
  - **Se actualiza solo**: el arrancador, al abrirse, se fija en GitHub si hay una versión nueva y la copia
    encima (`actualizar-metromaderas.ps1`), incluido el propio arrancador (si cambió, se vuelve a abrir solo).
    No toca `working-files` (clientes, presupuestos, sueldos, gastos) ni `proyectos`. Sin internet arranca
    con la versión que ya está. **Con el programa abierto** también: cada media hora se fija en GitHub y,
    si hay una versión nueva, espera a que nadie haya guardado nada por 10 minutos, se reinicia solo y
    las páginas de todas las PCs se recargan solas (nadie tiene que volver a entrar). Diseño CNC sólo
    avisa con un cartel «Recargar ahora», para no perder un modelo abierto.
- **Diseño CNC** (`http://localhost:8000`): Lamina, con el **Mueble paramétrico** en *Technique*:
  medidas, fondo, techo, zócalo, divisiones, estantes, puertas y unión tarugo, minifix, confirmat o
  **Genifix** (todo de cara, sin agujeros de canto).
  Arriba: techo entero, **dos fajas** (bajo mesada) **echadas** o **verticales** (paradas de canto, adelante y
  atrás, con su ancho a elección), o sin techo.

## Versión web

La misma aplicación corre en el navegador desde GitHub Pages (ver más abajo cómo activarla). En la
versión web lo de Administración queda guardado en ese navegador: bajá la copia de seguridad.

## Instalar y abrir en la PC del taller (Windows)

1. Copiá esta carpeta entera a la PC, por ejemplo a `C:\Metromaderas` (una sola vez; después se
   actualiza sola). Si había una instalación anterior, copiá su carpeta `working-files` adentro.
2. Doble clic en **`Iniciar METROMADERAS (Windows).bat`**.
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
