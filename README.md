# ABV-BM: implementación original y mejora por lotes

Proyecto académico en Python que implementa desde cero el algoritmo ABV-BM descrito en el informe de Filtros de Bloom y Árboles de Merkle.

## Qué incluye

- **Original:** un filtro Bloom global, un árbol de Merkle global y un diccionario en memoria que simula la base NoSQL.
- **Mejorado:** partición determinista por lotes; cada lote tiene su propio Bloom y árbol Merkle. Una clave se dirige directamente a un solo lote. Las pruebas son de tamaño `O(log b)` y una reconstrucción queda limitada al lote (`O(b)`).
- SHA-256 con separación de dominios: hoja `H(0x00 || dato)` y nodo `H(0x01 || izquierda || derecha)`.
- Pruebas unitarias, benchmark, CSV y gráficas.

> Alcance: el diccionario en memoria simula NoSQL y la raíz confiable se guarda localmente simulando el anclaje blockchain. No es una conexión real a Cassandra, RocksDB ni una red blockchain. Esto mantiene el experimento reproducible y coincide con la limitación indicada en el informe (página 17).

## Requisitos

- Python 3.10 o superior.
- Matplotlib solo para generar gráficas.

## Instalación en Windows

1. Instalar Python desde https://www.python.org/downloads/ y marcar **Add Python to PATH**.
2. Abrir CMD o PowerShell dentro de esta carpeta.
3. Crear entorno virtual:

   ```bash
   py -m venv .venv
   .venv\\Scripts\\activate
   ```
4. Instalar dependencia para gráficas:

   ```bash
   py -m pip install -r requirements.txt
   ```

## Ejecutar las pruebas (RT-03)

```bash
py -m unittest discover -s tests -v
```

## Ejecutar una demostración

```bash
py main.py
```

## Ejecutar el experimento (RT-04, RT-05 y RT-06)

```bash
py -m abv_bm.benchmark
```

Configuración predeterminada:
- n = 1,000; 5,000; 10,000; 25,000; 50,000.
- 5 repeticiones por tamaño y versión.
- 500 consultas por repetición (mitad existentes, mitad ausentes).
- Lotes de 1,000 registros.

Archivos creados en `resultados/`:
- `resultados.csv`: promedios de construcción, consulta y memoria pico.
- `tiempo_vs_n.png`: tiempo promedio por consulta frente a n.
- `memoria_vs_n.png`: memoria pico frente a n.
- `comparacion_teorica.png`: datos medidos y tendencia teórica normalizada.

Se pueden cambiar los parámetros:

```bash
py -m abv_bm.benchmark --sizes 1000 10000 100000 --repeats 5 --queries 1000 --batch-size 1000
```

La memoria se mide con `tracemalloc` (memoria asignada por Python durante la construcción), no representa toda la memoria física del sistema operativo. Ejecutar ambos algoritmos en el mismo equipo, con la misma versión de Python y sin otras cargas importantes.

## Interpretación de complejidad

- Bloom insertar/consultar: `O(k)`; con k fijo, `O(1)` respecto a n.
- Construir Merkle: `O(n)`.
- Verificar una prueba: `O(log n)` en el original.
- Mejora por lotes: consulta Bloom `O(k)` y prueba Merkle `O(log b)`, donde b es el tamaño máximo del lote.
- Memoria total: `O(n)` para ambas versiones.

La gráfica teórica es una tendencia normalizada para comparar crecimiento, no una predicción de milisegundos exactos. El costo real también depende de SHA-256, Python, caché y hardware.


## Estructura

```text
abv_bm_python/
├── abv_bm/
│   ├── __init__.py
│   ├── core.py
│   └── benchmark.py
├── tests/
│   └── test_abv_bm.py
├── main.py
├── requirements.txt
├── .gitignore
└── README.md
```
