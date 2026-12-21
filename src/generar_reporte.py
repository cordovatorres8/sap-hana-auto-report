"""Extrae las ventas de SAP (o de la base demo) y arma el reporte automático.

Salidas en reports/:
  - reporte_ventas.xlsx  (hojas Resumen, Ventas_mensuales, Top_clientes, Por_grupo, Detalle)
  - resumen.md           (indicadores principales en texto)
  - img/*.png            (gráficos)

Uso:
  python src/generar_reporte.py
  python src/generar_reporte.py --desde 2026-01-01 --hasta 2026-06-30
"""
from __future__ import annotations

import argparse
import os
from datetime import date, datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # dibuja sin pantalla (sirve en servidores y tareas programadas)
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter

from conexion import RAIZ, conectar

SQL = RAIZ / "sql" / "extraccion_ventas.sql"
SALIDA = RAIZ / "reports"

# Colores de los gráficos (una sola serie por gráfico)
AZUL, TEXTO, TEXTO_SUAVE, GRILLA = "#257de0", "#191919", "#666666", "#e6e6e6"


def leer_sql() -> str:
    """Lee la consulta y quita los comentarios (-- ...)."""
    lineas = [l for l in SQL.read_text(encoding="utf-8").splitlines() if not l.strip().startswith("--")]
    return "\n".join(lineas)


def extraer(desde: date, hasta: date) -> tuple[pd.DataFrame, str]:
    c = conectar()
    sql = leer_sql().replace("{esquema}", c.prefijo_esquema)
    idioma = os.environ.get("SAP_IDIOMA", "S")        # S = español en SAP
    parametros = (idioma, idioma, os.environ.get("SAP_MANDANTE", "100"),
                  os.environ.get("SAP_TIPO_PEDIDO", "TA"),
                  desde.strftime("%Y%m%d"), hasta.strftime("%Y%m%d"))
    cur = c.conn.cursor()
    try:
        cur.execute(sql, parametros)
        columnas = [d[0].lower() for d in cur.description]
        df = pd.DataFrame(cur.fetchall(), columns=columnas)
    finally:
        cur.close()
        c.conn.close()
    df["fecha"] = pd.to_datetime(df["fecha"].astype(str), format="%Y%m%d")
    df["valor_neto"] = pd.to_numeric(df["valor_neto"])
    df["cantidad"] = pd.to_numeric(df["cantidad"])
    return df, c.origen


def calcular(df: pd.DataFrame) -> dict[str, pd.DataFrame | dict]:
    pedidos = df.groupby("pedido")["valor_neto"].sum()
    kpis = {
        "Ventas netas (PEN)": round(df["valor_neto"].sum(), 2),
        "Pedidos": int(df["pedido"].nunique()),
        "Clientes con compra": int(df["cliente"].nunique()),
        "Ticket promedio (PEN)": round(pedidos.mean(), 2),
        "Unidades vendidas": int(df["cantidad"].sum()),
    }
    mensual = (df.assign(mes=df["fecha"].dt.to_period("M").astype(str))
                 .groupby("mes").agg(ventas=("valor_neto", "sum"), pedidos=("pedido", "nunique"))
                 .reset_index())
    top = (df.groupby(["cliente", "nombre_cliente", "ciudad"], as_index=False)["valor_neto"].sum()
             .sort_values("valor_neto", ascending=False).head(10).reset_index(drop=True))
    top["participacion_%"] = (100 * top["valor_neto"] / df["valor_neto"].sum()).round(1)
    grupo = (df.groupby("descripcion_grupo", as_index=False)["valor_neto"].sum()
               .sort_values("valor_neto", ascending=False).reset_index(drop=True))
    grupo["participacion_%"] = (100 * grupo["valor_neto"] / df["valor_neto"].sum()).round(1)
    return {"kpis": kpis, "mensual": mensual, "top": top, "grupo": grupo}


def _soles(x, _=None) -> str:
    if abs(x) >= 1_000_000:
        return f"S/ {x / 1_000_000:,.1f} M"
    return f"S/ {x / 1000:,.0f} mil"


def _estilo(ax, titulo: str) -> None:
    ax.set_title(titulo, loc="left", fontsize=13, color=TEXTO, pad=12)
    for lado in ("top", "right", "left"):
        ax.spines[lado].set_visible(False)
    ax.spines["bottom"].set_color(GRILLA)
    ax.tick_params(colors=TEXTO_SUAVE, labelsize=9, length=0)
    ax.set_axisbelow(True)


