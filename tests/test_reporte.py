"""Pruebas rápidas: corre con `python -m pytest -q` después de crear la base demo."""
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import conexion  # noqa: E402
from generar_reporte import calcular, extraer  # noqa: E402


@pytest.fixture(scope="module")
def datos():
    if not conexion.BASE_DEMO.exists():
        pytest.skip("Primero ejecuta: python src/crear_base_demo.py")
    # Las pruebas siempre usan la base demo, aunque tengas un .env con tu SAP HANA.
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(conexion, "hana_configurado", lambda: False)
        yield extraer(date(2025, 1, 1), date(2026, 6, 30))


def test_usa_la_demo_sin_variables_de_hana(datos):
    _, origen = datos
    assert origen == "Demo SQLite"


def test_total_cuadra_con_sap(datos):
    """La suma del reporte debe ser igual a la suma de VBAP para pedidos TA del periodo."""
    df, _ = datos
    with sqlite3.connect(conexion.BASE_DEMO) as conn:
        total_sql = conn.execute(
            "SELECT SUM(p.NETWR) FROM VBAP p JOIN VBAK k ON k.MANDT = p.MANDT AND k.VBELN = p.VBELN "
            "WHERE k.AUART = 'TA' AND k.ERDAT BETWEEN '20250101' AND '20260630'").fetchone()[0]
    assert df["valor_neto"].sum() == pytest.approx(total_sql, abs=0.01)


def test_cabecera_cuadra_con_posiciones():
    """En SAP, VBAK.NETWR es la suma de VBAP.NETWR del mismo pedido."""
    with sqlite3.connect(conexion.BASE_DEMO) as conn:
        diferencias = conn.execute(
            "SELECT COUNT(*) FROM VBAK k JOIN (SELECT MANDT, VBELN, SUM(NETWR) s FROM VBAP "
            "GROUP BY MANDT, VBELN) p ON p.MANDT = k.MANDT AND p.VBELN = k.VBELN "
            "WHERE ABS(k.NETWR - p.s) > 0.05").fetchone()[0]
    assert diferencias == 0


def test_indicadores(datos):
    df, _ = datos
    res = calcular(df)
    assert res["kpis"]["Pedidos"] == df["pedido"].nunique()
    assert res["mensual"]["ventas"].sum() == pytest.approx(df["valor_neto"].sum())
    assert res["grupo"]["participacion_%"].sum() == pytest.approx(100, abs=0.5)


def test_esquema_invalido_se_rechaza():
    with pytest.raises(ValueError):
        conexion._prefijo('SAPHANADB"; DROP TABLE VBAK; --')
    assert conexion._prefijo("SAPHANADB") == '"SAPHANADB".'
