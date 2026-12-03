"""Interfaz gráfica (Tkinter) para el método húngaro.

Uso:
    python gui.py

Permite escribir la matriz en una tabla o abrir un CSV, elegir si se minimiza o
se maximiza, ver la asignación óptima resaltada y recorrer el método paso a paso.
No necesita librerías externas: Tkinter viene incluido con Python.
"""

import csv
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

from entrada import leer_csv, parsear_celda, validar_matriz
from hungaro import (INSTANCIAS, M_GRANDE, emparejamiento_maximo, fuerza_bruta,
                     metodo_hungaro)

MAX_TAMANO = 30          # máximo de agentes o tareas en la tabla
MAX_FUERZA_BRUTA = 8     # la verificación prueba n! asignaciones: solo si n <= 8

# Colores
COLOR_FONDO = "#f5f6fa"
COLOR_ENCABEZADO = "#dfe4ea"
COLOR_ASIGNADA = "#7bd389"
COLOR_PROHIBIDA = "#c8ccd2"
COLOR_CUBIERTA = "#cfe2ff"
COLOR_CRUCE = "#8fb8f5"
COLOR_CERO = "#c0392b"
COLOR_FICTICIA = "#fff3cd"

FUENTE = ("Segoe UI", 10)
FUENTE_NEGRITA = ("Segoe UI", 10, "bold")
FUENTE_TITULO = ("Segoe UI", 12, "bold")

EXPLICACIONES = {
    "Matriz de trabajo": (
        "Esta es la matriz con la que trabaja el método. Las celdas prohibidas "
        "aparecen como M (un costo enorme que nunca conviene elegir). Si se "
        "maximiza, cada valor se cambió por (mayor valor - valor) para poder "
        "minimizar. Si la matriz no era cuadrada se agregaron filas o columnas "
        "ficticias con costo 0 (en amarillo)."
    ),
    "Paso 2": (
        "A cada fila se le resta su valor más pequeño. Así cada fila queda con al "
        "menos un cero. La mejor asignación sigue siendo la misma."
    ),
    "Paso 3": (
        "A cada columna se le resta su valor más pequeño. Ahora también cada "
        "columna tiene al menos un cero."
    ),
    "Paso 4": (
        "Se tapan todos los ceros con la menor cantidad posible de líneas "
        "(filas y columnas sombreadas en azul). Si hacen falta tantas líneas como "
        "filas tiene la matriz, ya se puede asignar. Si no, se hace un ajuste."
    ),
    "Paso 5": (
        "Se busca el valor más pequeño que no quedó tapado. Ese valor se resta a "
        "todas las celdas sin tapar y se suma en las celdas donde se cruzan dos "
        "líneas. Esto crea nuevos ceros y se vuelve a intentar."
    ),
    "Asignación final": (
        "Se elige un cero en cada fila y en cada columna (en verde). Esas celdas "
        "forman la asignación óptima."
    ),
}


def formato(valor):
    """Muestra un número de forma corta; los valores enormes se muestran como M."""
    if valor is None:
        return "X"
    if valor >= M_GRANDE / 2:
        return "M"
    if isinstance(valor, float):
        return str(int(valor)) if valor.is_integer() else f"{valor:g}"
    return str(valor)


class MarcoDesplazable(ttk.Frame):
    """Un marco con barras de desplazamiento para matrices grandes."""

    def __init__(self, padre, **kwargs):
        super().__init__(padre, **kwargs)
        self.lienzo = tk.Canvas(self, highlightthickness=0, background=COLOR_FONDO)
        barra_v = ttk.Scrollbar(self, orient="vertical", command=self.lienzo.yview)
        barra_h = ttk.Scrollbar(self, orient="horizontal", command=self.lienzo.xview)
        self.interior = tk.Frame(self.lienzo, background=COLOR_FONDO)
        self.interior.bind(
            "<Configure>",
            lambda e: self.lienzo.configure(scrollregion=self.lienzo.bbox("all")))
        self.lienzo.create_window((0, 0), window=self.interior, anchor="nw")
        self.lienzo.configure(yscrollcommand=barra_v.set, xscrollcommand=barra_h.set)
        self.lienzo.grid(row=0, column=0, sticky="nsew")
        barra_v.grid(row=0, column=1, sticky="ns")
        barra_h.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

    def limpiar(self):
        for hijo in self.interior.winfo_children():
            hijo.destroy()


