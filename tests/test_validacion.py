# -*- coding: utf-8 -*-
"""Tests de la validación de los umbrales de β (F8)."""
import os
import sys

import pytest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
sys.path.insert(0, AQUI)
import historico as H  # noqa: E402
import nucleo_fugas as nf  # noqa: E402
import validacion as va  # noqa: E402
import test_sesion_historico as TS  # noqa: E402


def test_relacion_beta_fraccion_y_su_inversa():
    for n in (0.5, 1.0, 1.5):
        assert va.beta_de_fraccion(1.0, n) == pytest.approx(0.0)
        assert va.beta_de_fraccion(0.0, n) == pytest.approx(-n)
        for phi in (0.2, 0.5, 0.9):
            b = va.beta_de_fraccion(phi, n)
            assert va.fraccion_fuga(b, n) == pytest.approx(phi)
            assert va.exponente_de(b, phi) == pytest.approx(n)
    # significado de los umbrales por defecto con n = 1
    assert va.PHI_FUGA == pytest.approx(0.88, abs=0.005) and va.PHI_DESGAS == pytest.approx(0.54, abs=0.005)
    assert va.umbrales_equivalentes(1.0) == pytest.approx((nf.CONFIG_DEFECTO["beta_fuga"],
                                                           nf.CONFIG_DEFECTO["beta_desgas"]))
    # con n = 0,5 una desgasificación pura no llega a -0,6
    assert va.fraccion_fuga(-0.6, 0.5) < 0


@pytest.mark.parametrize("phi,n", [(0.0, 1.0), (0.8, 1.0), (0.5, 0.5), (0.9, 1.5)])
def test_el_programa_mide_el_beta_previsto(phi, n):
    reg, i0, i1, L = va.registro_sintetico(phi, n, 24, semilla=7)
    r = nf.analizar(reg, "P", i0=i0, i1=i1, con_modelos=False)
    assert r.beta == pytest.approx(va.beta_de_fraccion(phi, n), abs=max(0.08, 3 * r.beta_sig))
    assert r.cota_L >= L


def test_simulacion_pequena():
    filas = va.simular(fracciones=(0.0, 1.0), exponentes=(1.0,), duraciones_h=(24,), repeticiones=2)
    res = va.resumen_simulacion(filas)
    assert res["n_sim"] == 4
    assert res["pct"][(1.0, 24, 1.0)].get("FUGA DOMINANTE") == 100
    assert res["pct"][(1.0, 24, 0.0)].get("DESGASIFICACIÓN DOMINANTE") == 100


def test_fraccion_real_segun_referencia():
    base = {"volumen_L": 100.0, "s_final": 1e-7}
    assert va.fraccion_real({**base, "referencia": {"tipo": "estanco_helio"}}) == (0.0, 0.0)
    f = va.fraccion_real({**base, "referencia": {"tipo": "fuga_calibrada", "q_mbar_l_s": 5e-6}})
    assert f == pytest.approx((0.5, 0.5))
    fmin, fmax = va.fraccion_real({**base, "referencia": {"tipo": "fuga_helio", "q_mbar_l_s": 5e-6}})
    assert fmin == pytest.approx(0.5 / nf.FACTOR_HE_MOLECULAR) and fmax == pytest.approx(0.5 / nf.FACTOR_HE_VISCOSO)
    assert va.fraccion_real({"referencia": {"tipo": "fuga_helio", "q_mbar_l_s": 5e-6}}) == (None, None)  # sin volumen


def test_validacion_con_referencias_estima_n():
    """Ensayos sintéticos con n = 0,7 conocido: la validación debe recuperar n y proponer umbrales."""
    n_real, ens = 0.7, []
    for k, phi in enumerate((0.2, 0.5, 0.7, 0.3)):
        b = va.beta_de_fraccion(phi, n_real)
        ens.append({"ensayo": f"e{k}", "cierre": f"2026-0{k + 1}-01 10:00:00", "beta": b, "volumen_L": 100.0,
                    "s_final": 1e-7, "cota_L": 1.1e-7, "clasificacion": "MIXTO / NO CONCLUYENTE",
                    "referencia": {"tipo": "fuga_calibrada", "q_mbar_l_s": phi * 1e-5}})
    ens.append({"ensayo": "est", "cierre": "2026-06-01", "beta": -0.9, "clasificacion": "DESGASIFICACIÓN DOMINANTE",
                "referencia": {"tipo": "estanco_helio"}})
    v = va.validar_referencias([{"criostato": "X", "ensayos": ens}])
    assert v["n_efectivo"] == pytest.approx(n_real, abs=1e-6)
    bf, bd = v["umbrales_equivalentes"]
    assert bf == pytest.approx(va.beta_de_fraccion(va.PHI_FUGA, n_real))
    assert v["cota_falla"] == 0
    assert next(f for f in v["filas"] if f["ensayo"] == "est")["estado"] == "coherente"
    texto = va.texto_validacion(v)
    assert "n efectivo estimado" in texto and "0.70" in texto


def test_referencia_en_el_historico_se_conserva(tmp_path):
    carpeta = str(tmp_path / "hist")
    _, _, _, r = TS._analizado(tmp_path, "ref", lambda t: 1e-7 * t)
    H.anadir(carpeta, "C", [H.registro(r, "C", "uno")])
    k = H.clave(H.leer(carpeta, "C")["ensayos"][0])
    assert H.marcar_referencia(carpeta, "C", [k], "fuga_calibrada", 1e-5, "fuga de 1e-5 en la brida") == 1
    H.anadir(carpeta, "C", [H.registro(r, "C", "uno (otra vez)")])          # actualizar no borra la referencia
    e = H.leer(carpeta, "C")["ensayos"][0]
    assert e["ensayo"] == "uno (otra vez)" and e["referencia"]["tipo"] == "fuga_calibrada"
    assert e["referencia"]["q_mbar_l_s"] == 1e-5
    v = va.validar_referencias(H.todos(carpeta))
    assert len(v["filas"]) == 1 and v["filas"][0]["cota_cubre"] in (True, False)
    H.marcar_referencia(carpeta, "C", [k], "")
    assert H.leer(carpeta, "C")["ensayos"][0]["referencia"] is None
