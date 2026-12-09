# -*- coding: utf-8 -*-
"""Tests del modo por lotes (F4)."""
import csv
import os
import sys
from datetime import datetime, timedelta


AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
sys.path.insert(0, AQUI)
import lote  # noqa: E402
import test_nucleo as T  # noqa: E402


def _temperaturas(ruta, horas=27):
    t0 = datetime(2026, 1, 1, 8, 0, 0)
    with open(ruta, "w", encoding="cp1252") as f:
        f.write("Subsystem or prototype:  CryoMonitor\n\n                                      COM3 T1          COM3 T2\n")
        f.write("Seconds   Date          Local time    Temp1(K)         Temp2(K)\n")
        for i in range(int(horas * 3600 / 60)):
            t = t0 + timedelta(seconds=60 * i)
            f.write(f"{60 * i + 1:<10}{t:%d/%m/%Y}    {t.hour}:{t:%M:%S}       295,0{i % 3}           296,10\n")


def _carpeta(tmp_path):
    d = tmp_path / "registros"
    d.mkdir()
    T.caso(d, "fuga", lambda t: 1e-7 * t)
    T.caso(d, "desgas", lambda t: 0.02 * (1 - (1 + t / 1800) ** -0.3), semilla=3)
    _temperaturas(d / "temps.txt")
    (d / "notas.txt").write_text("esto no es un registro\n", encoding="utf-8")
    return d


def test_lote_completo(tmp_path):
    d = _carpeta(tmp_path)
    codigo, resumen = lote.ejecutar([str(d), "--volumen", "100", "--qadm", "1e-5", "--pobj", "0,1",
                                     "--idioma", "en", "--sin-modelos"], log=lambda m: None)
    assert codigo == 0, resumen
    sal = d / lote.CARPETA_SALIDA
    pdfs = list(sal.glob("Informe_lote_*_EN.pdf"))
    csvs = list(sal.glob("Resumen_lote_*.csv"))
    logs = list(sal.glob("Registro_lote_*.txt"))
    assert len(pdfs) == 1 and pdfs[0].stat().st_size > 20000
    assert len(csvs) == 1 and len(logs) == 1
    with open(csvs[0], encoding="utf-8-sig") as f:
        filas = list(csv.reader(f, delimiter=";"))
    cab = filas[0]
    assert len(filas) == 3                                     # cabecera + 2 ensayos
    datos = {r[cab.index("Fichero")]: r for r in filas[1:]}
    assert datos["fuga.txt"][cab.index("Diagnóstico")] == "FUGA DOMINANTE"
    assert datos["desgas.txt"][cab.index("Diagnóstico")] == "DESGASIFICACIÓN DOMINANTE"
    assert datos["fuga.txt"][cab.index("Tiempo hasta presión objetivo (h)")] != ""
    registro = logs[0].read_text(encoding="utf-8")
    assert "notas.txt" in registro and "Temperaturas: temps.txt" in registro
    # una segunda pasada no lee los resultados de la primera
    codigo2, _ = lote.ejecutar([str(d), "--sin-modelos", "--sin-pdf"], log=lambda m: None)
    assert codigo2 == 0
    assert len(list(sal.glob("Resumen_lote_*.csv"))) >= 1


def test_lote_lee_ini_y_argumentos_mandan(tmp_path):
    d = _carpeta(tmp_path)
    (d / lote.FICHERO_INI).write_text(
        "[criostato]\nvolumen_L = 140\nq_admisible = 1,5e-6\n[analisis]\nidioma = en\nmodelos = no\n",
        encoding="utf-8")
    op = lote.opciones([str(d)])
    assert op["criterio"].volumen_L == 140 and op["criterio"].q_admisible == 1.5e-6
    assert op["idioma"] == "en" and op["con_modelos"] is False
    op2 = lote.opciones([str(d), "--volumen", "90", "--idioma", "es"])
    assert op2["criterio"].volumen_L == 90 and op2["idioma"] == "es"


def test_lote_sin_ensayos(tmp_path):
    d = tmp_path / "vacia"
    d.mkdir()
    (d / "x.txt").write_text("nada\n", encoding="utf-8")
    codigo, _ = lote.ejecutar([str(d)], log=lambda m: None)
    assert codigo == 1
    assert list((d / lote.CARPETA_SALIDA).glob("Registro_lote_*.txt"))


def test_qadm_sin_volumen_da_error(tmp_path):
    d = _carpeta(tmp_path)
    try:
        lote.opciones([str(d), "--qadm", "1e-6"])
        assert False, "debía fallar"
    except ValueError as ex:
        assert "volumen" in str(ex)
