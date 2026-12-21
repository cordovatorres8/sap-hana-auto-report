"""Crea una base SQLite que imita las tablas de ventas de SAP (datos de prueba).

Tablas: KNA1 (clientes), MARA (materiales), MAKT (textos de material),
T023T (textos de grupo de artículos), VBAK (cabecera de pedido) y VBAP (posiciones).
Los datos son inventados y reproducibles (semilla fija). También se guardan en
data/tablas/*.csv para que puedas verlos sin abrir la base.
"""
from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
BASE = RAIZ / "data" / "sap_demo.db"
CARPETA_CSV = RAIZ / "data" / "tablas"
MANDANTE = "100"
SEMILLA = 42

CIUDADES = ["LIMA", "AREQUIPA", "TRUJILLO", "CHICLAYO", "PIURA", "CUSCO", "HUANCAYO", "ICA"]
PESO_CIUDAD = [45, 12, 10, 8, 8, 7, 5, 5]
PREFIJOS = ["Comercial", "Distribuidora", "Inversiones", "Minimarket", "Bodega", "Corporación"]
NUCLEOS = ["Andina", "del Pacífico", "Los Olivos", "San Martín", "El Sol", "Norte", "Sur",
           "Central", "Santa Rosa", "Huallaga", "Misti", "Chavín", "Paracas", "Amazonas"]
GRUPOS = {
    "ABARR": ("Abarrotes", ["Arroz extra 5 kg", "Azúcar rubia 1 kg", "Aceite vegetal 1 L",
                            "Fideo spaghetti 500 g", "Lenteja 500 g", "Avena 900 g",
                            "Atún en aceite 170 g", "Leche evaporada 400 g"], (4, 30)),
    "BEBID": ("Bebidas", ["Agua mineral 625 ml", "Gaseosa 1.5 L", "Néctar de durazno 1 L",
                          "Bebida rehidratante 500 ml", "Café instantáneo 180 g",
                          "Infusión de manzanilla x25"], (2, 18)),
    "LIMPZ": ("Limpieza", ["Detergente 2 kg", "Lejía 1 L", "Lavavajilla 900 g",
                           "Limpiatodo 900 ml", "Papel higiénico x24", "Bolsas de basura x10"], (5, 45)),
    "CUIDP": ("Cuidado personal", ["Jabón de tocador x3", "Shampoo 750 ml", "Pasta dental 90 g",
                                   "Desodorante 150 ml", "Crema corporal 400 ml"], (6, 35)),
    "SNACK": ("Snacks y dulces", ["Galletas de soda x6", "Chocolate 100 g", "Papas fritas 150 g",
                                  "Caramelos x100", "Barra de cereal x6"], (3, 20)),
}


def crear_tablas() -> dict[str, pd.DataFrame]:
    rnd = random.Random(SEMILLA)

    # KNA1: maestro de clientes
    clientes = []
    for i in range(1, 121):
        nombre = f"{rnd.choice(PREFIJOS)} {rnd.choice(NUCLEOS)} {i:03d} S.A.C."
        ciudad = rnd.choices(CIUDADES, PESO_CIUDAD)[0]
        clientes.append({"MANDT": MANDANTE, "KUNNR": f"{100000 + i:010d}", "NAME1": nombre,
                         "ORT01": ciudad, "LAND1": "PE"})
    kna1 = pd.DataFrame(clientes)
    # Unos pocos clientes grandes compran mucho más (como en la vida real)
    peso_cliente = [rnd.paretovariate(1.6) for _ in clientes]

    # MARA, MAKT y T023T: materiales, sus textos y textos de grupo
    mara, makt, t023t, precios = [], [], [], {}
    n = 0
    for matkl, (texto_grupo, productos, (pmin, pmax)) in GRUPOS.items():
        t023t.append({"MANDT": MANDANTE, "SPRAS": "S", "MATKL": matkl, "WGBEZ": texto_grupo})
        for producto in productos:
            n += 1
            matnr = f"MAT-{n:04d}"
            mara.append({"MANDT": MANDANTE, "MATNR": matnr, "MTART": "HAWA", "MATKL": matkl})
            makt.append({"MANDT": MANDANTE, "MATNR": matnr, "SPRAS": "S", "MAKTX": producto})
            precios[matnr] = round(rnd.uniform(pmin, pmax), 2)
    materiales = list(precios)

    # VBAK y VBAP: pedidos de venta de ene-2025 a jun-2026
    vbak, vbap = [], []
    inicio, fin = date(2025, 1, 1), date(2026, 6, 30)
    numero = 1000000
    dia = inicio
    while dia <= fin:
        meses = (dia.year - 2025) * 12 + dia.month - 1
        tendencia = 1 + 0.02 * meses                      # crecimiento suave
        estacion = 1.35 if dia.month == 12 else (1.15 if dia.month == 7 else 1.0)
        laborable = 0.4 if dia.weekday() == 6 else 1.0    # domingos vende menos
        pedidos_dia = max(0, round(rnd.gauss(6 * tendencia * estacion * laborable, 1.5)))
        for _ in range(pedidos_dia):
            numero += 1
            vbeln = f"{numero:010d}"
            cliente = rnd.choices(clientes, peso_cliente)[0]["KUNNR"]
            auart = "RE" if rnd.random() < 0.04 else "TA"  # TA = pedido estándar, RE = devolución
            total = 0.0
            for pos, matnr in enumerate(rnd.sample(materiales, rnd.randint(1, 5)), start=1):
                cantidad = rnd.randint(5, 120)
                valor = round(cantidad * precios[matnr] * rnd.uniform(0.92, 1.0), 2)
                total += valor
                vbap.append({"MANDT": MANDANTE, "VBELN": vbeln, "POSNR": f"{pos * 10:06d}",
                             "MATNR": matnr, "KWMENG": cantidad, "VRKME": "UN",
                             "NETWR": valor, "WAERK": "PEN"})
            vbak.append({"MANDT": MANDANTE, "VBELN": vbeln, "ERDAT": dia.strftime("%Y%m%d"),
                         "AUART": auart, "VKORG": "1000", "KUNNR": cliente,
                         "NETWR": round(total, 2), "WAERK": "PEN"})
        dia += timedelta(days=1)

    return {"KNA1": kna1, "MARA": pd.DataFrame(mara), "MAKT": pd.DataFrame(makt),
            "T023T": pd.DataFrame(t023t), "VBAK": pd.DataFrame(vbak), "VBAP": pd.DataFrame(vbap)}


def main() -> None:
    tablas = crear_tablas()
    BASE.parent.mkdir(parents=True, exist_ok=True)
    CARPETA_CSV.mkdir(parents=True, exist_ok=True)
    BASE.unlink(missing_ok=True)
    with sqlite3.connect(BASE) as conn:
        for nombre, df in tablas.items():
            df.to_sql(nombre, conn, index=False)
            df.to_csv(CARPETA_CSV / f"{nombre}.csv", index=False)
            print(f"{nombre:<6} {len(df):>6} filas")
    print(f"Base demo creada en {BASE.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
