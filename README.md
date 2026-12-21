# Reporte automático de ventas desde SAP HANA con Python

Script en Python que se conecta a **SAP HANA**, extrae las ventas de las tablas estándar de SAP (VBAK, VBAP, KNA1, MARA, MAKT y T023T) y arma solo un reporte en **Excel**, un **resumen en texto** y **gráficos PNG**.

Si no tienes un SAP a la mano, el proyecto trae una **base demo local (SQLite)** con las mismas tablas y columnas, llena de datos inventados. El mismo código sirve para las dos: cuando defines las variables de conexión, lee tu SAP HANA real; si no, lee la demo.

Está pensado para quien empieza en Python y quiere dejar de copiar y pegar datos de SAP a Excel cada semana.

## Objetivo

- Conectarse a SAP HANA con la librería oficial `hdbcli`, sin escribir contraseñas en el código.
- Entender qué tablas de ventas de SAP se usan y cómo se unen.
- Convertir la extracción en un reporte repetible: mismo comando, mismo formato, cualquier periodo.
- Dejarlo listo para programarlo (todos los lunes, por ejemplo) con el Programador de tareas de Windows o `cron`.

## ¿Qué aprenderás?

| Tema | Dónde está |
|---|---|
| Conexión a SAP HANA con variables de entorno | `src/conexion.py` |
| Consulta SQL con parámetros (sin armar texto a mano) | `sql/extraccion_ventas.sql` |
| Tablas de ventas de SAP y sus llaves (MANDT, VBELN, KUNNR, MATNR) | `src/crear_base_demo.py` |
| Indicadores con pandas (ventas, pedidos, ticket promedio, top clientes) | `src/generar_reporte.py` |
| Excel con varias hojas y gráficos con matplotlib | `src/generar_reporte.py` |
| Pruebas que verifican que el reporte cuadra con la base | `tests/test_reporte.py` |

## Cómo funciona

```mermaid
flowchart LR
    A[".env con datos de conexión"] --> B{"¿Hay variables de SAP HANA?"}
    B -- "Sí" --> C["SAP HANA real con hdbcli"]
    B -- "No" --> D["Base demo SQLite<br/>data/sap_demo.db"]
    C --> E["Consulta SQL<br/>VBAK + VBAP + KNA1 + MARA + MAKT + T023T"]
    D --> E
    E --> F["pandas: indicadores"]
    F --> G["reporte_ventas.xlsx"]
    F --> H["resumen.md"]
    F --> I["Gráficos PNG"]
```

### Tablas de SAP que usa

| Tabla | Qué guarda | Columnas usadas |
|---|---|---|
| `VBAK` | Cabecera del pedido de venta | `VBELN` pedido, `ERDAT` fecha, `AUART` tipo de pedido, `KUNNR` cliente |
| `VBAP` | Posiciones (líneas) del pedido | `POSNR`, `MATNR` material, `KWMENG` cantidad, `NETWR` valor neto, `WAERK` moneda |
| `KNA1` | Maestro de clientes | `NAME1` nombre, `ORT01` ciudad |
| `MARA` | Maestro de materiales | `MATKL` grupo de artículos |
| `MAKT` | Texto del material por idioma | `MAKTX` descripción |
| `T023T` | Texto del grupo de artículos | `WGBEZ` descripción del grupo |

Todas tienen `MANDT` (mandante), que siempre va en los `JOIN` y en el filtro. En SAP las fechas como `ERDAT` se guardan como texto `AAAAMMDD`, por eso el filtro usa `'20250101'` y no una fecha.

El reporte toma solo pedidos estándar (`AUART = 'TA'`). La demo incluye algunas devoluciones (`RE`) para que veas que el filtro las deja fuera.

## Estructura

```text
sap-hana-auto-report/
├── src/
│   ├── conexion.py          # SAP HANA real o base demo
│   ├── crear_base_demo.py   # crea las tablas de prueba
│   └── generar_reporte.py   # extrae, calcula y exporta
├── sql/
│   └── extraccion_ventas.sql
├── data/tablas/             # las tablas demo en CSV, para verlas sin abrir la base
├── reports/                 # salidas: Excel, resumen y gráficos
├── tests/test_reporte.py
├── .env.example
├── requirements.txt
└── requirements-sap.txt     # agrega hdbcli para SAP HANA real
```

## Pasos para replicarlo

