# -*- coding: utf-8 -*-
"""Tests de sesiones e histórico por criostato (F3)."""
import json
import os
import shutil
import sys

import pytest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
sys.path.insert(0, AQUI)
import historico as H  # noqa: E402
import lote  # noqa: E402
import nucleo_fugas as nf  # noqa: E402
import sesion as S  # noqa: E402
import test_nucleo as T  # noqa: E402


def _analizado(d, nombre, subida, semilla=0, **kw):
    ruta, _ = T.caso(d, nombre, subida, semilla=semilla, **kw)
    reg = nf.leer_registro(ruta)
    a, b, vs = nf.ensayos_en_registro(reg)
    r = nf.analizar(reg, a, i0=vs[0].i0, i1=vs[0].i1, sensor_ref=b, ventana_detectada=vs[0],
                    criterio=nf.Criterio(100, 0.1, 1e-5), con_modelos=False)
    return ruta, reg, vs[0], r


# ---------------------------------------------------------------- histórico
def test_historico_anadir_actualizar_quitar_y_csv(tmp_path):
    carpeta = str(tmp_path / "hist")
    _, _, _, r1 = _analizado(tmp_path, "c1", lambda t: 1e-7 * t)
    _, _, _, r2 = _analizado(tmp_path, "c2", lambda t: 0.02 * (1 - (1 + t / 1800) ** -0.3), semilla=2)
    n, a = H.anadir(carpeta, "EMCTS", [H.registro(r1, "EMCTS", "uno"), H.registro(r2, "EMCTS", "dos")])
    assert (n, a) == (2, 0)
    n, a = H.anadir(carpeta, "EMCTS", [H.registro(r1, "EMCTS", "uno (repetido)", "obs")])
    assert (n, a) == (0, 1)                                  # mismo SHA y cierre: se actualiza
    h = H.leer(carpeta, "EMCTS")
    assert len(h["ensayos"]) == 2 and h["ensayos"][0]["observaciones"] in ("obs", "")
    assert {e["ensayo"] for e in h["ensayos"]} == {"uno (repetido)", "dos"}
    e = next(e for e in h["ensayos"] if e["ensayo"] == "dos")
    assert e["clasificacion"] == "DESGASIFICACIÓN DOMINANTE" and len(e["pend"]["s"]) > 5
    json.dumps(h, allow_nan=False)                           # sin NaN: JSON válido para cualquier lector
    assert H.listar_criostatos(carpeta) == ["EMCTS"]
    csv = tmp_path / "h.csv"
    H.exportar_csv(h, str(csv))
    lineas = csv.read_text(encoding="utf-8-sig").splitlines()
    assert len(lineas) == 4 and lineas[1].startswith("Cierre;Ensayo")
    assert H.quitar(carpeta, "EMCTS", [H.clave(e)]) == 1
    assert len(H.leer(carpeta, "EMCTS")["ensayos"]) == 1


def test_historico_nombre_de_fichero_seguro(tmp_path):
    assert H.nombre_fichero("Criostato 1 / HARMONI: pre-óptica") == "Criostato 1 _ HARMONI_ pre-óptica.historico.json"
    assert H.nombre_fichero("../../x") == "x.historico.json"
    assert H.nombre_fichero("   ") == "criostato.historico.json"


def test_historico_no_lee_otros_json(tmp_path):
    (tmp_path / "otro.historico.json").write_text('{"formato": "otra cosa"}', encoding="utf-8")
    with pytest.raises(ValueError):
        H.leer(str(tmp_path), "otro")
    assert H.listar_criostatos(str(tmp_path)) == []


# ---------------------------------------------------------------- sesión
def _sesion(tmp_path):
    d = tmp_path / "campaña"
    d.mkdir()
    ruta, reg, v, _ = _analizado(d, "fuga", lambda t: 1e-7 * t)
    es = S.EnsayoSesion("Ensayo A", ruta, reg.sha256, "Press1(P)", "Press2(P)", "mbar",
                        S.fecha_de_indice(reg, v.i0), S.fecha_de_indice(reg, v.i1), True, "nota",
                        campos={"vol": "100", "qadm": "1e-5", "criostato": "EMCTS"})
    manual = S.EnsayoSesion("Ensayo B", ruta, reg.sha256, "Press1(P)", "Press2(P)", "mbar",
                            S.fecha_de_indice(reg, v.i0 + 30), S.fecha_de_indice(reg, v.i1 - 30), False)
    ses = d / "campaña.fugas"
    S.guardar(str(ses), [es, manual], {"criostato": "EMCTS"})
    return d, ses, reg, v


def test_sesion_ida_y_vuelta(tmp_path):
    d, ses, reg, v = _sesion(tmp_path)
    abiertos, extra, avisos = S.abrir(str(ses))
    assert avisos == [] and extra["criostato"] == "EMCTS"
    a, b = abiertos
    assert (a.i0, a.i1) == (v.i0, v.i1) and a.ventana_det is not None and a.spec.auto
    assert (b.i0, b.i1) == (v.i0 + 30, v.i1 - 30) and b.ventana_det is None and not b.spec.auto
    assert a.reg is b.reg                                    # mismo fichero, mismo registro
    assert a.spec.campos["vol"] == "100"


def test_sesion_carpeta_movida_y_fichero_cambiado(tmp_path):
    d, ses, reg, v = _sesion(tmp_path)
    nueva = tmp_path / "otro_sitio"
    shutil.move(str(d), str(nueva))
    abiertos, _, avisos = S.abrir(str(nueva / "campaña.fugas"))
    assert len(abiertos) == 2 and avisos == []               # encontrado por la ruta relativa
    f = nueva / "fuga.txt"
    f.write_text(f.read_text(encoding="cp1252") + "\n", encoding="cp1252")
    _, _, avisos = S.abrir(str(nueva / "campaña.fugas"))
    assert any("ha cambiado" in a for a in avisos)
    os.remove(f)
    abiertos, _, avisos = S.abrir(str(nueva / "campaña.fugas"))
    assert abiertos == [] and any("no se encuentra" in a for a in avisos)


def test_sesion_de_otro_formato(tmp_path):
    p = tmp_path / "x.fugas"
    p.write_text('{"formato": "otra"}', encoding="utf-8")
    with pytest.raises(ValueError):
        S.leer(str(p))


# ---------------------------------------------------------------- lote + histórico
def test_lote_anade_al_historico(tmp_path):
    d = tmp_path / "reg"
    d.mkdir()
    T.caso(d, "fuga", lambda t: 1e-7 * t)
    carpeta = str(tmp_path / "hist")
    codigo, _ = lote.ejecutar([str(d), "--criostato", "Criostato X", "--historico-dir", carpeta,
                               "--sin-modelos", "--sin-pdf"], log=lambda m: None)
    assert codigo == 0
    h = H.leer(carpeta, "Criostato X")
    assert len(h["ensayos"]) == 1 and h["ensayos"][0]["clasificacion"] == "FUGA DOMINANTE"
    lote.ejecutar([str(d), "--criostato", "Criostato X", "--historico-dir", carpeta, "--sin-modelos", "--sin-pdf"],
                  log=lambda m: None)
    assert len(H.leer(carpeta, "Criostato X")["ensayos"]) == 1   # repetir el lote no duplica
