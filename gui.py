"""Interfaz gráfica (Tkinter) para el método húngaro.

Uso:
    python gui.py

Permite escribir la matriz en una tabla o abrir un CSV, elegir si se minimiza o
se maximiza y ver la asignación óptima resaltada.
No necesita librerías externas: Tkinter viene incluido con Python.
"""

import csv
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

from entrada import leer_csv, parsear_celda, validar_matriz
from hungaro import M_GRANDE, emparejamiento_maximo, fuerza_bruta, metodo_hungaro

MAX_TAMANO = 30          # máximo de agentes o tareas en la tabla
MAX_FUERZA_BRUTA = 8     # la verificación prueba n! asignaciones: solo si n <= 8

# Colores
COLOR_FONDO = "#f5f6fa"
COLOR_ENCABEZADO = "#dfe4ea"
COLOR_ASIGNADA = "#7bd389"
COLOR_PROHIBIDA = "#c8ccd2"

FUENTE = ("Segoe UI", 10)
FUENTE_NEGRITA = ("Segoe UI", 10, "bold")
FUENTE_TITULO = ("Segoe UI", 12, "bold")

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

        self.celdas = []           # Entry de los costos
        self.nombres_filas = []    # Entry de los nombres de agentes
        self.nombres_columnas = [] # Entry de los nombres de tareas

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

        # Celda elegida en cada fila (mismo emparejamiento que usa el método)
        col_de_fila, _ = emparejamiento_maximo(registro[-1]["matriz"])
        self.mostrar_resultado(costos, filas, columnas, resultado, total,
                               col_de_fila, maximizar)
        self.pestanas.select(1)

    def limpiar_resultados(self):
        self.marco_resultado.limpiar()
        self.tabla_asignacion.delete(*self.tabla_asignacion.get_children())
        self.etiqueta_total.configure(text="")
        self.etiqueta_verificacion.configure(text="")

    def mostrar_resultado(self, costos, filas, columnas, resultado, total,
                          col_de_fila, maximizar):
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
            valor = "sin asignar" if costo is None else formato(costo)
            self.tabla_asignacion.insert("", "end", values=(agente, tarea, valor))

        palabra = "Beneficio total" if maximizar else "Costo total"
        self.etiqueta_total.configure(text=f"{palabra}: {formato(total)}")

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

    @staticmethod
    def _celda(padre, fila, columna, texto, fondo, fuente, anchor="center"):
        tk.Label(padre, text=texto, background=fondo, font=fuente,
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
