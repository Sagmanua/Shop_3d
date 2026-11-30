# Unidad 4 · Probador virtual de accesorios

Proyecto personal de Desarrollo de Interfaces, 2.º DAM. El catálogo permite elegir gafas, tocados o joyería, combinarlos sobre la imagen de la cámara y recorrer una compra de demostración. Los modelos 3D siguen la orientación de la cabeza. Los fotogramas se procesan en el equipo local y el catálogo se puede utilizar sin cámara.

## Ejecutar y demostrar

Desde la carpeta del proyecto, con Python 3.11 o 3.12:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python server.py
```

Si ya existe el entorno con las dependencias, basta con ejecutar el último comando. Abrir [el probador](http://127.0.0.1:8765) y [los prototipos](http://127.0.0.1:8765/diseno). En Windows, sustituir `.venv/bin/python` por `.venv\Scripts\python.exe`.

1. Buscar «gorra negra». El catálogo muestra el número de coincidencias y conserva la categoría seleccionada.
2. Activar **Probar** con Enter. El foco pasa a **Activar cámara**. Con el permiso concedido se muestra la cámara y se actualizan las medidas al detectar un rostro.
3. Cambiar el accesorio en un selector. Usar **Quitar accesorios** y **Deshacer** para demostrar que la selección se recupera.
4. Volver al catálogo. Abrir **Comprar**, cancelar con Esc y volver a abrir el diálogo. Confirmar la simulación y comprobar el mensaje de éxito.
5. Abrir la ayuda con **Alt+Mayús+P**, cerrarla con **Esc** y comprobar que el foco vuelve a **Ayuda**.

## Aplicación de los contenidos de la unidad

- **Usabilidad y diseño centrado en tareas.** La página principal ofrece búsqueda y filtros sin pedir acceso a la cámara. La navegación distingue catálogo, probador y ayuda. La cámara se inicia y se detiene con una acción explícita. Se conserva el contexto al cambiar de accesorio.
- **Accesibilidad.** El idioma se declara en HTML. Las imágenes de productos tienen texto alternativo. Los campos muestran etiquetas asociadas, los avisos usan regiones de estado o alerta y los controles nativos exponen su función. Todos los controles del recorrido principal admiten teclado. El enlace de salto y el foco de dos tonos ayudan a recorrer la interfaz.
- **Wireframe y mockup.** `/diseno` muestra la organización de las tres pantallas en baja fidelidad y la apariencia de tarjetas, controles, error y confirmación en alta fidelidad. El mockup enlaza con el recorrido implementado.
- **Estructura.** La navegación principal tiene tres destinos. El filtro afecta a la lista de productos. La ficha conserva el mismo vínculo al catálogo y el diálogo de compra ofrece Cancelar y Confirmar. El atajo de ayuda se anuncia junto al botón.
- **Aspecto y distribución.** Las tarjetas mantienen el mismo orden de imagen, nombre, precio y acciones. La cuadrícula se adapta al espacio disponible. Los estilos compartidos definen colores y bordes. Las acciones tienen texto visible y un área de activación de al menos 44 px en botones y campos.
- **Elementos interactivos.** Los desplegables permiten una única opción por categoría. La casilla de espejo tiene un efecto independiente. Los botones muestran foco, pulsación y deshabilitación. La selección se comunica en el control y mediante texto.
- **Secuencia de control.** El catálogo muestra carga, resultados, lista vacía y recuperación de errores. La cámara muestra permiso pendiente, detección y errores con instrucciones. El servidor valida los índices de accesorios y el formato de la imagen. Retirar la selección es reversible. La confirmación de compra muestra el producto y el precio de ejemplo antes del resultado.

## Comprobaciones realizadas

**Contraste.** El script `verificar_ud04.py` reproduce las mediciones. Los pares comprobados superaron 4,5:1 para texto y 3:1 para bordes y foco. El texto secundario dio **8,32:1**, el texto deshabilitado **6,16:1**, el texto de error **10,20:1**, el borde del campo **3,81:1** y el foco frente al panel **14,78:1**.

**Recorrido por teclado.** En el navegador se verificó abrir la ayuda con el atajo y cerrarla con Esc, buscar «gorra negra», activar Probar con Tab y Enter, quitar y deshacer la selección y confirmar la compra simulada con el teclado. También se comprobó el foco inicial en Cancelar al abrir el diálogo de compra.

**Rutas locales.** El script comprueba el catálogo, las 14 fichas e imágenes, los prototipos, la confirmación y una descarga GLB.

```bash
.venv/bin/python verificar_ud04.py
```

Las verificaciones cubren criterios concretos de la unidad, en especial WCAG 2.2 **1.3.1**, **1.4.3**, **1.4.11**, **2.1.1**, **2.4.7**, **2.4.11**, **3.3.1**, **3.3.3** y **4.1.2**. Para esta entrega se documentan comprobaciones parciales. Quedan pendientes un ensayo con cámara real en esta versión, una auditoría completa con tecnologías de asistencia y una prueba con usuarios.

## Prueba de usabilidad con participantes

En un portátil con cámara, pedir a cada participante que encuentre la gorra negra, la seleccione y complete la compra simulada. Repetir la tarea con teclado. Para valorar eficacia, registrar quién llega al resultado sin ayuda. Para valorar eficiencia, cronometrar desde que se presenta la tarea y anotar errores, retrocesos y solicitudes de ayuda. Para valorar satisfacción, pedir una puntuación del 1 al 5 y una frase sobre el paso menos claro. Aplicar una mejora a partir de las observaciones y repetir la tarea. Los datos de esta prueba se recogen al ejecutarla.

## Organización del código

- `server.py` sirve la web y procesa los fotogramas. `tracking.py`, `geometry.py` y `rendering.py` separan seguimiento, medidas y dibujo.
- `wardrobe.py` registra los accesorios y `products.py` construye el catálogo y las fichas.
- `web/ui.js` gestiona filtros, selección y cámara. `web/dialogs.js` gestiona apertura, atajo y devolución del foco. `web/ui.css` comparte los estilos entre vistas.
