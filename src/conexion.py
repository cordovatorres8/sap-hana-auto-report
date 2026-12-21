"""Conexión a SAP HANA o a la base demo local (SQLite).

Si defines las variables de entorno SAP_HANA_HOST, SAP_HANA_PORT,
SAP_HANA_USER y SAP_HANA_PASSWORD, el script se conecta a tu SAP HANA real
con la librería oficial hdbcli. Si no, usa la base demo data/sap_demo.db,
que imita las tablas estándar de ventas de SAP (VBAK, VBAP, KNA1, MARA, MAKT, T023T).
"""
from __future__ import annotations

import os
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE_DEMO = RAIZ / "data" / "sap_demo.db"
VARIABLES_HANA = ("SAP_HANA_HOST", "SAP_HANA_PORT", "SAP_HANA_USER", "SAP_HANA_PASSWORD")


@dataclass
class Conexion:
    conn: object          # objeto DB-API 2.0 (hdbcli o sqlite3)
    origen: str           # "SAP HANA" o "Demo SQLite"
    prefijo_esquema: str  # por ejemplo '"SAPHANADB".' en HANA, vacío en la demo


def cargar_env(ruta: Path = RAIZ / ".env") -> None:
    """Lee un archivo .env simple (CLAVE=valor) sin pisar variables ya definidas."""
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


def hana_configurado() -> bool:
    return all(os.environ.get(v) for v in VARIABLES_HANA)


def _prefijo(esquema: str) -> str:
    if not esquema:
        return ""
    # Solo letras, números y guion bajo: evita inyectar SQL por el nombre del esquema.
    if not re.fullmatch(r"[A-Za-z0-9_]+", esquema):
        raise ValueError(f"Nombre de esquema no válido: {esquema!r}")
    return f'"{esquema}".'


def conectar() -> Conexion:
    cargar_env()
    if hana_configurado():
        try:
            from hdbcli import dbapi  # pip install hdbcli
        except ImportError as exc:
            raise SystemExit(
                "Definiste las variables de SAP HANA pero falta la librería hdbcli.\n"
                "Instálala con: pip install -r requirements-sap.txt"
            ) from exc
        try:
            conn = dbapi.connect(
                address=os.environ["SAP_HANA_HOST"],
                port=int(os.environ["SAP_HANA_PORT"]),
                user=os.environ["SAP_HANA_USER"],
                password=os.environ["SAP_HANA_PASSWORD"],
                encrypt=os.environ.get("SAP_HANA_ENCRYPT", "true").lower() == "true",
                sslValidateCertificate=os.environ.get("SAP_HANA_VALIDAR_CERT", "true").lower() == "true",
            )
        except dbapi.Error as exc:
            raise SystemExit(
                f"No se pudo conectar a SAP HANA en {os.environ['SAP_HANA_HOST']}:"
                f"{os.environ['SAP_HANA_PORT']}.\nDetalle: {exc}\n"
                "Revisa host, puerto, usuario, VPN y certificados."
            ) from exc
        return Conexion(conn, "SAP HANA", _prefijo(os.environ.get("SAP_HANA_SCHEMA", "")))

    if not BASE_DEMO.exists():
        raise SystemExit(
            "No hay conexión a SAP HANA configurada y no existe la base demo.\n"
            "Créala primero con: python src/crear_base_demo.py"
        )
    return Conexion(sqlite3.connect(BASE_DEMO), "Demo SQLite", "")
