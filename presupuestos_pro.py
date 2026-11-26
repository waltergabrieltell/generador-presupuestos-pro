import json
import os
import sqlite3
import tempfile
import textwrap
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from datetime import datetime
from difflib import SequenceMatcher


ARCHIVO_CATALOGO = "articulos.json"
PUNTUACION_MINIMA = 0.55
ARCHIVO_BASE_DATOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'presupuestos.db')


class PresupuestoApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Generador de Presupuestos")
        self.root.geometry("900x650")
        self.root.minsize(500, 340)

        self.items = []
        self.editing_index = None
        self.catalogo = self.cargar_catalogo()
        self.db_path = ARCHIVO_BASE_DATOS
        self.presupuesto_id_actual = None
        self.ventana_historial = None
        self.inicializar_base_datos()
        self.resultados_busqueda = []
        self.after_busqueda_id = None
        self.indice_sugerencia = -1
        self.ventana_catalogo = None

        # Estilo sencillo y uniforme
        self.style = ttk.Style()
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        self.style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
        self.style.configure("Section.TLabelframe.Label", font=("Segoe UI", 10, "bold"))
        self.style.configure("Total.TLabel", font=("Segoe UI", 12, "bold"))
        self.style.configure("Treeview", rowheight=27)
        self.style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

        # Paleta de acciones: distingue guardar, exportar, consultar y eliminar.
        self.style.configure("TButton", font=("Segoe UI", 9), padding=(11, 7))
        estilos_accion = {
            "Primary.TButton": ("#2563EB", "#FFFFFF", "#1D4ED8"),
            "Success.TButton": ("#16855B", "#FFFFFF", "#116B49"),
            "Pdf.TButton": ("#7048C8", "#FFFFFF", "#5C35B1"),
            "Info.TButton": ("#0F766E", "#FFFFFF", "#115E59"),
            "Danger.TButton": ("#D94B4B", "#FFFFFF", "#B83232"),
            "Secondary.TButton": ("#526174", "#FFFFFF", "#3F4A59"),
        }
        for nombre_estilo, (fondo, texto, hover) in estilos_accion.items():
            self.style.configure(
                nombre_estilo,
                background=fondo,
                foreground=texto,
                borderwidth=0,
                focusthickness=2,
                focuscolor="#93C5FD",
                padding=(12, 8),
                font=("Segoe UI", 9, "bold")
            )
            self.style.map(
                nombre_estilo,
                background=[("disabled", "#CBD5E1"), ("pressed", hover), ("active", hover)],
                foreground=[("disabled", "#64748B"), ("!disabled", texto)]
            )

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        # Área desplazable para que los controles sigan accesibles en ventanas pequeñas.
        area = ttk.Frame(self.root)
        area.grid(row=0, column=0, sticky="nsew")
        area.columnconfigure(0, weight=1)
        area.rowconfigure(0, weight=1)

        canvas = tk.Canvas(area, highlightthickness=0)
        barra_vertical = ttk.Scrollbar(area, orient="vertical", command=canvas.yview)
        barra_horizontal = ttk.Scrollbar(area, orient="horizontal", command=canvas.xview)
        canvas.configure(yscrollcommand=barra_vertical.set, xscrollcommand=barra_horizontal.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        barra_vertical.grid(row=0, column=1, sticky="ns")
        barra_horizontal.grid(row=1, column=0, sticky="ew")

        main = ttk.Frame(canvas, padding=(4, 2, 4, 8))
        ventana_contenido = canvas.create_window((0, 0), window=main, anchor="nw")

        def actualizar_region_desplazamiento(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def ajustar_ancho_contenido(event):
            ancho = max(event.width, main.winfo_reqwidth())
            alto = max(event.height, main.winfo_reqheight())
            canvas.itemconfigure(ventana_contenido, width=ancho, height=alto)

        main.bind("<Configure>", actualizar_region_desplazamiento)
        canvas.bind("<Configure>", ajustar_ancho_contenido)

        def desplazar_con_rueda(event):
            if getattr(event, "delta", 0):
                canvas.yview_scroll(int(-event.delta / 120), "units")
            elif getattr(event, "num", None) == 4:
                canvas.yview_scroll(-1, "units")
            elif getattr(event, "num", None) == 5:
                canvas.yview_scroll(1, "units")

        canvas.bind_all("<MouseWheel>", desplazar_con_rueda)
        canvas.bind_all("<Button-4>", desplazar_con_rueda)
        canvas.bind_all("<Button-5>", desplazar_con_rueda)

        # Sugerencias flotantes: esta ventana no roba el foco del campo.
        self.ventana_sugerencias = tk.Toplevel(root)
        self.ventana_sugerencias.withdraw()
        self.ventana_sugerencias.overrideredirect(True)
        self.ventana_sugerencias.attributes("-topmost", True)
        self.lista_sugerencias = tk.Listbox(
            self.ventana_sugerencias,
            height=7,
            exportselection=False,
            activestyle="dotbox",
            relief="solid",
            borderwidth=1
        )
        self.lista_sugerencias.pack(fill="both", expand=True)
        self.lista_sugerencias.bind("<ButtonRelease-1>", self.seleccionar_con_raton)

        # Encabezado
        encabezado = ttk.Frame(main, padding=(18, 14, 18, 8))
        encabezado.grid(row=0, column=0, sticky="ew")
        encabezado.columnconfigure(0, weight=1)
        ttk.Label(encabezado, text="Generador de presupuestos", style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(encabezado, text="Completa los datos y añade los artículos al presupuesto").grid(
            row=1, column=0, sticky="w", pady=(3, 0)
        )

        # Datos del presupuesto
        datos_frame = ttk.LabelFrame(
            main, text="Datos del presupuesto", style="Section.TLabelframe", padding=12
        )
        datos_frame.grid(row=1, column=0, sticky="ew", padx=18, pady=(4, 8))
        datos_frame.columnconfigure(1, weight=2)
        datos_frame.columnconfigure(3, weight=1)
        datos_frame.columnconfigure(5, weight=1)

        ttk.Label(datos_frame, text="Cliente").grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.cliente_entry = ttk.Entry(datos_frame)
        self.cliente_entry.grid(row=0, column=1, sticky="ew", padx=(0, 18))

        ttk.Label(datos_frame, text="Moneda").grid(row=0, column=2, sticky="w", padx=(0, 8))
        self.moneda_var = tk.StringVar(value="Euros")
        self.moneda_menu = ttk.Combobox(
            datos_frame, textvariable=self.moneda_var,
            values=["Euros", "Dólares", "Pesos"], state="readonly", width=14
        )
        self.moneda_menu.grid(row=0, column=3, sticky="ew", padx=(0, 18))
        self.moneda_menu.bind("<<ComboboxSelected>>", lambda event: self.update_tree())

        ttk.Label(datos_frame, text="Fecha").grid(row=0, column=4, sticky="w", padx=(0, 8))
        self.fecha_var = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        self.fecha_entry = ttk.Entry(datos_frame, textvariable=self.fecha_var, state="readonly", width=14)
        self.fecha_entry.grid(row=0, column=5, sticky="ew")

        # Entrada de artículos
        self.items_frame = ttk.LabelFrame(
            main, text="Añadir artículo", style="Section.TLabelframe", padding=12
        )
        self.items_frame.grid(row=2, column=0, sticky="new", padx=18, pady=8)
        self.items_frame.columnconfigure(1, weight=3)
        self.items_frame.columnconfigure(3, weight=1)
        self.items_frame.columnconfigure(5, weight=1)

        ttk.Label(self.items_frame, text="Descripción").grid(row=0, column=0, sticky="w", padx=(0, 7), pady=4)
        self.desc_entry = ttk.Entry(self.items_frame)
        self.desc_entry.grid(row=0, column=1, sticky="ew", padx=(0, 14), pady=4)
        self.desc_entry.bind("<KeyRelease>", self.programar_busqueda)
        self.desc_entry.bind("<Down>", self.siguiente_sugerencia)
        self.desc_entry.bind("<Up>", self.anterior_sugerencia)
        self.desc_entry.bind("<Return>", self.aceptar_sugerencia)
        self.desc_entry.bind("<Escape>", self.ocultar_sugerencias)
        self.desc_entry.bind("<FocusOut>", self.ocultar_sugerencias)

        ttk.Label(self.items_frame, text="Cantidad").grid(row=0, column=2, sticky="w", padx=(0, 7), pady=4)
        self.cant_entry = ttk.Entry(self.items_frame, width=9)
        self.cant_entry.grid(row=0, column=3, sticky="ew", padx=(0, 14), pady=4)

        ttk.Label(self.items_frame, text="Precio unitario").grid(row=0, column=4, sticky="w", padx=(0, 7), pady=4)
        self.pu_entry = ttk.Entry(self.items_frame, width=13)
        self.pu_entry.grid(row=0, column=5, sticky="ew", padx=(0, 14), pady=4)

        botones_articulo = ttk.Frame(self.items_frame)
        botones_articulo.grid(row=0, column=6, columnspan=2, sticky="e", pady=4)
        self.add_button = ttk.Button(botones_articulo, text="Agregar artículo", command=self.add_item, style="Primary.TButton")
        self.add_button.pack(side="left", padx=(0, 6))
        self.edit_button = ttk.Button(
            botones_articulo, text="Guardar edición", command=self.save_edit, state="disabled", style="Success.TButton"
        )
        self.edit_button.pack(side="left")

        # Lista de artículos
        lista_frame = ttk.LabelFrame(
            main, text="Artículos del presupuesto", style="Section.TLabelframe", padding=10
        )
        lista_frame.grid(row=3, column=0, sticky="nsew", padx=18, pady=8)
        main.rowconfigure(3, weight=1)
        lista_frame.columnconfigure(0, weight=1)
        lista_frame.rowconfigure(0, weight=1)

        columnas = ("Descripción", "Cantidad", "Precio unitario", "Subtotal")
        self.tree = ttk.Treeview(lista_frame, columns=columnas, show="headings", height=10, selectmode="extended")
        self.tree.heading("Descripción", text="Descripción")
        self.tree.heading("Cantidad", text="Cantidad")
        self.tree.heading("Precio unitario", text="Precio unitario")
        self.tree.heading("Subtotal", text="Subtotal")
        self.tree.column("Descripción", width=390, minwidth=220, anchor="w", stretch=True)
        self.tree.column("Cantidad", width=100, minwidth=75, anchor="center", stretch=False)
        self.tree.column("Precio unitario", width=150, minwidth=120, anchor="e", stretch=False)
        self.tree.column("Subtotal", width=160, minwidth=130, anchor="e", stretch=False)
        self.tree.grid(row=0, column=0, sticky="nsew")

        barra_tabla = ttk.Scrollbar(lista_frame, orient="vertical", command=self.tree.yview)
        barra_tabla.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=barra_tabla.set)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Double-1>", self.edit_item)
        self.tree.bind("<Delete>", self.eliminar_con_tecla)
        self.tree.bind("<KP_Delete>", self.eliminar_con_tecla)
        acciones = ttk.Frame(lista_frame)
        acciones.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.eliminar_button = ttk.Button(
            acciones, text="Eliminar seleccionados", command=self.delete_item, style="Danger.TButton"
        )
        self.eliminar_button.pack(side="left")
        self.catalogo_button = ttk.Button(
            acciones, text="Administrar catálogo", command=self.abrir_catalogo, style="Secondary.TButton"
        )
        self.catalogo_button.pack(side="left", padx=8)
        self.historial_button = ttk.Button(acciones, text='Historial de presupuestos', command=self.abrir_historial, style="Info.TButton")
        self.historial_button.pack(side='left', padx=5)
        ttk.Label(acciones, text="Doble clic en una fila para editarla").pack(side="right")

        # Pie: total y acciones de archivo
        pie = ttk.Frame(main, padding=(18, 8, 18, 14))
        pie.grid(row=4, column=0, sticky="ew")
        pie.columnconfigure(1, weight=1)

        ttk.Label(pie, text="Total general", style="Total.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 10)
        )
        self.total_var = tk.StringVar(value="0.00 Euros")
        self.total_entry = ttk.Entry(
            pie, textvariable=self.total_var, state="readonly", width=20, justify="right"
        )
        self.total_entry.grid(row=0, column=1, sticky="w")

        botones_archivo = ttk.Frame(pie)
        botones_archivo.grid(row=0, column=2, sticky="e")
        self.load_button = ttk.Button(
            botones_archivo, text="Cargar presupuesto", command=self.load_presupuesto, style="Secondary.TButton"
        )
        self.load_button.pack(side="left", padx=5)
        self.exportar_actual_button = ttk.Button(
            botones_archivo, text="Exportar PDF", command=self.exportar_pdf_actual, style="Pdf.TButton"
        )
        self.exportar_actual_button.pack(side="left", padx=5)
        self.imprimir_actual_button = ttk.Button(
            botones_archivo, text="Imprimir", command=self.imprimir_presupuesto_actual, style="Info.TButton"
        )
        self.imprimir_actual_button.pack(side="left", padx=5)
        self.save_button = ttk.Button(
            botones_archivo, text="Guardar TXT", command=self.save_presupuesto, style="Success.TButton"
        )
        self.save_button.pack(side="left", padx=(5, 0))

        self.root.bind("<Configure>", self.reubicar_sugerencias)
    # ---------- Catálogo: carga y guardado ----------

    def cargar_catalogo(self):
        if not os.path.exists(ARCHIVO_CATALOGO):
            return []

        try:
            with open(ARCHIVO_CATALOGO, "r", encoding="utf-8") as archivo:
                datos = json.load(archivo)

            # Admite el formato anterior: {"Lapiz": 0.5}
            if isinstance(datos, dict):
                catalogo = []
                for descripcion, precio in datos.items():
                    try:
                        catalogo.append({
                            "descripcion": str(descripcion),
                            "precio": float(precio)
                        })
                    except (TypeError, ValueError):
                        continue
                return catalogo

            # Formato actual: [{"descripcion": "...", "precio": 0.5}]
            if isinstance(datos, list):
                catalogo = []
                for articulo in datos:
                    if not isinstance(articulo, dict):
                        continue
                    try:
                        descripcion = str(
                            articulo["descripcion"]
                        ).strip()
                        precio = float(articulo["precio"])
                        if descripcion:
                            catalogo.append({
                                "descripcion": descripcion,
                                "precio": precio
                            })
                    except (KeyError, TypeError, ValueError):
                        continue
                return catalogo

            return []

        except (OSError, json.JSONDecodeError) as error:
            messagebox.showwarning(
                "Catálogo",
                f"No se pudo leer {ARCHIVO_CATALOGO}:\n{error}"
            )
            return []

    def guardar_catalogo(self):
        try:
            with open(ARCHIVO_CATALOGO, "w", encoding="utf-8") as archivo:
                json.dump(
                    self.catalogo,
                    archivo,
                    ensure_ascii=False,
                    indent=4
                )
        except OSError as error:
            messagebox.showerror(
                "Error al guardar catálogo",
                f"No se pudo guardar el catálogo:\n{error}"
            )

    # ---------- Historial de clientes y presupuestos ----------

    def inicializar_base_datos(self):
        with sqlite3.connect(self.db_path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS clientes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL COLLATE NOCASE UNIQUE)""")
            db.execute("""CREATE TABLE IF NOT EXISTS presupuestos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente_id INTEGER NOT NULL,
                fecha TEXT NOT NULL,
                moneda TEXT NOT NULL,
                total REAL NOT NULL,
                ruta_txt TEXT,
                creado TEXT NOT NULL,
                FOREIGN KEY(cliente_id) REFERENCES clientes(id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS presupuesto_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                presupuesto_id INTEGER NOT NULL,
                descripcion TEXT NOT NULL,
                cantidad INTEGER NOT NULL,
                precio REAL NOT NULL,
                subtotal REAL NOT NULL,
                FOREIGN KEY(presupuesto_id) REFERENCES presupuestos(id)
                    ON DELETE CASCADE)""")

    def guardar_presupuesto_en_db(self, ruta_txt):
        cliente = self.cliente_entry.get().strip() or "Sin nombre"
        fecha = self.fecha_var.get().strip()
        moneda = self.moneda_var.get()
        total = sum(item[3] for item in self.items)
        with sqlite3.connect(self.db_path) as db:
            db.execute("INSERT OR IGNORE INTO clientes(nombre) VALUES (?)", (cliente,))
            cliente_id = db.execute(
                "SELECT id FROM clientes WHERE nombre = ? COLLATE NOCASE", (cliente,)
            ).fetchone()[0]
            if self.presupuesto_id_actual is None:
                cur = db.execute(
                    """INSERT INTO presupuestos(cliente_id, fecha, moneda, total, ruta_txt, creado)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (cliente_id, fecha, moneda, total, ruta_txt,
                     datetime.now().isoformat(timespec="seconds")))
                self.presupuesto_id_actual = cur.lastrowid
            else:
                db.execute(
                    "UPDATE presupuestos SET cliente_id=?, fecha=?, moneda=?, total=?, ruta_txt=? WHERE id=?",
                    (cliente_id, fecha, moneda, total, ruta_txt, self.presupuesto_id_actual))
                db.execute("DELETE FROM presupuesto_items WHERE presupuesto_id=?", (self.presupuesto_id_actual,))
            db.executemany(
                "INSERT INTO presupuesto_items(presupuesto_id, descripcion, cantidad, precio, subtotal) VALUES (?, ?, ?, ?, ?)",
                [(self.presupuesto_id_actual, d, c, p, sub) for d, c, p, sub in self.items])

    def abrir_historial(self):
        if self.ventana_historial and self.ventana_historial.winfo_exists():
            self.ventana_historial.lift()
            self.actualizar_historial()
            return
        win = tk.Toplevel(self.root)
        win.title("Clientes e historial de presupuestos")
        win.geometry("850x520")
        win.minsize(620, 380)
        win.transient(self.root)
        self.ventana_historial = win

        filtros = ttk.LabelFrame(win, text="Buscar presupuestos", padding=10)
        filtros.pack(fill="x", padx=12, pady=10)
        filtros.columnconfigure(1, weight=1)
        filtros.columnconfigure(3, weight=1)
        ttk.Label(filtros, text="Cliente").grid(row=0, column=0, padx=(0, 6))
        self.filtro_cliente_var = tk.StringVar()
        cliente_entry = ttk.Entry(filtros, textvariable=self.filtro_cliente_var)
        cliente_entry.grid(row=0, column=1, sticky="ew", padx=(0, 14))
        cliente_entry.bind("<KeyRelease>", lambda e: self.actualizar_historial())
        ttk.Label(filtros, text="Fecha (AAAA-MM-DD)").grid(row=0, column=2, padx=(0, 6))
        self.filtro_fecha_var = tk.StringVar()
        fecha_entry = ttk.Entry(filtros, textvariable=self.filtro_fecha_var)
        fecha_entry.grid(row=0, column=3, sticky="ew")
        fecha_entry.bind("<KeyRelease>", lambda e: self.actualizar_historial())

        marco = ttk.Frame(win, padding=(12, 0))
        marco.pack(fill="both", expand=True)
        marco.columnconfigure(0, weight=1)
        marco.rowconfigure(0, weight=1)
        cols = ("cliente", "fecha", "total", "moneda")
        self.historial_tree = ttk.Treeview(marco, columns=cols, show="headings", selectmode="browse")
        for col, titulo in zip(cols, ("Cliente", "Fecha", "Total", "Moneda")):
            self.historial_tree.heading(col, text=titulo)
        self.historial_tree.column("cliente", width=340)
        self.historial_tree.column("fecha", width=140, anchor="center")
        self.historial_tree.column("total", width=130, anchor="e")
        self.historial_tree.column("moneda", width=120, anchor="center")
        self.historial_tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(marco, orient="vertical", command=self.historial_tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.historial_tree.configure(yscrollcommand=scroll.set)
        self.historial_tree.bind("<Double-1>", lambda e: self.cargar_desde_historial())

        acciones = ttk.Frame(win, padding=12)
        acciones.pack(fill="x")
        ttk.Button(acciones, text="Cargar para editar", command=self.cargar_desde_historial, style="Primary.TButton").pack(side="left")
        ttk.Button(acciones, text="Exportar a PDF", command=self.exportar_pdf, style="Pdf.TButton").pack(side="left", padx=6)
        ttk.Button(acciones, text="Imprimir", command=self.imprimir_presupuesto, style="Info.TButton").pack(side="left")
        ttk.Button(acciones, text="Importar TXT antiguos", command=self.importar_txts, style="Secondary.TButton").pack(side="left", padx=6)
        ttk.Button(acciones, text="Eliminar presupuesto", command=self.eliminar_presupuesto_historial, style="Danger.TButton").pack(side="left", padx=6)
        ttk.Button(acciones, text="Cerrar", command=win.destroy).pack(side="right")
        self.actualizar_historial()
        cliente_entry.focus_set()

    def actualizar_historial(self):
        if not getattr(self, "ventana_historial", None) or not self.ventana_historial.winfo_exists():
            return
        cliente = self.filtro_cliente_var.get().strip()
        fecha = self.filtro_fecha_var.get().strip()
        for iid in self.historial_tree.get_children():
            self.historial_tree.delete(iid)
        with sqlite3.connect(self.db_path) as db:
            filas = db.execute(
                """SELECT p.id, c.nombre, p.fecha, p.total, p.moneda
                   FROM presupuestos p JOIN clientes c ON c.id=p.cliente_id
                   WHERE c.nombre LIKE ? AND p.fecha LIKE ?
                   ORDER BY p.fecha DESC, p.id DESC""",
                (f"%{cliente}%", f"%{fecha}%")).fetchall()
        for pid, nombre, fecha, total, moneda in filas:
            self.historial_tree.insert("", tk.END, iid=str(pid),
                values=(nombre, fecha, f"{total:.2f}", moneda))

    def id_historial_seleccionado(self):
        sel = self.historial_tree.selection()
        if not sel:
            messagebox.showwarning("Sin selección", "Selecciona un presupuesto.", parent=self.ventana_historial)
            return None
        return int(sel[0])

    def eliminar_presupuesto_historial(self):
        pid = self.id_historial_seleccionado()
        if pid is None:
            return

        datos, _ = self.obtener_presupuesto_db(pid)
        if not datos:
            messagebox.showerror(
                "No encontrado", "Ese presupuesto ya no está en el historial.",
                parent=self.ventana_historial
            )
            self.actualizar_historial()
            return

        cliente, fecha, _, _, ruta_txt = datos
        confirmar = messagebox.askyesno(
            "Confirmar eliminación",
            f"¿Eliminar el presupuesto de {cliente} del {fecha}?\n\n"
            "Se borrarán del historial el presupuesto y sus artículos. "
            "También se eliminará el TXT asociado si ningún otro presupuesto "
            "usa ese mismo archivo. Esta acción no se puede deshacer.",
            parent=self.ventana_historial
        )
        if not confirmar:
            return

        try:
            with sqlite3.connect(self.db_path) as db:
                db.execute(
                    "DELETE FROM presupuesto_items WHERE presupuesto_id = ?",
                    (pid,)
                )
                db.execute("DELETE FROM presupuestos WHERE id = ?", (pid,))
                archivo_compartido = False
                if ruta_txt:
                    archivo_compartido = db.execute(
                        "SELECT 1 FROM presupuestos WHERE ruta_txt = ? LIMIT 1",
                        (ruta_txt,)
                    ).fetchone() is not None
        except sqlite3.Error as error:
            messagebox.showerror(
                "Error al eliminar",
                f"No se pudo eliminar el presupuesto del historial:\n{error}",
                parent=self.ventana_historial
            )
            return

        if self.presupuesto_id_actual == pid:
            self.presupuesto_id_actual = None
        self.actualizar_historial()

        mensaje = "El presupuesto se eliminó del historial."
        if ruta_txt and not archivo_compartido and os.path.isfile(ruta_txt):
            try:
                os.remove(ruta_txt)
                mensaje += " También se eliminó el archivo TXT asociado."
            except OSError as error:
                mensaje += f" No se pudo eliminar el TXT asociado: {error}"
        messagebox.showinfo(
            "Presupuesto eliminado", mensaje, parent=self.ventana_historial
        )
    def obtener_presupuesto_db(self, pid):
        with sqlite3.connect(self.db_path) as db:
            cabecera = db.execute(
                """SELECT c.nombre, p.fecha, p.moneda, p.total, p.ruta_txt
                   FROM presupuestos p JOIN clientes c ON c.id=p.cliente_id WHERE p.id=?""", (pid,)).fetchone()
            articulos = db.execute(
                "SELECT descripcion, cantidad, precio, subtotal FROM presupuesto_items WHERE presupuesto_id=? ORDER BY id", (pid,)).fetchall()
        return cabecera, articulos

    def cargar_desde_historial(self):
        pid = self.id_historial_seleccionado()
        if pid is None:
            return
        datos, articulos = self.obtener_presupuesto_db(pid)
        if not datos:
            return
        cliente, fecha, moneda, _, _ = datos
        self.cliente_entry.delete(0, tk.END)
        self.cliente_entry.insert(0, cliente)
        self.fecha_var.set(fecha)
        self.moneda_var.set(moneda)
        self.items = [(d, int(c), float(p), float(s)) for d, c, p, s in articulos]
        self.presupuesto_id_actual = pid
        self.editing_index = None
        self.edit_button.config(state="disabled")
        self.add_button.config(state="normal")
        self.update_tree()
        self.clear_fields()
        self.ventana_historial.destroy()
        self.root.lift()

    def parsear_txt(self, lineas):
        cliente = fecha = moneda = ""
        items = []
        leyendo = False
        for raw in lineas:
            linea = raw.strip()
            if linea.startswith("Cliente:"):
                cliente = linea.split(":", 1)[1].strip()
            elif linea.startswith("Fecha:"):
                fecha = linea.split(":", 1)[1].strip()
            elif linea.startswith("Moneda:"):
                moneda = linea.split(":", 1)[1].strip()
            elif linea.startswith("Descripción"):
                leyendo = True
            elif leyendo and linea:
                partes = linea.split("\t")
                if len(partes) != 4 or partes[0].startswith("Total general:"):
                    continue
                cantidad = int(partes[1].strip())
                precio = self.parse_number(partes[2])
                items.append((partes[0].strip(), cantidad, precio, cantidad * precio))
        return cliente, fecha, moneda, items

    def importar_txts(self):
        rutas = filedialog.askopenfilenames(parent=self.ventana_historial,
            title="Selecciona presupuestos TXT antiguos",
            filetypes=[("Archivos de texto", "*.txt")])
        if not rutas:
            return
        importados, errores = 0, []
        for ruta in rutas:
            try:
                with open(ruta, "r", encoding="utf-8-sig") as archivo:
                    cliente, fecha, moneda, items = self.parsear_txt(archivo.readlines())
                if not items:
                    errores.append(os.path.basename(ruta) + " (sin artículos)")
                    continue
                cliente = cliente or os.path.splitext(os.path.basename(ruta))[0]
                fecha = fecha or datetime.now().strftime("%Y-%m-%d")
                moneda = moneda or "Euros"
                total = sum(item[3] for item in items)
                with sqlite3.connect(self.db_path) as db:
                    db.execute("INSERT OR IGNORE INTO clientes(nombre) VALUES (?)", (cliente,))
                    cid = db.execute("SELECT id FROM clientes WHERE nombre=? COLLATE NOCASE", (cliente,)).fetchone()[0]
                    cur = db.execute("INSERT INTO presupuestos(cliente_id, fecha, moneda, total, ruta_txt, creado) VALUES (?, ?, ?, ?, ?, ?)",
                        (cid, fecha, moneda, total, ruta, datetime.now().isoformat(timespec="seconds")))
                    pid = cur.lastrowid
                    db.executemany("INSERT INTO presupuesto_items(presupuesto_id, descripcion, cantidad, precio, subtotal) VALUES (?, ?, ?, ?, ?)",
                        [(pid, d, c, p, sub) for d, c, p, sub in items])
                importados += 1
            except (OSError, ValueError) as error:
                errores.append(os.path.basename(ruta) + f" ({error})")
        self.actualizar_historial()
        msg = f"Se importaron {importados} presupuesto(s)."
        if errores:
            msg += "\nAlgunos archivos no se importaron: " + ", ".join(errores[:5])
        messagebox.showinfo("Importación", msg, parent=self.ventana_historial)

    def obtener_datos_pdf(self, pid):
        cabecera, articulos = self.obtener_presupuesto_db(pid)
        if not cabecera:
            return None
        cliente, fecha, moneda, total, _ = cabecera
        return {
            "cliente": cliente,
            "fecha": fecha,
            "moneda": moneda,
            "total": total,
            "articulos": articulos,
        }

    @staticmethod
    def escapar_texto_pdf(texto):
        raw = str(texto).encode("cp1252", errors="replace")
        return "".join(
            f"\\{byte:03o}" if byte < 32 or byte > 126 else
            ("\\" + chr(byte) if byte in (40, 41, 92) else chr(byte))
            for byte in raw
        )

    @classmethod
    def texto_pdf(cls, texto, x, y, size=9, font="F1"):
        literal = cls.escapar_texto_pdf(texto)
        return f"0 g BT /{font} {size} Tf 1 0 0 1 {x:.2f} {y:.2f} Tm ({literal}) Tj ET"

    @staticmethod
    def crear_pdf(ruta, datos):
        ancho_pagina = 595
        margen = 36
        anchos = [28, 220, 62, 100, 100]
        alto_encabezado = 24
        x_inicial = margen
        y_tabla = 676
        y_minimo = 62
        moneda = datos["moneda"]
        paginas_contenido = []
        comandos = []
        pagina_numero = 0

        def iniciar_pagina(es_primera):
            nonlocal comandos, pagina_numero
            if comandos:
                paginas_contenido.append("\n".join(comandos).encode("ascii"))
            pagina_numero += 1
            comandos = []
            if es_primera:
                comandos.append(PresupuestoApp.texto_pdf("PRESUPUESTO", margen, 792, 18, "F2"))
                comandos.append(PresupuestoApp.texto_pdf(f"Cliente: {datos['cliente']}", margen, 758, 10))
                comandos.append(PresupuestoApp.texto_pdf(f"Fecha: {datos['fecha']}", margen, 741, 10))
                comandos.append(PresupuestoApp.texto_pdf(f"Moneda: {moneda}", margen, 724, 10))
            else:
                comandos.append(PresupuestoApp.texto_pdf("PRESUPUESTO — continuación", margen, 792, 12, "F2"))
            dibujar_encabezado()

        def dibujar_encabezado():
            y = y_tabla - alto_encabezado
            comandos.append(f"0.91 0.93 0.96 rg {x_inicial} {y} 510 {alto_encabezado} re f")
            comandos.append("0.35 G 0.6 w")
            comandos.append(f"{x_inicial} {y} 510 {alto_encabezado} re S")
            titulos = ["N.º", "Descripción", "Cantidad", "Precio unitario", "Subtotal"]
            x = x_inicial
            for i, (titulo, ancho) in enumerate(zip(titulos, anchos)):
                if i:
                    comandos.append(f"{x} {y} m {x} {y + alto_encabezado} l S")
                texto_x = x + 5
                comandos.append(PresupuestoApp.texto_pdf(titulo, texto_x, y + 8, 8, "F2"))
                x += ancho
            comandos.append(f"{x_inicial + sum(anchos)} {y} m {x_inicial + sum(anchos)} {y + alto_encabezado} l S")

        iniciar_pagina(True)
        y_actual = y_tabla - alto_encabezado

        for numero, (descripcion, cantidad, precio, subtotal) in enumerate(datos["articulos"], start=1):
            # Ajuste aproximado para Helvetica 9 pt en una columna de 220 pt.
            lineas_desc = textwrap.wrap(str(descripcion), width=43) or [""]
            alto_fila = max(24, len(lineas_desc) * 12 + 8)
            if y_actual - alto_fila < y_minimo:
                iniciar_pagina(False)
                y_actual = y_tabla - alto_encabezado

            y_fila = y_actual - alto_fila
            if numero % 2 == 0:
                comandos.append(f"0.98 0.98 0.98 rg {x_inicial} {y_fila} 510 {alto_fila} re f")
            comandos.append("0.72 G 0.45 w")
            comandos.append(f"{x_inicial} {y_fila} 510 {alto_fila} re S")

            x = x_inicial
            for ancho in anchos[:-1]:
                x += ancho
                comandos.append(f"{x} {y_fila} m {x} {y_actual} l S")

            valores = [
                str(numero),
                None,
                str(cantidad),
                f"{precio:.2f} {moneda}",
                f"{subtotal:.2f} {moneda}",
            ]
            x = x_inicial
            for col, (valor, ancho) in enumerate(zip(valores, anchos)):
                if col == 1:
                    for linea_num, linea in enumerate(lineas_desc):
                        comandos.append(PresupuestoApp.texto_pdf(
                            linea, x + 5, y_actual - 14 - linea_num * 12, 9
                        ))
                else:
                    texto = valor
                    estimado = len(texto) * 4.6
                    tx = x + max(4, ancho - estimado - 5) if col > 1 else x + 8
                    ty = y_fila + (alto_fila - 9) / 2 + 2
                    comandos.append(PresupuestoApp.texto_pdf(texto, tx, ty, 9))
                x += ancho
            y_actual = y_fila

        total_texto = f"TOTAL GENERAL: {datos['total']:.2f} {moneda}"
        if y_actual - 42 < y_minimo:
            iniciar_pagina(False)
            y_actual = y_tabla - alto_encabezado
        y_total = y_actual - 38
        comandos.append(f"0.91 0.93 0.96 rg 330 {y_total - 8} 216 30 re f")
        comandos.append("0.35 G 0.6 w 330 " + str(y_total - 8) + " 216 30 re S")
        comandos.append(PresupuestoApp.texto_pdf(total_texto, 338, y_total + 3, 10, "F2"))
        paginas_contenido.append("\n".join(comandos).encode("ascii"))

        # Construcción del PDF con una página por bloque de tabla.
        objetos = {
            1: b"<< /Type /Catalog /Pages 2 0 R >>",
            3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            4: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        }
        ids_paginas = [5 + i * 2 for i in range(len(paginas_contenido))]
        kids = " ".join(f"{pid} 0 R" for pid in ids_paginas)
        objetos[2] = f"<< /Type /Pages /Kids [{kids}] /Count {len(ids_paginas)} >>".encode("ascii")
        for i, contenido in enumerate(paginas_contenido):
            pid = ids_paginas[i]
            cid = pid + 1
            objetos[pid] = (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {ancho_pagina} 842] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {cid} 0 R >>"
            ).encode("ascii")
            objetos[cid] = (
                f"<< /Length {len(contenido)} >>\nstream\n".encode("ascii")
                + contenido + b"\nendstream"
            )

        pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0] * (max(objetos) + 1)
        for oid in range(1, max(objetos) + 1):
            offsets[oid] = len(pdf)
            pdf.extend(f"{oid} 0 obj\n".encode("ascii"))
            pdf.extend(objetos[oid] + b"\nendobj\n")
        xref = len(pdf)
        pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
        for off in offsets[1:]:
            pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
        pdf.extend((f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
                    f"startxref\n{xref}\n%%EOF").encode("ascii"))
        with open(ruta, "wb") as archivo:
            archivo.write(pdf)
    def exportar_pdf(self):
        pid = self.id_historial_seleccionado()
        if pid is None:
            return
        datos, _ = self.obtener_presupuesto_db(pid)
        cliente, fecha = datos[0], datos[1]
        ruta = filedialog.asksaveasfilename(parent=self.ventana_historial,
            defaultextension=".pdf", initialfile=f"{cliente}_presupuesto_{fecha}.pdf",
            filetypes=[("Documento PDF", "*.pdf")])
        if not ruta:
            return
        try:
            self.crear_pdf(ruta, self.obtener_datos_pdf(pid))
            messagebox.showinfo("PDF creado", f"Se guardó el PDF en:\n{ruta}", parent=self.ventana_historial)
        except OSError as error:
            messagebox.showerror("Error al crear PDF", str(error), parent=self.ventana_historial)

    def imprimir_presupuesto(self):
        pid = self.id_historial_seleccionado()
        if pid is None:
            return
        try:
            datos, _ = self.obtener_presupuesto_db(pid)
            ruta = os.path.join(tempfile.gettempdir(), f"presupuesto_{pid}_{datos[1]}.pdf")
            self.crear_pdf(ruta, self.obtener_datos_pdf(pid))
            if hasattr(os, "startfile"):
                os.startfile(ruta, "print")
            else:
                messagebox.showinfo("Imprimir", f"Abre este archivo para imprimirlo:\n{ruta}", parent=self.ventana_historial)
        except OSError as error:
            messagebox.showerror("No se pudo imprimir", str(error), parent=self.ventana_historial)
    # ---------- Administración visual del catálogo ----------

    def abrir_catalogo(self):
        if self.ventana_catalogo and self.ventana_catalogo.winfo_exists():
            self.ventana_catalogo.lift()
            self.ventana_catalogo.focus_force()
            self.actualizar_tabla_catalogo()
            return

        ventana = tk.Toplevel(self.root)
        ventana.title("Administrar artículos")
        ventana.geometry("650x430")
        ventana.transient(self.root)
        self.ventana_catalogo = ventana

        tk.Label(ventana, text="Buscar por nombre:").pack(
            anchor="w", padx=10, pady=(10, 2)
        )

        self.busqueda_catalogo_var = tk.StringVar()
        self.busqueda_catalogo_entry = tk.Entry(
            ventana,
            textvariable=self.busqueda_catalogo_var
        )
        self.busqueda_catalogo_entry.pack(
            fill="x", padx=10, pady=(0, 8)
        )
        self.busqueda_catalogo_entry.bind(
            "<KeyRelease>",
            lambda event: self.actualizar_tabla_catalogo()
        )

        marco_tabla = tk.Frame(ventana)
        marco_tabla.pack(fill="both", expand=True, padx=10, pady=5)

        columnas = ("descripcion", "precio")
        self.catalogo_tree = ttk.Treeview(
            marco_tabla,
            columns=columnas,
            show="headings",
            selectmode="browse"
        )
        self.catalogo_tree.heading(
            "descripcion",
            text="Descripción",
            command=lambda: self.ordenar_catalogo("descripcion")
        )
        self.catalogo_tree.heading(
            "precio",
            text="Precio unitario",
            command=lambda: self.ordenar_catalogo("precio")
        )
        self.catalogo_tree.column("descripcion", width=430)
        self.catalogo_tree.column(
            "precio",
            width=150,
            anchor="e"
        )

        barra = ttk.Scrollbar(
            marco_tabla,
            orient="vertical",
            command=self.catalogo_tree.yview
        )
        self.catalogo_tree.configure(yscrollcommand=barra.set)
        self.catalogo_tree.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")

        self.catalogo_tree.bind(
            "<Double-1>",
            lambda event: self.editar_articulo_catalogo()
        )

        botones = ttk.Frame(ventana)
        botones.pack(fill="x", padx=10, pady=10)

        ttk.Button(botones, text="Editar seleccionado", command=self.editar_articulo_catalogo, style="Primary.TButton").pack(side="left", padx=(0, 5))

        ttk.Button(botones, text="Eliminar seleccionado", command=self.eliminar_articulo_catalogo, style="Danger.TButton").pack(side="left", padx=5)

        ttk.Button(botones, text="Cerrar", command=ventana.destroy, style="Secondary.TButton").pack(side="right")

        self.orden_catalogo = "descripcion"
        self.ascendente_catalogo = True
        self.actualizar_tabla_catalogo()
        self.busqueda_catalogo_entry.focus_set()

    def actualizar_tabla_catalogo(self):
        if not self.ventana_catalogo or not self.ventana_catalogo.winfo_exists():
            return

        for item_id in self.catalogo_tree.get_children():
            self.catalogo_tree.delete(item_id)

        consulta = self.busqueda_catalogo_var.get().strip().casefold()

        indices = list(range(len(self.catalogo)))
        if self.orden_catalogo == "descripcion":
            indices.sort(
                key=lambda i: self.catalogo[i]["descripcion"].casefold(),
                reverse=not self.ascendente_catalogo
            )
        else:
            indices.sort(
                key=lambda i: self.catalogo[i]["precio"],
                reverse=not self.ascendente_catalogo
            )

        for indice in indices:
            articulo = self.catalogo[indice]
            descripcion = articulo["descripcion"]

            if consulta and consulta not in descripcion.casefold():
                continue

            self.catalogo_tree.insert(
                "",
                tk.END,
                iid=str(indice),
                values=(descripcion, f'{articulo["precio"]:.2f}')
            )

    def ordenar_catalogo(self, columna):
        if self.orden_catalogo == columna:
            self.ascendente_catalogo = not self.ascendente_catalogo
        else:
            self.orden_catalogo = columna
            self.ascendente_catalogo = True

        self.actualizar_tabla_catalogo()

    def editar_articulo_catalogo(self):
        seleccion = self.catalogo_tree.selection()
        if not seleccion:
            messagebox.showwarning(
                "Sin selección",
                "Selecciona un artículo del catálogo para editar.",
                parent=self.ventana_catalogo
            )
            return

        indice = int(seleccion[0])
        articulo = self.catalogo[indice]

        nueva_descripcion = simpledialog.askstring(
            "Editar artículo",
            "Descripción:",
            initialvalue=articulo["descripcion"],
            parent=self.ventana_catalogo
        )
        if nueva_descripcion is None:
            return

        nueva_descripcion = nueva_descripcion.strip()
        if not nueva_descripcion:
            messagebox.showwarning(
                "Descripción vacía",
                "La descripción no puede quedar vacía.",
                parent=self.ventana_catalogo
            )
            return

        precio_texto = simpledialog.askstring(
            "Editar artículo",
            "Precio unitario:",
            initialvalue=str(articulo["precio"]),
            parent=self.ventana_catalogo
        )
        if precio_texto is None:
            return

        try:
            nuevo_precio = self.parse_number(precio_texto)
            if nuevo_precio < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Precio inválido",
                "Introduce un número igual o mayor que cero.",
                parent=self.ventana_catalogo
            )
            return

        # Se modifica la entrada existente del catálogo.
        # No se agrega un registro nuevo.
        descripcion_anterior = articulo["descripcion"]
        articulo["descripcion"] = nueva_descripcion
        articulo["precio"] = nuevo_precio
        self.guardar_catalogo()
        self.actualizar_tabla_catalogo()

        # Actualiza también las líneas existentes del presupuesto
        # que usaban la descripción anterior.
        for i, (descripcion, cantidad, precio, subtotal) in enumerate(self.items):
            if descripcion == descripcion_anterior:
                nuevo_subtotal = cantidad * nuevo_precio
                self.items[i] = (
                    nueva_descripcion,
                    cantidad,
                    nuevo_precio,
                    nuevo_subtotal
                )

        self.update_tree()

    def eliminar_articulo_catalogo(self):
        seleccion = self.catalogo_tree.selection()
        if not seleccion:
            messagebox.showwarning(
                "Sin selección",
                "Selecciona un artículo del catálogo para eliminar.",
                parent=self.ventana_catalogo
            )
            return

        indice = int(seleccion[0])
        descripcion = self.catalogo[indice]["descripcion"]

        confirmar = messagebox.askyesno(
            "Confirmar eliminación",
            f"¿Eliminar «{descripcion}» del catálogo?\n"
            "Esta acción no elimina líneas que ya estén en presupuestos.",
            parent=self.ventana_catalogo
        )
        if not confirmar:
            return

        self.catalogo.pop(indice)
        self.guardar_catalogo()
        self.actualizar_tabla_catalogo()

    # ---------- Búsqueda de artículos ----------

    @staticmethod
    def puntuar_articulo(consulta, descripcion):
        consulta = consulta.strip().casefold()
        descripcion = descripcion.strip().casefold()

        if not consulta:
            return 0.0
        if consulta == descripcion:
            return 1.0
        if consulta in descripcion:
            return 0.95

        palabras_consulta = consulta.split()
        palabras_descripcion = descripcion.split()
        puntuaciones = []

        for palabra in palabras_consulta:
            mejor = max(
                (
                    SequenceMatcher(
                        None, palabra, palabra_articulo
                    ).ratio()
                    for palabra_articulo in palabras_descripcion
                ),
                default=0.0
            )
            puntuaciones.append(mejor)

        return sum(puntuaciones) / len(puntuaciones) if puntuaciones else 0.0

    def programar_busqueda(self, event=None):
        if event and event.keysym in {
            "Up", "Down", "Left", "Right", "Return",
            "Escape", "Tab", "Shift_L", "Shift_R",
            "Control_L", "Control_R", "Alt_L", "Alt_R"
        }:
            return

        if self.after_busqueda_id is not None:
            self.root.after_cancel(self.after_busqueda_id)

        self.after_busqueda_id = self.root.after(
            180,
            self.buscar_articulos
        )

    def buscar_articulos(self):
        self.after_busqueda_id = None
        consulta = self.desc_entry.get().strip()

        if len(consulta) < 2:
            self.resultados_busqueda = []
            self.ocultar_sugerencias()
            return

        coincidencias = []

        for articulo in self.catalogo:
            puntuacion = self.puntuar_articulo(
                consulta,
                articulo["descripcion"]
            )
            if puntuacion >= PUNTUACION_MINIMA:
                coincidencias.append((puntuacion, articulo))

        coincidencias.sort(
            key=lambda resultado: (
                -resultado[0],
                resultado[1]["descripcion"].casefold()
            )
        )
        self.resultados_busqueda = [
            articulo for _, articulo in coincidencias
        ]

        if not self.resultados_busqueda:
            self.ocultar_sugerencias()
            return

        self.lista_sugerencias.delete(0, tk.END)
        for articulo in self.resultados_busqueda:
            self.lista_sugerencias.insert(
                tk.END,
                f'{articulo["descripcion"]} — {articulo["precio"]:.2f}'
            )

        self.indice_sugerencia = -1
        self.mostrar_sugerencias()

    def mostrar_sugerencias(self):
        if not self.resultados_busqueda:
            return

        x = self.desc_entry.winfo_rootx()
        y = self.desc_entry.winfo_rooty() + self.desc_entry.winfo_height()
        ancho = max(self.desc_entry.winfo_width(), 280)
        alto = min(len(self.resultados_busqueda), 7) * 22 + 4

        self.ventana_sugerencias.geometry(
            f"{ancho}x{alto}+{x}+{y}"
        )
        self.ventana_sugerencias.deiconify()
        self.ventana_sugerencias.lift()
        self.desc_entry.focus_set()

    def reubicar_sugerencias(self, event=None):
        if self.ventana_sugerencias.state() != "withdrawn":
            self.mostrar_sugerencias()

    def ocultar_sugerencias(self, event=None):
        if self.after_busqueda_id is not None:
            self.root.after_cancel(self.after_busqueda_id)
            self.after_busqueda_id = None

        self.ventana_sugerencias.withdraw()
        self.indice_sugerencia = -1

        if event and event.keysym == "Escape":
            return "break"

    def siguiente_sugerencia(self, event=None):
        if not self.resultados_busqueda:
            return

        self.indice_sugerencia = (
            self.indice_sugerencia + 1
        ) % len(self.resultados_busqueda)

        self.lista_sugerencias.selection_clear(0, tk.END)
        self.lista_sugerencias.selection_set(self.indice_sugerencia)
        self.lista_sugerencias.activate(self.indice_sugerencia)
        self.lista_sugerencias.see(self.indice_sugerencia)
        return "break"

    def anterior_sugerencia(self, event=None):
        if not self.resultados_busqueda:
            return

        self.indice_sugerencia = (
            self.indice_sugerencia - 1
        ) % len(self.resultados_busqueda)

        self.lista_sugerencias.selection_clear(0, tk.END)
        self.lista_sugerencias.selection_set(self.indice_sugerencia)
        self.lista_sugerencias.activate(self.indice_sugerencia)
        self.lista_sugerencias.see(self.indice_sugerencia)
        return "break"

    def aceptar_sugerencia(self, event=None):
        if not self.resultados_busqueda:
            return

        indice = self.indice_sugerencia
        if indice < 0:
            indice = 0

        self.aplicar_articulo(self.resultados_busqueda[indice])
        return "break"

    def seleccionar_con_raton(self, event=None):
        seleccion = self.lista_sugerencias.curselection()
        if seleccion:
            indice = seleccion[0]
            if indice < len(self.resultados_busqueda):
                self.aplicar_articulo(
                    self.resultados_busqueda[indice]
                )

    def aplicar_articulo(self, articulo):
        self.desc_entry.delete(0, tk.END)
        self.desc_entry.insert(0, articulo["descripcion"])
        self.pu_entry.delete(0, tk.END)
        self.pu_entry.insert(0, f'{articulo["precio"]:.2f}')
        self.ocultar_sugerencias()
        self.cant_entry.focus_set()

    def buscar_coincidencia_exacta(self, descripcion):
        buscada = descripcion.strip().casefold()
        for articulo in self.catalogo:
            if articulo["descripcion"].strip().casefold() == buscada:
                return articulo
        return None

    def guardar_articulo_catalogo(self, descripcion, precio):
        self.catalogo.append({
            "descripcion": descripcion,
            "precio": precio
        })
        self.guardar_catalogo()

    # ---------- Presupuesto ----------

    @staticmethod
    def parse_number(value):
        return float(value.strip().replace(",", "."))

    def clear_fields(self):
        self.desc_entry.delete(0, tk.END)
        self.cant_entry.delete(0, tk.END)
        self.pu_entry.delete(0, tk.END)
        self.resultados_busqueda = []
        self.ocultar_sugerencias()

    def add_item(self):
        descripcion = self.desc_entry.get().strip()
        cantidad_texto = self.cant_entry.get().strip()
        precio_texto = self.pu_entry.get().strip()

        if not descripcion or not cantidad_texto or not precio_texto:
            messagebox.showwarning(
                "Datos incompletos",
                "Completa la descripción, la cantidad y el precio unitario."
            )
            return

        try:
            cantidad = int(cantidad_texto)
            precio = self.parse_number(precio_texto)
            if cantidad <= 0 or precio < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Dato inválido",
                "La cantidad debe ser un entero positivo y el precio "
                "debe ser un número igual o mayor que cero."
            )
            return

        articulo = self.buscar_coincidencia_exacta(descripcion)
        if articulo:
            articulo["precio"] = precio
            self.guardar_catalogo()
        elif messagebox.askyesno(
            "Artículo nuevo",
            f"«{descripcion}» no está en el catálogo.\n"
            "¿Quieres guardarlo para futuros presupuestos?"
        ):
            self.guardar_articulo_catalogo(descripcion, precio)

        subtotal = cantidad * precio
        self.items.append((descripcion, cantidad, precio, subtotal))
        self.update_tree()
        self.clear_fields()

    def update_tree(self):
        for item_id in self.tree.get_children():
            self.tree.delete(item_id)

        total = 0
        moneda = self.moneda_var.get()

        for descripcion, cantidad, precio, subtotal in self.items:
            total += subtotal
            self.tree.insert(
                "",
                tk.END,
                values=(
                    descripcion,
                    cantidad,
                    f"{precio:.2f} {moneda}",
                    f"{subtotal:.2f} {moneda}"
                )
            )

        self.total_var.set(f"{total:.2f} {moneda}")

    def on_select(self, event=None):
        seleccion = self.tree.selection()
        if not seleccion:
            return

        indice = self.tree.get_children().index(seleccion[0])
        descripcion, cantidad, precio, _ = self.items[indice]

        self.desc_entry.delete(0, tk.END)
        self.desc_entry.insert(0, descripcion)

        self.cant_entry.delete(0, tk.END)
        self.cant_entry.insert(0, str(cantidad))

        self.pu_entry.delete(0, tk.END)
        self.pu_entry.insert(0, str(precio))

    def edit_item(self, event=None):
        seleccion = self.tree.selection()
        if not seleccion:
            return

        self.editing_index = self.tree.get_children().index(seleccion[0])
        self.editing_original_description = self.items[self.editing_index][0]
        self.add_button.config(state="disabled")
        self.edit_button.config(state="normal")
        self.desc_entry.focus_set()

    def save_edit(self):
        if self.editing_index is None:
            return

        descripcion_escrita = self.desc_entry.get().strip()
        cantidad_texto = self.cant_entry.get().strip()
        precio_texto = self.pu_entry.get().strip()

        if not descripcion_escrita or not cantidad_texto or not precio_texto:
            messagebox.showwarning(
                "Datos incompletos",
                "Completa la descripción, la cantidad y el precio unitario."
            )
            return

        try:
            cantidad = int(cantidad_texto)
            precio_escrito = self.parse_number(precio_texto)
            if cantidad <= 0 or precio_escrito < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Dato inválido",
                "La cantidad debe ser un entero positivo y el precio "
                "debe ser un número igual o mayor que cero."
            )
            return

        descripcion_original = self.editing_original_description
        descripcion = descripcion_escrita
        precio = precio_escrito

        # Cambiar la descripción reemplaza el artículo de esta línea.
        if descripcion_escrita.casefold() != descripcion_original.casefold():
            articulo = self.buscar_coincidencia_exacta(descripcion_escrita)

            if articulo:
                # Artículo ya existente: usa su descripción y precio del catálogo.
                descripcion = articulo["descripcion"]
                precio = float(articulo["precio"])
            else:
                crear = messagebox.askyesno(
                    "Artículo no encontrado",
                    f"«{descripcion_escrita}» no existe en el catálogo.\n"
                    "¿Quieres crear un artículo nuevo con esta descripción "
                    "y el precio indicado?"
                )
                if not crear:
                    # La línea original no cambia; el usuario puede elegir otro artículo.
                    return

                self.guardar_articulo_catalogo(descripcion_escrita, precio_escrito)
                descripcion = descripcion_escrita
                precio = precio_escrito

        subtotal = cantidad * precio
        indice = self.editing_index
        self.items[indice] = (descripcion, cantidad, precio, subtotal)

        self.editing_index = None
        self.editing_original_description = None
        self.edit_button.config(state="disabled")
        self.add_button.config(state="normal")
        self.update_tree()
        self.clear_fields()
    def eliminar_con_tecla(self, event=None):
        self.delete_item()
        return "break"

    def delete_item(self):
        seleccion = self.tree.selection()
        if not seleccion:
            messagebox.showwarning(
                "Sin selección",
                "Selecciona uno o varios artículos para eliminarlos."
            )
            return

        indices = sorted(
            (self.tree.get_children().index(item_id) for item_id in seleccion),
            reverse=True
        )
        descripciones = [self.items[indice][0] for indice in reversed(indices)]
        cantidad = len(indices)
        resumen = "\n".join(f"• {nombre}" for nombre in descripciones[:5])
        if cantidad > 5:
            resumen += f"\n• y {cantidad - 5} artículo(s) más"

        confirmar = messagebox.askyesno(
            "Confirmar eliminación",
            f"¿Eliminar {cantidad} artículo(s) del presupuesto?\n\n{resumen}\n\n"
            "Esta acción no se puede deshacer."
        )
        if not confirmar:
            return

        for indice in indices:
            self.items.pop(indice)

        self.editing_index = None
        self.editing_original_description = None
        self.edit_button.config(state="disabled")
        self.add_button.config(state="normal")
        self.update_tree()
        self.clear_fields()
    def texto_presupuesto_actual(self):
        cliente = self.cliente_entry.get().strip()
        fecha = self.fecha_var.get()
        moneda = self.moneda_var.get()
        total = sum(item[3] for item in self.items)
        texto = (
            f"Cliente: {cliente}\n"
            f"Fecha: {fecha}\n"
            f"Moneda: {moneda}\n\n"
            "Descripción\tCantidad\tPrecio unitario\tSubtotal\n"
        )
        for descripcion, cantidad, precio, subtotal in self.items:
            texto += f"{descripcion}\t{cantidad}\t{precio:.2f}\t{subtotal:.2f} {moneda}\n"
        return texto + f"\nTotal general: {total:.2f} {moneda}\n"

    @staticmethod
    def nombre_archivo_seguro(texto):
        for caracter in '<>:/\\|?*"':
            texto = texto.replace(caracter, "_")
        return texto.strip().strip(".") or "cliente"

    def guardar_txt_antes_de_salida(self):
        cliente = self.cliente_entry.get().strip()
        if not cliente:
            messagebox.showwarning("Falta el cliente", "Escribe el nombre del cliente antes de continuar.")
            self.cliente_entry.focus_set()
            return None
        if not self.items:
            messagebox.showwarning("Presupuesto vacío", "Agrega al menos un artículo antes de continuar.")
            return None

        fecha = self.fecha_var.get()
        nombre = f"{self.nombre_archivo_seguro(cliente)}_presupuesto_{fecha}.txt"
        ruta = filedialog.asksaveasfilename(
            parent=self.root,
            title="Guardar copia TXT antes de continuar",
            defaultextension=".txt",
            initialfile=nombre,
            filetypes=[("Presupuesto de texto", "*.txt")]
        )
        if not ruta:
            return None

        try:
            with open(ruta, "w", encoding="utf-8") as archivo:
                archivo.write(self.texto_presupuesto_actual())
        except OSError as error:
            messagebox.showerror(
                "No se pudo guardar la copia",
                f"El proceso se canceló porque no se pudo guardar el TXT:\n{error}"
            )
            return None

        try:
            self.guardar_presupuesto_en_db(ruta)
        except sqlite3.Error as error:
            messagebox.showwarning(
                "Copia TXT guardada",
                "El TXT quedó guardado, pero no se pudo actualizar el historial "
                f"de clientes:\n{error}"
            )
        return ruta

    def datos_pdf_actual(self):
        return {
            "cliente": self.cliente_entry.get().strip(),
            "fecha": self.fecha_var.get(),
            "moneda": self.moneda_var.get(),
            "total": sum(item[3] for item in self.items),
            "articulos": list(self.items),
        }

    def exportar_pdf_actual(self):
        # El presupuesto sigue siendo TXT; se guarda antes de crear el PDF.
        ruta_txt = self.guardar_txt_antes_de_salida()
        if not ruta_txt:
            return

        datos = self.datos_pdf_actual()
        nombre = f"{self.nombre_archivo_seguro(datos['cliente'])}_presupuesto_{datos['fecha']}.pdf"
        ruta_pdf = filedialog.asksaveasfilename(
            parent=self.root,
            title="Guardar copia PDF",
            defaultextension=".pdf",
            initialfile=nombre,
            filetypes=[("Documento PDF", "*.pdf")]
        )
        if not ruta_pdf:
            return

        try:
            self.crear_pdf(ruta_pdf, datos)
            messagebox.showinfo(
                "PDF exportado",
                f"Se guardó el TXT de respaldo en:\n{ruta_txt}\n\nY el PDF en:\n{ruta_pdf}"
            )
        except OSError as error:
            messagebox.showerror("Error al exportar PDF", str(error))

    def imprimir_presupuesto_actual(self):
        # Solo imprime después de que el usuario haya elegido y guardado el TXT.
        ruta_txt = self.guardar_txt_antes_de_salida()
        if not ruta_txt:
            return

        nombre = f"presupuesto_impresion_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        ruta_pdf = os.path.join(tempfile.gettempdir(), nombre)
        try:
            self.crear_pdf(ruta_pdf, self.datos_pdf_actual())
            if hasattr(os, "startfile"):
                os.startfile(ruta_pdf, "print")
                messagebox.showinfo(
                    "Presupuesto enviado a imprimir",
                    f"El TXT de respaldo se guardó en:\n{ruta_txt}\n\n"
                    "El PDF se envió a la aplicación de impresión predeterminada."
                )
            else:
                messagebox.showinfo(
                    "Copia guardada",
                    f"El TXT se guardó en:\n{ruta_txt}\n\nAbre este PDF para imprimirlo:\n{ruta_pdf}"
                )
        except OSError as error:
            messagebox.showerror(
                "No se pudo imprimir",
                f"El TXT de respaldo se guardó en:\n{ruta_txt}\n\n{error}"
            )
    def save_presupuesto(self):
        cliente = self.cliente_entry.get().strip()
        fecha = self.fecha_var.get()
        moneda = self.moneda_var.get()
        total = sum(item[3] for item in self.items)

        texto = (
            f"Cliente: {cliente}\n"
            f"Fecha: {fecha}\n"
            f"Moneda: {moneda}\n\n"
            "Descripción\tCantidad\tPrecio unitario\tSubtotal\n"
        )

        for descripcion, cantidad, precio, subtotal in self.items:
            texto += (
                f"{descripcion}\t{cantidad}\t{precio:.2f}\t"
                f"{subtotal:.2f} {moneda}\n"
            )

        texto += f"\nTotal general: {total:.2f} {moneda}\n"

        nombre = f"{cliente or 'cliente'}_presupuesto_{fecha}.txt"
        ruta = filedialog.asksaveasfilename(
            defaultextension=".txt",
            initialfile=nombre,
            filetypes=[("Archivos de texto", "*.txt")]
        )
        if not ruta:
            return

        try:
            with open(ruta, "w", encoding="utf-8") as archivo:
                archivo.write(texto)
            self.guardar_presupuesto_en_db(ruta)
            messagebox.showinfo(
                "Presupuesto guardado",
                f"Presupuesto guardado en:\n{ruta}"
            )
        except (OSError, sqlite3.Error) as error:
            messagebox.showerror(
                "Error al guardar",
                f"No se pudo guardar el archivo o registrar el historial:\n{error}"
            )

    def load_presupuesto(self):
        ruta = filedialog.askopenfilename(
            filetypes=[("Archivos de texto", "*.txt")]
        )
        if not ruta:
            return

        try:
            with open(ruta, "r", encoding="utf-8-sig") as archivo:
                lineas = archivo.readlines()

            nuevos_items = []
            leyendo_items = False

            for linea_original in lineas:
                linea = linea_original.strip()

                if linea.startswith("Cliente:"):
                    cliente = linea.split(":", 1)[1].strip()
                    self.cliente_entry.delete(0, tk.END)
                    self.cliente_entry.insert(0, cliente)
                elif linea.startswith("Fecha:"):
                    self.fecha_var.set(
                        linea.split(":", 1)[1].strip()
                    )
                elif linea.startswith("Moneda:"):
                    self.moneda_var.set(
                        linea.split(":", 1)[1].strip()
                    )
                elif linea.startswith("Descripción"):
                    leyendo_items = True
                elif leyendo_items and linea:
                    partes = linea.split("\t")
                    if len(partes) != 4:
                        continue

                    descripcion = partes[0].strip()
                    if descripcion.startswith("Total general:"):
                        continue

                    cantidad = int(partes[1].strip())
                    precio = self.parse_number(partes[2])
                    subtotal = cantidad * precio
                    nuevos_items.append(
                        (descripcion, cantidad, precio, subtotal)
                    )

            self.items = nuevos_items
            self.presupuesto_id_actual = None
            self.editing_index = None
            self.edit_button.config(state="disabled")
            self.add_button.config(state="normal")
            self.update_tree()
            self.clear_fields()

        except (OSError, ValueError) as error:
            messagebox.showerror(
                "Error al cargar",
                f"No se pudo leer el presupuesto:\n{error}"
            )


if __name__ == "__main__":
    root = tk.Tk()
    app = PresupuestoApp(root)
    root.mainloop()





