class Aplicacion(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Método húngaro - Asignación óptima")
        self.geometry("1050x760")
        self.minsize(800, 520)
        self.configure(background=COLOR_FONDO)

        estilo = ttk.Style(self)
        if "clam" in estilo.theme_names():
            estilo.theme_use("clam")
        estilo.configure(".", font=FUENTE, background=COLOR_FONDO)
        estilo.configure("TNotebook.Tab", padding=(14, 6))
        estilo.configure("Accion.TButton", font=FUENTE_NEGRITA, padding=(12, 4))
        alto = tkfont.Font(font=FUENTE).metrics("linespace")
        estilo.configure("Treeview", rowheight=alto + 10)
        estilo.configure("Treeview.Heading", font=FUENTE_NEGRITA)

        self.n_agentes = tk.IntVar(value=3)
        self.n_tareas = tk.IntVar(value=3)
        self.objetivo = tk.StringVar(value="min")
        self.unidad = tk.StringVar(value="")

        self.celdas = []           # Entry de los costos
        self.nombres_filas = []    # Entry de los nombres de agentes
        self.nombres_columnas = [] # Entry de los nombres de tareas
        self.pasos = []
        self.paso_actual = 0
        self.n_real = (0, 0)       # tamaño de la matriz original del último cálculo

        self._crear_barra()
        self._crear_pestanas()
        self.construir_tabla(3, 3)

    # ------------------------------------------------------------------
    # Construcción de la ventana
    # ------------------------------------------------------------------
    def _crear_barra(self):
        barra = ttk.Frame(self, padding=(10, 8, 10, 4))
        barra.pack(fill="x")

        ttk.Button(barra, text="Abrir CSV...", command=self.abrir_csv).pack(side="left")
        ttk.Button(barra, text="Guardar CSV...",
                   command=self.guardar_csv).pack(side="left", padx=(6, 0))

        ejemplos = ttk.Menubutton(barra, text="Ejemplos")
        menu = tk.Menu(ejemplos, tearoff=False)
        for inst in INSTANCIAS:
            menu.add_command(label=inst["nombre"],
                             command=lambda i=inst: self.cargar_ejemplo(i))
        ejemplos["menu"] = menu
        ejemplos.pack(side="left", padx=(6, 0))

        ttk.Separator(barra, orient="vertical").pack(side="left", fill="y", padx=10)

        ttk.Label(barra, text="Agentes").pack(side="left")
        ttk.Spinbox(barra, from_=1, to=MAX_TAMANO, width=4,
                    textvariable=self.n_agentes).pack(side="left", padx=(4, 8))
        ttk.Label(barra, text="Tareas").pack(side="left")
        ttk.Spinbox(barra, from_=1, to=MAX_TAMANO, width=4,
                    textvariable=self.n_tareas).pack(side="left", padx=(4, 6))
        ttk.Button(barra, text="Cambiar tamaño",
                   command=self.cambiar_tamano).pack(side="left")

        barra = ttk.Frame(self, padding=(10, 0, 10, 8))
        barra.pack(fill="x")
        ttk.Label(barra, text="Objetivo:").pack(side="left", padx=(0, 6))
        ttk.Radiobutton(barra, text="Minimizar", value="min",
                        variable=self.objetivo).pack(side="left")
        ttk.Radiobutton(barra, text="Maximizar", value="max",
                        variable=self.objetivo).pack(side="left", padx=(6, 0))
        ttk.Label(barra, text="Unidad").pack(side="left", padx=(12, 4))
        ttk.Entry(barra, width=6, textvariable=self.unidad).pack(side="left")

        ttk.Button(barra, text="Resolver", style="Accion.TButton",
                   command=self.resolver).pack(side="right")
        ttk.Button(barra, text="Limpiar",
                   command=self.limpiar).pack(side="right", padx=(0, 6))

    def _crear_pestanas(self):
        self.pestanas = ttk.Notebook(self)
        self.pestanas.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # Pestaña de datos
        datos = ttk.Frame(self.pestanas, padding=8)
        ayuda = ttk.Label(
            datos,
            text="Escriba los nombres y los costos. Use X o deje la celda vacía "
                 "para una asignación prohibida. Puede usar Tab para avanzar.",
            justify="left",
        )
        ayuda.pack(fill="x", anchor="w", pady=(0, 6))
        ayuda.bind("<Configure>", lambda e: ayuda.configure(wraplength=max(300, e.width)))
        self.marco_tabla = MarcoDesplazable(datos)
        self.marco_tabla.pack(fill="both", expand=True)
        self.pestanas.add(datos, text="Datos")

        # Pestaña de resultado: matriz arriba, asignación abajo
        resultado = ttk.Frame(self.pestanas, padding=8)
        resultado.columnconfigure(0, weight=1)
        resultado.rowconfigure(1, weight=1)
        resultado.rowconfigure(3, weight=0)
        ttk.Label(resultado, text="Matriz original (en verde lo asignado, en gris lo prohibido)",
                  font=FUENTE_TITULO).grid(row=0, column=0, sticky="w")
        self.marco_resultado = MarcoDesplazable(resultado)
        self.marco_resultado.grid(row=1, column=0, sticky="nsew", pady=(6, 10))

        ttk.Label(resultado, text="Asignación",
                  font=FUENTE_TITULO).grid(row=2, column=0, sticky="w")
        abajo = ttk.Frame(resultado)
        abajo.grid(row=3, column=0, sticky="nsew", pady=(6, 0))
        abajo.rowconfigure(0, weight=1)
        abajo.columnconfigure(0, weight=1)
        abajo.columnconfigure(2, weight=1)
        self.tabla_asignacion = ttk.Treeview(
            abajo, columns=("agente", "tarea", "valor"), show="headings", height=4)
        for col, texto, ancho in (("agente", "Agente", 160), ("tarea", "Tarea", 120),
                                  ("valor", "Valor", 110)):
            self.tabla_asignacion.heading(col, text=texto)
            self.tabla_asignacion.column(col, width=ancho, anchor="center")
        self.tabla_asignacion.grid(row=0, column=0, sticky="nsew")
        barra_tabla = ttk.Scrollbar(abajo, orient="vertical",
                                    command=self.tabla_asignacion.yview)
        barra_tabla.grid(row=0, column=1, sticky="ns")
        self.tabla_asignacion.configure(yscrollcommand=barra_tabla.set)
        resumen = ttk.Frame(abajo, padding=(16, 0, 0, 0))
        resumen.grid(row=0, column=2, sticky="nsew")
        self.etiqueta_total = ttk.Label(resumen, text="", font=FUENTE_TITULO)
        self.etiqueta_total.pack(anchor="w")
        self.etiqueta_verificacion = ttk.Label(resumen, text="", justify="left")
        self.etiqueta_verificacion.pack(fill="x", anchor="w", pady=(6, 0))
        resumen.bind("<Configure>", lambda e: self.etiqueta_verificacion.configure(
            wraplength=max(200, e.width - 20)))
        self.pestanas.add(resultado, text="Resultado")

        # Pestaña paso a paso
        pasos = ttk.Frame(self.pestanas, padding=8)
        controles = ttk.Frame(pasos)
        controles.pack(fill="x")
        ttk.Button(controles, text="<< Primero",
                   command=lambda: self.ir_a_paso(0)).pack(side="left")
        ttk.Button(controles, text="< Anterior",
                   command=lambda: self.ir_a_paso(self.paso_actual - 1)
                   ).pack(side="left", padx=(6, 0))
        ttk.Button(controles, text="Siguiente >",
                   command=lambda: self.ir_a_paso(self.paso_actual + 1)
                   ).pack(side="left", padx=(6, 0))
        ttk.Button(controles, text="Último >>",
                   command=lambda: self.ir_a_paso(len(self.pasos) - 1)
                   ).pack(side="left", padx=(6, 0))
        self.etiqueta_contador = ttk.Label(controles, text="")
        self.etiqueta_contador.pack(side="right")

        self.etiqueta_paso = ttk.Label(pasos, text="Resuelva un problema para ver los pasos.",
                                       font=FUENTE_TITULO)
        self.etiqueta_paso.pack(anchor="w", pady=(10, 2))
        self.etiqueta_explicacion = ttk.Label(pasos, text="", wraplength=900,
                                              justify="left")
        self.etiqueta_explicacion.pack(anchor="w", pady=(0, 8))
        self.etiqueta_explicacion.bind(
            "<Configure>",
            lambda e: self.etiqueta_explicacion.configure(wraplength=max(300, e.width)))
        self.marco_pasos = MarcoDesplazable(pasos)
        self.marco_pasos.pack(fill="both", expand=True)
        leyenda = ttk.Frame(pasos)
        leyenda.pack(fill="x", pady=(6, 0))
        for color, texto in ((COLOR_CUBIERTA, "Línea que tapa ceros"),
                             (COLOR_CRUCE, "Cruce de dos líneas"),
                             (COLOR_ASIGNADA, "Asignado"),
                             (COLOR_FICTICIA, "Fila o columna ficticia")):
            tk.Label(leyenda, background=color, width=2, relief="solid",
                     borderwidth=1).pack(side="left")
            ttk.Label(leyenda, text=texto).pack(side="left", padx=(4, 14))
        ttk.Label(leyenda, text="0 en rojo = cero",
                  foreground=COLOR_CERO).pack(side="left")
        self.pestanas.add(pasos, text="Paso a paso")

    # ------------------------------------------------------------------
    # Tabla de datos
    # ------------------------------------------------------------------
    def leer_tabla_texto(self):
        """Devuelve el texto actual de la tabla (nombres y celdas)."""
        filas = [e.get() for e in self.nombres_filas]
        columnas = [e.get() for e in self.nombres_columnas]
        celdas = [[e.get() for e in fila] for fila in self.celdas]
        return filas, columnas, celdas

    def construir_tabla(self, n_filas, n_columnas, filas=None, columnas=None,
                        celdas=None):
        """Dibuja la tabla editable; conserva los textos que se le pasen."""
        filas = filas or []
        columnas = columnas or []
        celdas = celdas or []
        self.marco_tabla.limpiar()
        interior = self.marco_tabla.interior

        tk.Label(interior, text="Agente \\ Tarea", font=FUENTE_NEGRITA,
                 background=COLOR_ENCABEZADO, padx=6, pady=4).grid(
            row=0, column=0, sticky="nsew", padx=1, pady=1)

        self.nombres_columnas = []
        for j in range(n_columnas):
            e = tk.Entry(interior, width=10, justify="center", font=FUENTE_NEGRITA,
                         background=COLOR_ENCABEZADO, relief="flat")
            e.insert(0, columnas[j] if j < len(columnas) else f"T{j + 1}")
            e.grid(row=0, column=j + 1, sticky="nsew", padx=1, pady=1, ipady=3)
            self.nombres_columnas.append(e)

        self.nombres_filas = []
        self.celdas = []
        for i in range(n_filas):
            e = tk.Entry(interior, width=14, font=FUENTE_NEGRITA,
                         background=COLOR_ENCABEZADO, relief="flat")
            e.insert(0, filas[i] if i < len(filas) else f"A{i + 1}")
            e.grid(row=i + 1, column=0, sticky="nsew", padx=1, pady=1, ipady=3)
            self.nombres_filas.append(e)
            fila_entries = []
            for j in range(n_columnas):
                c = tk.Entry(interior, width=10, justify="center", font=FUENTE,
                             relief="solid", borderwidth=1)
                if i < len(celdas) and j < len(celdas[i]):
                    c.insert(0, celdas[i][j])
                c.grid(row=i + 1, column=j + 1, sticky="nsew", padx=1, pady=1, ipady=3)
                fila_entries.append(c)
            self.celdas.append(fila_entries)

        self.n_agentes.set(n_filas)
        self.n_tareas.set(n_columnas)

    def cambiar_tamano(self):
        try:
            n_filas = int(self.n_agentes.get())
            n_columnas = int(self.n_tareas.get())
        except (tk.TclError, ValueError):
            messagebox.showerror("Tamaño no válido",
                                 "Escriba números enteros para agentes y tareas.")
            return
        if not (1 <= n_filas <= MAX_TAMANO and 1 <= n_columnas <= MAX_TAMANO):
            messagebox.showerror(
                "Tamaño no válido",
                f"Agentes y tareas deben estar entre 1 y {MAX_TAMANO}.")
            return
        self.construir_tabla(n_filas, n_columnas, *self.leer_tabla_texto())

    def limpiar(self):
        self.construir_tabla(len(self.nombres_filas), len(self.nombres_columnas))
        self.limpiar_resultados()
        self.pestanas.select(0)

    def cargar_datos(self, costos, filas, columnas):
        celdas = [["X" if v is None else formato(v) for v in fila] for fila in costos]
        self.construir_tabla(len(costos), len(costos[0]), filas, columnas, celdas)
        self.limpiar_resultados()
        self.pestanas.select(0)

    def cargar_ejemplo(self, inst):
        self.objetivo.set("max" if inst["maximizar"] else "min")
        self.unidad.set(inst["unidad"])
        self.cargar_datos(inst["costos"], inst["filas"], inst["columnas"])

    def abrir_csv(self):
        ruta = filedialog.askopenfilename(
            title="Abrir matriz", filetypes=[("Archivos CSV", "*.csv"),
                                             ("Todos los archivos", "*.*")])
        if not ruta:
            return
        try:
            costos, filas, columnas = leer_csv(ruta)
        except ValueError as exc:
            messagebox.showerror("No se pudo abrir el CSV", str(exc))
            return
        if len(costos) > MAX_TAMANO or len(costos[0]) > MAX_TAMANO:
            messagebox.showerror(
                "Matriz muy grande",
                f"La tabla admite hasta {MAX_TAMANO} agentes y {MAX_TAMANO} tareas. "
                "Para matrices más grandes use: python hungaro.py --csv ARCHIVO")
            return
        self.cargar_datos(costos, filas, columnas)

    def guardar_csv(self):
        filas, columnas, celdas = self.leer_tabla_texto()
        ruta = filedialog.asksaveasfilename(
            title="Guardar matriz", defaultextension=".csv",
            filetypes=[("Archivos CSV", "*.csv")])
        if not ruta:
            return
        try:
            with open(ruta, "w", encoding="utf-8", newline="") as archivo:
                escritor = csv.writer(archivo)
                escritor.writerow([""] + [c.strip() for c in columnas])
                for nombre, fila in zip(filas, celdas):
                    escritor.writerow([nombre.strip()]
                                      + [v.strip() or "X" for v in fila])
        except OSError as exc:
            messagebox.showerror("No se pudo guardar", str(exc))
            return
        messagebox.showinfo("Guardado", f"Matriz guardada en:\n{ruta}")

    def leer_matriz(self):
        """Convierte la tabla en (costos, filas, columnas) o lanza ValueError."""
        filas, columnas, celdas = self.leer_tabla_texto()
        filas = [f.strip() or f"A{i + 1}" for i, f in enumerate(filas)]
        columnas = [c.strip() or f"T{j + 1}" for j, c in enumerate(columnas)]
        costos = []
        for i, fila in enumerate(celdas):
            nueva = []
            for j, texto in enumerate(fila):
                try:
                    nueva.append(parsear_celda(texto))
                except ValueError as exc:
                    self.celdas[i][j].focus_set()
                    raise ValueError(f"Agente {filas[i]}, tarea {columnas[j]}: {exc}") from exc
            costos.append(nueva)
        return validar_matriz(costos, filas, columnas)

    # ------------------------------------------------------------------
    # Resolver y mostrar
    # ------------------------------------------------------------------
    def resolver(self):
        try:
            costos, filas, columnas = self.leer_matriz()
            maximizar = self.objetivo.get() == "max"
            registro = []
            resultado, total = metodo_hungaro(costos, filas, columnas, maximizar,
                                              registro=registro)
            if any(costo is None for _, _, costo in resultado[:len(costos)]):
                raise ValueError(
                    "No existe una asignación que respete las celdas prohibidas")
        except ValueError as exc:
            messagebox.showerror("No se pudo resolver", str(exc))
            return

        # Asignación final como un paso más (mismo emparejamiento que usa el método)
        ultimo = registro[-1]
        col_de_fila, _ = emparejamiento_maximo(ultimo["matriz"])
        registro.append(dict(ultimo, titulo="Asignación final", filas_cub=set(),
                             cols_cub=set(), asignacion=col_de_fila))

        self.n_real = (len(costos), len(costos[0]))
        self.mostrar_resultado(costos, filas, columnas, resultado, total,
                               col_de_fila, maximizar)
        self.pasos = registro
        self.ir_a_paso(0)
        self.pestanas.select(1)

    def limpiar_resultados(self):
        self.marco_resultado.limpiar()
        self.marco_pasos.limpiar()
        self.tabla_asignacion.delete(*self.tabla_asignacion.get_children())
        self.etiqueta_total.configure(text="")
        self.etiqueta_verificacion.configure(text="")
        self.pasos = []
        self.paso_actual = 0
        self.etiqueta_paso.configure(text="Resuelva un problema para ver los pasos.")
        self.etiqueta_explicacion.configure(text="")
        self.etiqueta_contador.configure(text="")

    def mostrar_resultado(self, costos, filas, columnas, resultado, total,
                          col_de_fila, maximizar):
        unidad = self.unidad.get().strip()
        sufijo = f" {unidad}" if unidad else ""

        # Matriz original con lo asignado en verde
        self.marco_resultado.limpiar()
        interior = self.marco_resultado.interior
        self._celda(interior, 0, 0, "", COLOR_ENCABEZADO, FUENTE_NEGRITA)
        for j, nombre in enumerate(columnas):
            self._celda(interior, 0, j + 1, nombre, COLOR_ENCABEZADO, FUENTE_NEGRITA)
        for i, fila in enumerate(costos):
            self._celda(interior, i + 1, 0, filas[i], COLOR_ENCABEZADO,
                        FUENTE_NEGRITA, anchor="w")
            for j, valor in enumerate(fila):
                if col_de_fila[i] == j:
                    fondo = COLOR_ASIGNADA
                elif valor is None:
                    fondo = COLOR_PROHIBIDA
                else:
                    fondo = "white"
                self._celda(interior, i + 1, j + 1, formato(valor), fondo,
                            FUENTE_NEGRITA if col_de_fila[i] == j else FUENTE)

        # Tabla de asignaciones
        self.tabla_asignacion.delete(*self.tabla_asignacion.get_children())
        self.tabla_asignacion.configure(height=max(3, min(len(resultado), 8)))
        for agente, tarea, costo in resultado:
            valor = "sin asignar" if costo is None else f"{formato(costo)}{sufijo}"
            self.tabla_asignacion.insert("", "end", values=(agente, tarea, valor))

        palabra = "Beneficio total" if maximizar else "Costo total"
        self.etiqueta_total.configure(text=f"{palabra}: {formato(total)}{sufijo}")

        n_f, n_c = len(costos), len(costos[0])
        if n_f == n_c and n_f <= MAX_FUERZA_BRUTA:
            fb = fuerza_bruta(costos, maximizar)
            if fb == total:
                texto = f"Comprobado probando todas las combinaciones: {formato(fb)}. Correcto."
            else:
                texto = f"Atención: probando todas las combinaciones sale {formato(fb)}."
        elif n_f != n_c:
            texto = ("La matriz no es cuadrada: se agregaron filas o columnas "
                     "ficticias, que aparecen como 'sin asignar'.")
        else:
            texto = (f"Comprobación por fuerza bruta omitida (solo se hace hasta "
                     f"{MAX_FUERZA_BRUTA}x{MAX_FUERZA_BRUTA}).")
        self.etiqueta_verificacion.configure(text=texto)

    def ir_a_paso(self, indice):
        if not self.pasos:
            return
        indice = max(0, min(indice, len(self.pasos) - 1))
        self.paso_actual = indice
        paso = self.pasos[indice]
        self.etiqueta_paso.configure(text=paso["titulo"])
        clave = next((k for k in EXPLICACIONES if paso["titulo"].startswith(k)), None)
        self.etiqueta_explicacion.configure(text=EXPLICACIONES.get(clave, ""))
        self.etiqueta_contador.configure(text=f"Paso {indice + 1} de {len(self.pasos)}")
        self.dibujar_paso(paso)

    def dibujar_paso(self, paso):
        self.marco_pasos.limpiar()
        interior = self.marco_pasos.interior
        n_f, n_c = self.n_real
        filas_cub, cols_cub = paso["filas_cub"], paso["cols_cub"]
        asignacion = paso.get("asignacion")

        self._celda(interior, 0, 0, "", COLOR_ENCABEZADO, FUENTE_NEGRITA)
        for j, nombre in enumerate(paso["columnas"]):
            fondo = COLOR_CUBIERTA if j in cols_cub else (
                COLOR_FICTICIA if j >= n_c else COLOR_ENCABEZADO)
            self._celda(interior, 0, j + 1, nombre, fondo, FUENTE_NEGRITA)
        for i, fila in enumerate(paso["matriz"]):
            fondo = COLOR_CUBIERTA if i in filas_cub else (
                COLOR_FICTICIA if i >= n_f else COLOR_ENCABEZADO)
            self._celda(interior, i + 1, 0, paso["filas"][i], fondo, FUENTE_NEGRITA,
                        anchor="w")
            for j, valor in enumerate(fila):
                en_fila, en_col = i in filas_cub, j in cols_cub
                if asignacion is not None and asignacion[i] == j:
                    fondo = COLOR_ASIGNADA
                elif en_fila and en_col:
                    fondo = COLOR_CRUCE
                elif en_fila or en_col:
                    fondo = COLOR_CUBIERTA
                elif i >= n_f or j >= n_c:
                    fondo = COLOR_FICTICIA
                else:
                    fondo = "white"
                es_cero = valor == 0
                self._celda(interior, i + 1, j + 1, formato(valor), fondo,
                            FUENTE_NEGRITA if es_cero else FUENTE,
                            color=COLOR_CERO if es_cero else "black")

    @staticmethod
    def _celda(padre, fila, columna, texto, fondo, fuente, color="black", anchor="center"):
        tk.Label(padre, text=texto, background=fondo, foreground=color, font=fuente,
                 width=10 if columna else 14, anchor=anchor, padx=6, pady=5,
                 relief="solid", borderwidth=1).grid(
            row=fila, column=columna, sticky="nsew", padx=1, pady=1)


def main():
    try:  # en Windows, evita que la ventana se vea borrosa con el zoom de pantalla
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (ImportError, AttributeError, OSError):
        pass
    Aplicacion().mainloop()


if __name__ == "__main__":
    main()
