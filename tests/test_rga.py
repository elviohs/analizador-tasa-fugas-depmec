# -*- coding: utf-8 -*-
"""Tests de la lectura del RGA (F9)."""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
sys.path.insert(0, AQUI)
import nucleo_fugas as nf  # noqa: E402
import rga  # noqa: E402
import test_nucleo as T  # noqa: E402

AIRE = {"28": "7,8e-9", "32": "1,9e-9", "40": "9e-11", "18": "1e-9", "14": "8e-10"}
AGUA = {"18": "6e-8", "17": "1,4e-8", "16": "8e-10", "28": "5e-9", "40": "4e-12", "2": "1e-8", "44": "1e-9"}


def test_lectura_de_picos():
    p = rga.leer_picos({"18": "2,1e-8", "28": "", "40": "x", "3": "1", "32": "-1", "notas": "QMS"})
    assert p == {18: 2.1e-8}


def test_firma_de_aire():
    firma, obs = rga.diagnostico(rga.leer_picos(AIRE))
    assert firma == "aire" and any(getattr(o, "clave", "") == "rga_aire" for o in obs)


def test_firma_de_agua_y_28_que_no_es_aire():
    firma, obs = rga.diagnostico(rga.leer_picos(AGUA))
    claves = {getattr(o, "clave", "") for o in obs}
    assert firma == "agua" and {"rga_agua", "rga_poco_ar"} <= claves


def test_helio_y_28_solo():
    firma, obs = rga.diagnostico({18: 1e-8, 4: 5e-10, 28: 2e-9})
    claves = {getattr(o, "clave", "") for o in obs}
    assert firma == "helio" and "rga_he" in claves and "rga_28_solo" in claves


def test_cruce_con_la_tendencia():
    assert rga.cruce_con_diagnostico("agua", "FUGA DOMINANTE").clave == "rga_x_fuga_sin_aire"
    assert rga.cruce_con_diagnostico("aire", "DESGASIFICACIÓN DOMINANTE").clave == "rga_x_aire_enmascarado"
    assert rga.cruce_con_diagnostico("aire", "FUGA DOMINANTE") is None
    assert rga.cruce_con_diagnostico("", "FUGA DOMINANTE", evaluable=False) is None   # sin 28/40: no se juzga


def test_analisis_con_rga_y_salidas(tmp_path):
    ruta, _ = T.caso(tmp_path, "desgas_rga", lambda t: 0.02 * (1 - (1 + t / 1800) ** -0.3))
    reg = nf.leer_registro(ruta)
    a, b, vs = nf.ensayos_en_registro(reg)
    r = nf.analizar(reg, a, i0=vs[0].i0, i1=vs[0].i1, sensor_ref=b, ventana_detectada=vs[0], con_modelos=False,
                    rga={**AIRE, "notas": "QMS 200, al final del ensayo"})
    assert r.clasificacion == "DESGASIFICACIÓN DOMINANTE"
    assert r.rga_firma == "aire" and r.rga[40] == 9e-11 and r.rga_notas.startswith("QMS")
    assert any(getattr(x, "clave", "") == "rga_x_aire_enmascarado" for x in r.avisos)
    assert any(getattr(x, "clave", "") == "rec_helio" for x in r.recomendaciones)
    texto = nf.resumen_texto(r)
    assert "RGA:" in texto and "firma: aire" in texto
    filas = dict(nf.filas_csv(r, "x"))
    assert filas["RGA firma"] == "aire" and filas["RGA m40"].startswith("9,0")
    import informe_pdf as ip
    pdf = tmp_path / "rga.pdf"
    ip.generar_informe_multi([ip.EnsayoInforme("Con RGA", r, reg)], str(pdf), lang="en")
    assert pdf.stat().st_size > 20000
    # sin RGA: columnas presentes y vacías
    r0 = nf.analizar(reg, a, i0=vs[0].i0, i1=vs[0].i1, sensor_ref=b, ventana_detectada=vs[0], con_modelos=False)
    f0 = dict(nf.filas_csv(r0, "x"))
    assert f0["RGA firma"] == "" and f0["RGA m28"] == "" and not r0.rga