def graficar(res: dict, carpeta: Path) -> list[Path]:
    carpeta.mkdir(parents=True, exist_ok=True)
    archivos = []

    m = res["mensual"]
    fig, ax = plt.subplots(figsize=(9, 4.2), dpi=120)
    ax.plot(m["mes"], m["ventas"], color=AZUL, linewidth=2, marker="o", markersize=4)
    ax.yaxis.set_major_formatter(FuncFormatter(_soles))
    ax.grid(axis="y", color=GRILLA, linewidth=0.8)
    ax.set_ylim(0, m["ventas"].max() * 1.15)
    ax.tick_params(axis="x", rotation=45)
    pico = m.loc[m["ventas"].idxmax()]
    ax.annotate(f"{pico['mes']}: {_soles(pico['ventas'])}", (pico["mes"], pico["ventas"]),
                xytext=(0, 10), textcoords="offset points", ha="center", fontsize=9, color=TEXTO)
    _estilo(ax, "Ventas netas por mes")
    fig.tight_layout()
    archivos.append(carpeta / "ventas_mensuales.png")
    fig.savefig(archivos[-1], facecolor="white")
    plt.close(fig)

    t = res["top"].iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 4.8), dpi=120)
    ax.barh(t["nombre_cliente"], t["valor_neto"], color=AZUL, height=0.6)
    for y, (v, p) in enumerate(zip(t["valor_neto"], t["participacion_%"])):
        ax.text(v, y, f"  {_soles(v)} ({p}%)", va="center", fontsize=8.5, color=TEXTO)
    ax.xaxis.set_major_formatter(FuncFormatter(_soles))
    ax.set_xlim(0, t["valor_neto"].max() * 1.3)
    ax.grid(axis="x", color=GRILLA, linewidth=0.8)
    _estilo(ax, "Top 10 clientes por ventas netas")
    fig.tight_layout()
    archivos.append(carpeta / "top_clientes.png")
    fig.savefig(archivos[-1], facecolor="white")
    plt.close(fig)

    g = res["grupo"].iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 3.6), dpi=120)
    ax.barh(g["descripcion_grupo"], g["valor_neto"], color=AZUL, height=0.55)
    for y, (v, p) in enumerate(zip(g["valor_neto"], g["participacion_%"])):
        ax.text(v, y, f"  {p}%", va="center", fontsize=9, color=TEXTO)
    ax.xaxis.set_major_formatter(FuncFormatter(_soles))
    ax.set_xlim(0, g["valor_neto"].max() * 1.15)
    ax.grid(axis="x", color=GRILLA, linewidth=0.8)
    _estilo(ax, "Ventas netas por grupo de artículos")
    fig.tight_layout()
    archivos.append(carpeta / "ventas_por_grupo.png")
    fig.savefig(archivos[-1], facecolor="white")
    plt.close(fig)
    return archivos


def guardar(df: pd.DataFrame, res: dict, origen: str, desde: date, hasta: date) -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    resumen = pd.DataFrame(
        [("Origen de datos", origen), ("Periodo", f"{desde} a {hasta}")]
        + [(k, v) for k, v in res["kpis"].items()], columns=["Indicador", "Valor"])
    detalle = df.assign(fecha=df["fecha"].dt.date)
    with pd.ExcelWriter(SALIDA / "reporte_ventas.xlsx", engine="openpyxl") as xls:
        resumen.to_excel(xls, sheet_name="Resumen", index=False)
        res["mensual"].to_excel(xls, sheet_name="Ventas_mensuales", index=False)
        res["top"].to_excel(xls, sheet_name="Top_clientes", index=False)
        res["grupo"].to_excel(xls, sheet_name="Por_grupo", index=False)
        detalle.to_excel(xls, sheet_name="Detalle", index=False)
        for hoja in xls.book.worksheets:  # ancho de columnas legible
            for col in hoja.columns:
                ancho = max(len(str(c.value)) if c.value is not None else 0 for c in col[:200])
                hoja.column_dimensions[col[0].column_letter].width = min(max(ancho + 2, 10), 45)

    k = res["kpis"]
    mejor = res["mensual"].loc[res["mensual"]["ventas"].idxmax()]
    lineas = [
        "# Resumen del reporte de ventas", "",
        f"- Origen de datos: {origen}",
        f"- Periodo: {desde} a {hasta}", "",
        "| Indicador | Valor |", "|---|---:|",
        f"| Ventas netas | S/ {k['Ventas netas (PEN)']:,.2f} |",
        f"| Pedidos | {k['Pedidos']:,} |",
        f"| Clientes con compra | {k['Clientes con compra']:,} |",
        f"| Ticket promedio | S/ {k['Ticket promedio (PEN)']:,.2f} |",
        f"| Unidades vendidas | {k['Unidades vendidas']:,} |", "",
        f"- Mes con más ventas: {mejor['mes']} (S/ {mejor['ventas']:,.2f})",
        f"- Cliente principal: {res['top'].loc[0, 'nombre_cliente']} "
        f"({res['top'].loc[0, 'participacion_%']}% de las ventas)",
        f"- Los 10 clientes principales suman {res['top']['participacion_%'].sum():.1f}% de las ventas",
        f"- Grupo con más ventas: {res['grupo'].loc[0, 'descripcion_grupo']} "
        f"({res['grupo'].loc[0, 'participacion_%']}%)", "",
    ]
    (SALIDA / "resumen.md").write_text("\n".join(lineas), encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(description="Reporte automático de ventas desde SAP HANA")
    p.add_argument("--desde", default="2025-01-01", help="Fecha inicial AAAA-MM-DD")
    p.add_argument("--hasta", default="2026-06-30", help="Fecha final AAAA-MM-DD")
    a = p.parse_args()
    desde = datetime.strptime(a.desde, "%Y-%m-%d").date()
    hasta = datetime.strptime(a.hasta, "%Y-%m-%d").date()

    df, origen = extraer(desde, hasta)
    if df.empty:
        raise SystemExit("La consulta no devolvió filas. Revisa fechas, mandante y tipo de pedido.")
    res = calcular(df)
    graficar(res, SALIDA / "img")
    guardar(df, res, origen, desde, hasta)
    print(f"Origen: {origen} | filas extraídas: {len(df):,}")
    for k, v in res["kpis"].items():
        print(f"  {k}: {v:,}")
    print(f"Reporte listo en {SALIDA.relative_to(RAIZ)}/")


if __name__ == "__main__":
    main()