1. Clona el repositorio y entra a la carpeta.

   ```bash
   git clone https://github.com/cordovatorres8/sap-hana-auto-report.git
   cd sap-hana-auto-report
   ```

2. Crea un entorno virtual e instala las librerías.

   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   # Mac o Linux: source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. Crea la base demo con datos de prueba.

   ```bash
   python src/crear_base_demo.py
   ```

4. Genera el reporte.

   ```bash
   python src/generar_reporte.py
   ```

   También puedes elegir el periodo:

   ```bash
   python src/generar_reporte.py --desde 2026-01-01 --hasta 2026-06-30
   ```

5. Revisa las salidas en `reports/` y corre las pruebas.

   ```bash
   python -m pytest -q
   ```

## Conectarlo a tu SAP HANA real

1. Instala la librería oficial de SAP:

   ```bash
   pip install -r requirements-sap.txt
   ```

2. Copia `.env.example` como `.env` y completa los datos. El archivo `.env` está en `.gitignore`, así que tu contraseña nunca se sube a GitHub.

   ```text
   SAP_HANA_HOST=mi-servidor-hana
   SAP_HANA_PORT=30015
   SAP_HANA_USER=USUARIO_LECTURA
   SAP_HANA_PASSWORD=********
   SAP_HANA_SCHEMA=SAPHANADB
   SAP_MANDANTE=100
   ```

3. Corre el mismo comando de siempre: `python src/generar_reporte.py`. En la consola verás `Origen: SAP HANA`.

Antes de hacerlo, ten en cuenta lo siguiente:

- El host, el puerto y el esquema te los da el equipo de SAP (Basis). El esquema cambia según la instalación (por ejemplo `SAPHANADB`, `SAPABAP1` o `SAPSR3`).
- Pide un **usuario de solo lectura** con permiso únicamente sobre las tablas o vistas que necesitas.
- Confirma con el equipo de SAP que tu licencia y las políticas internas permiten leer la base de datos directamente. Si no, suelen dar acceso a vistas preparadas para reportes; en ese caso solo cambias los nombres en `sql/extraccion_ventas.sql`.
- Si tu empresa usa otro tipo de pedido u otro idioma, cambia `SAP_TIPO_PEDIDO` y `SAP_IDIOMA` en el `.env`.

## Resultados con la base demo

Periodo de enero de 2025 a junio de 2026, solo pedidos estándar (`TA`):

| Indicador | Valor |
|---|---:|
| Ventas netas | S/ 10,793,581.44 |
| Pedidos | 3,440 |
| Clientes con compra | 120 |
| Ticket promedio | S/ 3,137.67 |
| Unidades vendidas | 638,759 |

- El mes con más ventas es diciembre de 2025 (S/ 799,965.04), por la campaña de fin de año que se simuló en los datos.
- Los 10 clientes principales suman el 32.1% de las ventas; el primero, el 5.8%.
- Limpieza es el grupo de artículos que más vende (27.7%).

![Ventas netas por mes](reports/img/ventas_mensuales.png)

![Top 10 clientes](reports/img/top_clientes.png)

![Ventas por grupo de artículos](reports/img/ventas_por_grupo.png)

El Excel `reports/reporte_ventas.xlsx` trae cinco hojas: **Resumen**, **Ventas_mensuales**, **Top_clientes**, **Por_grupo** y **Detalle** (una fila por posición de pedido).

> Los datos de la demo son inventados. Los nombres de clientes y productos no corresponden a empresas reales.

## Programarlo para que corra solo

- **Windows:** abre el Programador de tareas, crea una tarea básica semanal y en la acción pon la ruta de `python.exe` de tu entorno virtual con el argumento `src/generar_reporte.py` y la carpeta del proyecto como "Iniciar en".
- **Linux o Mac:** agrega una línea en `crontab -e`, por ejemplo para cada lunes a las 7:00:

  ```text
  0 7 * * 1 cd /ruta/sap-hana-auto-report && .venv/bin/python src/generar_reporte.py
  ```

## Ideas para seguir practicando

- Enviar el Excel por correo al terminar.
- Agregar el costo (campo `WAVWR` de `VBAP`) para calcular el margen, o usar la facturación (`VBRK` y `VBRP`) en lugar de los pedidos.
- Comparar el mes actual contra el mismo mes del año anterior.
- Cargar el resultado a Power BI.

## Licencia

MIT.
