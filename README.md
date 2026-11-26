# Generador de Presupuestos Profesional

Aplicación de escritorio para crear, guardar y consultar presupuestos de una tienda. Permite buscar artículos en un catálogo, calcular subtotales y totales, mantener un historial por cliente y fecha, y exportar o imprimir presupuestos.

## Funciones

- Crear presupuestos con cliente, fecha, moneda y artículos.
- Buscar artículos del catálogo mientras se escribe. La búsqueda considera coincidencias aproximadas y algunos errores tipográficos.
- Completar automáticamente el precio unitario al elegir un artículo existente.
- Incorporar artículos nuevos al catálogo con su precio.
- Agregar, editar y eliminar artículos del presupuesto.
- Seleccionar varios artículos con `Ctrl` y eliminarlos en grupo. La tecla `Supr` o `Delete` también elimina los artículos seleccionados, previa confirmación.
- Administrar el catálogo: buscar, ordenar, editar y eliminar artículos.
- Guardar y cargar presupuestos en formato TXT.
- Buscar el historial por nombre de cliente o fecha.
- Importar archivos TXT anteriores al historial.
- Cargar presupuestos guardados para continuar editándolos.
- Exportar el presupuesto a PDF con los artículos numerados y organizados en columnas.
- Imprimir el presupuesto después de guardar una copia TXT de respaldo.

## Tecnologías

El programa está escrito en **Python** y utiliza principalmente módulos de la biblioteca estándar:

- `tkinter` y `tkinter.ttk`: interfaz gráfica.
- `tkinter.filedialog`, `tkinter.messagebox` y `tkinter.simpledialog`: selección de archivos, avisos y diálogos.
- `sqlite3`: historial local de clientes y presupuestos.
- `json`: almacenamiento del catálogo de artículos.
- `difflib.SequenceMatcher`: búsqueda aproximada de artículos.
- `datetime`: fechas y marcas de tiempo.
- `os`, `tempfile` y `textwrap`: gestión de archivos, impresión y formato del PDF.

No requiere instalar paquetes de Python adicionales. El PDF se genera desde el propio programa.

## Requisitos

- Python 3.8 o posterior.
- Tkinter disponible en la instalación de Python.
- En Linux, puede ser necesario instalar el paquete Tkinter del sistema, por ejemplo `python3-tk`.
- Para imprimir físicamente, debe haber una impresora configurada y una aplicación PDF asociada en el sistema.

## Cómo ejecutar

Abre una terminal en la carpeta del proyecto y ejecuta:

```powershell
python presupuestos_pro.py
```

En algunos equipos, puede ser necesario usar:

```powershell
py presupuestos_pro.py
```

## Uso básico

1. Escribe el nombre del cliente y selecciona la moneda.
2. En **Descripción**, comienza a escribir el nombre del artículo.
3. Elige una sugerencia para completar automáticamente el precio. Si el artículo no existe, puedes incorporarlo al catálogo al agregarlo.
4. Indica la cantidad y pulsa **Agregar artículo**.
5. Para editar una línea, haz doble clic sobre ella, modifica los campos y pulsa **Guardar edición**.
6. Para cambiar el artículo de una línea, selecciona otro artículo del catálogo o confirma la creación de uno nuevo.
7. Usa **Guardar TXT** para guardar el presupuesto en texto.

### Exportar o imprimir

Las opciones **Exportar PDF** e **Imprimir** guardan primero una copia TXT:

- **Exportar PDF** pide la ubicación del TXT y después dónde guardar el PDF.
- **Imprimir** pide la ubicación del TXT y, una vez guardado, envía el documento a la aplicación de impresión predeterminada.

### Historial

Abre **Historial de presupuestos** para buscar por cliente o fecha. Desde allí puedes cargar un presupuesto, exportarlo, imprimirlo, importar archivos TXT anteriores o eliminarlo previa confirmación.

### Administrar artículos

Abre **Administrar catálogo** para ver, buscar, ordenar, editar o eliminar artículos. Los cambios se guardan y estarán disponibles en futuros presupuestos.

## Archivos de datos

El programa crea y usa estos archivos:

- `articulos.json`: catálogo de artículos. Se guarda en la carpeta desde la que se inicia el programa.
- `presupuestos.db`: base de datos local de clientes, presupuestos y sus artículos. Se guarda junto a `presupuestos_pro.py`.
- Los archivos `.txt` y `.pdf` se guardan en las ubicaciones que el usuario elige.

Conviene hacer copias de seguridad de estos archivos. El historial de clientes puede contener datos personales; evita publicar la base de datos real en un repositorio público.

Si quieres evitar subir datos locales a GitHub, puedes añadir esto a `.gitignore`:

```gitignore
articulos.json
presupuestos.db
__pycache__/
*.py[cod]
```

## Privacidad y envío por WhatsApp

La aplicación no envía presupuestos por WhatsApp. El envío mediante WhatsApp podría añadirse en una versión futura.

## Licencia

Pendiente de definir.