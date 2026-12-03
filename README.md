# Juan Alberto Trujillo Herrera y Martín Camilo Corredor Pescador

## Asignación óptima con el método húngaro

Programa en Python que resuelve problemas de asignación (agentes → tareas),
minimizando costos o maximizando beneficios. No necesita librerías externas
(Python 3.8 o superior).

### Idea del método húngaro

Para una matriz cuadrada de costos el algoritmo:

1. Resta el mínimo de cada fila y después el mínimo de cada columna; eso no cambia
   qué asignación es óptima pero crea ceros.
2. Busca el mayor número de ceros independientes (uno por fila y por columna).
3. Si no se puede llegar a `n` ceros independientes, calcula el mínimo número de
   líneas que cubren todos los ceros (teorema de König), resta el menor valor no
   cubierto y lo suma en los cruces de las líneas cubrientes.
4. Repite hasta completar `n` ceros independientes: ahí está la asignación óptima.

Para **maximizar**, cada valor se transforma en `mayor_valor - valor` y se resuelve
como minimización. Las asignaciones prohibidas se representan con un costo muy
grande (`10**9`) y las matrices rectangulares se completan con agentes/tareas
ficticias de costo 0 (que aparecen como "sin asignar").

## Comandos

| Comando | Qué hace |
|---|---|
| `python gui.py` | Abre la ventana del programa |
| `python hungaro.py` | También abre la ventana (es lo mismo que el anterior) |
| `python hungaro.py --csv ARCHIVO` | Resuelve en la consola la tabla de un archivo CSV, buscando el menor costo |
| `python hungaro.py --csv ARCHIVO --objetivo max` | Igual que el anterior, pero busca el mayor beneficio |
| `python hungaro.py --help` | Muestra la ayuda de los comandos |
| `python test_hungaro.py` | Ejecuta las pruebas automáticas |

No hay que instalar nada: la ventana usa Tkinter, que ya viene con Python.

## La ventana

La ventana tiene tres pestañas:

1. **Datos.** Aquí se escribe el problema en una tabla, como en una hoja de
   cálculo. Arriba se elige cuántos agentes y cuántas tareas hay y se pulsa
   "Cambiar tamaño". Los nombres de las filas y las columnas también se pueden
   cambiar. Para decir que una asignación no está permitida se escribe una `X` o
   se deja la celda vacía.
   - "Abrir CSV..." carga una tabla guardada en un archivo CSV.
   - "Guardar CSV..." guarda la tabla escrita para usarla después.
   - "Ejemplos" carga los tres problemas de ejemplo del proyecto.
   - Se elige si se quiere **minimizar** (por ejemplo, costos o tiempos) o
     **maximizar** (por ejemplo, ganancias).
   - "Limpiar" borra los valores de la tabla.
2. **Resultado.** Después de pulsar "Resolver" aparece la tabla original con las
   casillas elegidas en verde y las prohibidas en gris. Debajo se ve quién hace
   cada tarea, el total y una comprobación: en problemas pequeños el programa
   prueba todas las combinaciones posibles para confirmar que la respuesta es la
   mejor.
3. **Paso a paso.** Con los botones "Anterior" y "Siguiente" se recorre el
   método completo. Cada paso trae una explicación corta. Las filas y columnas
   pintadas de azul son las líneas que tapan los ceros, los ceros aparecen en
   rojo y, al final, la asignación elegida aparece en verde.

Si algo está mal escrito (por ejemplo, una letra donde va un número) el programa
avisa con un mensaje y no se cierra.

## Uso en la consola

La consola sirve para resolver rápido un archivo CSV sin abrir la ventana, o
para tablas muy grandes (la ventana admite hasta 30 agentes y 30 tareas).
Muestra quién hace cada tarea, el total y, si la tabla es cuadrada, la
comprobación probando todas las combinaciones.

## Formato del CSV

- La primera fila es el encabezado: **una celda vacía** y luego los nombres de las
  tareas.
- Cada fila siguiente lleva el nombre del agente y sus costos, uno por tarea.
- Una celda **vacía** o con **`X`** (también `x`) marca una asignación prohibida.
- Se pueden usar comas o punto y coma como separador; con punto y coma también se
  aceptan decimales con coma (`1,5`).
- Las filas en blanco se ignoran. Si se dejan nombres vacíos se usan `A1`, `A2`,
  `T1`, `T2`, etc.

Ejemplo (`ejemplo_prohibidas.csv`, 3 repartidores y 4 pedidos; la ruta P2 del
repartidor A está prohibida):

```csv
,P1,P2,P3,P4
Repartidor A,4,X,6,5
Repartidor B,3,7,4,8
Repartidor C,6,5,3,4
```

```bash
python hungaro.py --csv ejemplo_prohibidas.csv
```

### Validación de la entrada

El programa avisa con un mensaje claro, sin cerrarse de golpe, cuando: el archivo
no existe o está vacío, falta la fila con los nombres de las tareas, las filas no
tienen la misma cantidad de columnas, hay algo que no es un número, todas las
celdas están prohibidas o no hay forma de asignar sin usar una casilla prohibida.

## Resultados de las instancias de ejemplo

| # | Caso | Tipo | Asignación óptima | Total |
|---|------|------|-------------------|-------|
| 1 | 4 operarios × 4 máquinas (horas) | Minimizar | Ana→M4 (15), Beto→M1 (10), Carla→M2 (16), Dani→M3 (8) | **49 h** |
| 2 | 3 vendedores × 3 zonas (ventas, millones) | Maximizar | Laura→Centro (12), Mateo→Norte (11), Sofía→Sur (12) | **35 M$** |
| 3 | 3 repartidores × 4 pedidos, una ruta prohibida (km) | Minimizar, rectangular | A→P4 (5), B→P1 (3), C→P3 (3), agente ficticio→P2 (sin asignar) | **11 km** |

Los casos 1 y 2 se verifican además contra `fuerza_bruta` (que prueba todas las
permutaciones) y las pruebas automáticas comparan ambas implementaciones en 300
matrices aleatorias, incluida la maximización.

## Orden del repositorio

`.gitignore` excluye `__pycache__/`, los archivos `*.pyc`, entornos virtuales,
carpetas de build y cachés de pruebas. El archivo `__pycache__/hungaro.cpython-315.pyc`
ya estaba versionado en un commit anterior; para dejar de seguirlo **sin borrarlo
del disco** hay que quitarlo del índice de Git:

```bash
git rm --cached __pycache__/hungaro.cpython-315.pyc
git add .gitignore README.md hungaro.py entrada.py test_hungaro.py ejemplo.csv ejemplo_prohibidas.csv
git commit -m "Agrega entrada CSV y consola, y limpia archivos generados"
git push
```

`--cached` solo afecta al índice: el `.pyc` sigue en la carpeta local, pero deja
de subirse en futuros commits y `.gitignore` evita que vuelva a aparecer. Si hay
más archivos generados, se puede usar `git rm --cached -r __pycache__/`.
