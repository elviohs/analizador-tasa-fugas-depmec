# -*- coding: utf-8 -*-
"""Validación de los umbrales de β (F8).

1. Significado físico. Si dP/dt = L + B·t^(-n) (fuga constante + desgasificación
   que decae con exponente n) y φ = L/(dP/dt) es la fracción de fuga AL FINAL,
   el exponente local en el instante final es -n·(1 - φ). El programa no mide β
   en un instante sino ajustado en la última media década [T/a, T], a = √10, donde
   hay más desgasificación que al final; su valor es (pendiente secante):
        β = -ln(φ + (1 - φ)·aⁿ) / ln a       ->     φ = (aⁿ - a^(-β)) / (aⁿ - 1)
   Con n = 1 (metales sin hornear, agua ∝ 1/t) los umbrales por defecto β ≥ -0,2
   y β ≤ -0,6 equivalen a φ ≥ 88 % y φ ≤ 54 %. Si la desgasificación decae más
   despacio (n = 0,5, limitada por difusión, ∝ 1/√t), una desgasificación pura da
   β = -0,5 y nunca llega a -0,6.

2. Simulación: registros sintéticos con fracción de fuga φ conocida, exponente n,
   duración, ruido y la cuantificación del CryoMonitor (3 cifras), analizados con
   el mismo núcleo. Mide cómo clasifica el programa y si la cota cubre la fuga.

3. Datos reales: los ensayos del histórico marcados con una referencia (fuga
   confirmada o medida con helio, estanco con helio, fuga calibrada) permiten
   calcular φ real, comparar con la clasificación y estimar el n efectivo del
   sistema; con él, los umbrales equivalentes (mismas fracciones 80 % / 40 %).
"""
from __future__ import annotations

import math
import os
from datetime import datetime
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

import nucleo_fugas as nf

REFERENCIAS = {
    "": "Sin referencia",
    "fuga_helio": "Fuga confirmada con helio",
    "estanco_helio": "Estanco con helio (sin fuga detectable)",
    "fuga_calibrada": "Fuga calibrada de valor conocido",
}
A = 10 ** 0.5     # la última media década, donde tendencia_beta ajusta β


# ---------------------------------------------------------------- 1. significado
def beta_de_fraccion(phi: float, n: float = 1.0, a: float = A) -> float:
    """β que mide el programa (ajuste en [T/a, T]) para una fracción de fuga final φ."""
    return -math.log(phi + (1 - phi) * a ** n) / math.log(a)


def fraccion_fuga(beta: float, n: float = 1.0, a: float = A) -> float:
    """Fracción de fuga al final que corresponde a un β medido (puede salir < 0: imposible con ese n)."""
    return (a ** n - a ** (-beta)) / (a ** n - 1)


def exponente_de(beta: float, phi: float, a: float = A) -> Optional[float]:
    """n que explica un β medido con una fracción de fuga φ conocida (None si no tiene solución)."""
    if phi >= 1 or beta >= 0:
        return None
    x = (a ** (-beta) - phi) / (1 - phi)
    return math.log(x) / math.log(a) if x > 1 else None


# fracciones que representan los umbrales por defecto con n = 1 (≈ 88 % y 54 %)
PHI_FUGA = fraccion_fuga(nf.CONFIG_DEFECTO["beta_fuga"], 1.0)
PHI_DESGAS = fraccion_fuga(nf.CONFIG_DEFECTO["beta_desgas"], 1.0)


def significado_umbrales(beta_fuga: float = nf.CONFIG_DEFECTO["beta_fuga"],
                         beta_desgas: float = nf.CONFIG_DEFECTO["beta_desgas"],
                         exponentes: Sequence[float] = (0.5, 1.0, 1.5)) -> List[Tuple[float, float, float]]:
    """[(n, φ con β = beta_fuga, φ con β = beta_desgas)]."""
    return [(n, fraccion_fuga(beta_fuga, n), fraccion_fuga(beta_desgas, n)) for n in exponentes]


def umbrales_equivalentes(n: float) -> Tuple[float, float]:
    """Umbrales de β que mantienen, para un exponente n, las fracciones que hoy representan con n = 1."""
    return beta_de_fraccion(PHI_FUGA, n), beta_de_fraccion(PHI_DESGAS, n)


# ---------------------------------------------------------------- 2. simulación
def registro_sintetico(phi: float, n: float, horas: float, ruido: float = 0.01, paso: float = 20.0,
                       t0: float = 600.0, r_final: float = 1e-7, p0: float = 1e-5, digitos: int = 3,
                       semilla: int = 0) -> Tuple[nf.Registro, int, int, float]:
    """Registro en memoria: 1 h de base y subida de `horas` con dP/dt(T) = r_final, de la
    que una fracción phi es fuga. Devuelve (registro, i0, i1, L)."""
    rng = np.random.default_rng(semilla)
    T = horas * 3600.0
    L = phi * r_final
    B = (1 - phi) * r_final * (T + t0) ** n
    t = np.arange(0.0, T + 3600.0 + paso / 2, paso)
    tr = np.clip(t - 3600.0, 0.0, None)
    if n == 1:
        des = B * np.log((tr + t0) / t0)
    else:
        des = B / (1 - n) * ((tr + t0) ** (1 - n) - t0 ** (1 - n))
    p = p0 + L * tr + des
    p = p * (1 + ruido * rng.standard_normal(len(p)))
    q = 10.0 ** (np.floor(np.log10(np.abs(p))) - (digitos - 1))      # cuantificación del CryoMonitor
    p = np.round(p / q) * q
    tiempo = np.datetime64("2026-01-01T08:00:00") + t.astype("timedelta64[s]")
    reg = nf.Registro(ruta="simulado", sha256="", meta={}, tiempo=tiempo, columnas={"P": p}, etiquetas={},
                      digitos=digitos)
    return reg, int(round(3600.0 / paso)), len(t) - 1, L


def simular(fracciones: Sequence[float] = tuple(np.round(np.linspace(0, 1, 11), 2)),
            exponentes: Sequence[float] = (0.5, 1.0, 1.5), duraciones_h: Sequence[float] = (12, 24, 48),
            repeticiones: int = 8, ruido: float = 0.01, semilla: int = 1,
            progreso: Optional[Callable[[int, int], None]] = None) -> List[Dict]:
    """Analiza registros sintéticos y devuelve una fila por simulación."""
    filas = []
    total = len(fracciones) * len(exponentes) * len(duraciones_h) * repeticiones
    k = 0
    for n in exponentes:
        for h in duraciones_h:
            for phi in fracciones:
                for rep in range(repeticiones):
                    reg, i0, i1, L = registro_sintetico(phi, n, h, ruido, semilla=semilla + k)
                    r = nf.analizar(reg, "P", i0=i0, i1=i1, con_modelos=False)
                    filas.append({"n": n, "horas": h, "phi": float(phi), "rep": rep, "clas": r.clasificacion,
                                  "beta": r.beta, "beta_sig": r.beta_sig, "cota": r.cota_L, "L": L,
                                  "cubre": bool(np.isfinite(r.cota_L) and r.cota_L >= L)})
                    k += 1
                    if progreso:
                        progreso(k, total)
    return filas


def resumen_simulacion(filas: Sequence[Dict]) -> Dict:
    """Porcentaje de cada clasificación por (n, horas, φ) y cobertura de la cota."""
    tabla: Dict[Tuple[float, float, float], Dict[str, float]] = {}
    for f in filas:
        tabla.setdefault((f["n"], f["horas"], f["phi"]), []).append(f["clas"])
    pct = {k: {c: 100.0 * v.count(c) / len(v) for c in set(v)} for k, v in tabla.items()}
    fallos = [f for f in filas if not f["cubre"]]
    return {"pct": pct, "n_sim": len(filas), "cota_no_cubre": len(fallos),
            "cota_no_cubre_pct": 100.0 * len(fallos) / max(len(filas), 1),
            "cota_no_cubre_por_phi": {phi: sum(1 for f in fallos if f["phi"] == phi) for phi in
                                      sorted({f["phi"] for f in filas})}}


# ---------------------------------------------------------------- 3. datos reales
def fraccion_real(e: Dict) -> Tuple[Optional[float], Optional[float]]:
    """Fracción de fuga real (rango mín., máx.) de un ensayo del histórico con referencia.
    Con helio: la fuga de aire está entre Q_He/2,69 (flujo molecular) y Q_He/0,93 (viscoso)."""
    ref = e.get("referencia") or {}
    tipo, q, V, s = ref.get("tipo", ""), ref.get("q_mbar_l_s"), e.get("volumen_L"), e.get("s_final")
    if tipo == "estanco_helio":
        return 0.0, 0.0
    if not q or not V or not s or s <= 0:
        return None, None
    if tipo == "fuga_calibrada":
        f = q / V / s
        return f, f
    if tipo == "fuga_helio":
        return q / nf.FACTOR_HE_MOLECULAR / V / s, q / nf.FACTOR_HE_VISCOSO / V / s
    return None, None


def clase_esperada(phi_min: float, phi_max: float) -> str:
    if phi_min >= PHI_FUGA:
        return "FUGA DOMINANTE"
    if phi_max <= PHI_DESGAS:
        return "DESGASIFICACIÓN DOMINANTE"
    if phi_min > PHI_DESGAS and phi_max < PHI_FUGA:
        return "MIXTO / NO CONCLUYENTE"
    return ""      # el rango cruza un umbral: no se puede decidir


def validar_referencias(historicos: Iterable[Dict]) -> Dict:
    """Compara la clasificación con la referencia de cada ensayo marcado y estima el n efectivo."""
    filas = []
    for h in historicos:
        for e in h.get("ensayos", []):
            ref = e.get("referencia") or {}
            if not ref.get("tipo"):
                continue
            fmin, fmax = fraccion_real(e)
            esperada = clase_esperada(fmin, fmax) if fmin is not None else ""
            clas = e.get("clasificacion", "")
            if ref["tipo"] == "estanco_helio" and clas in ("SIN SUBIDA SIGNIFICATIVA",):
                estado = "coherente"
            elif not esperada:
                estado = "no evaluable"
            elif clas == esperada:
                estado = "coherente"
            elif "MIXTO" in (clas + esperada):
                estado = "cercano"          # un paso de diferencia
            else:
                estado = "discrepante"
            cubre = None
            if ref["tipo"] == "fuga_calibrada" and fmin is not None and e.get("cota_L") is not None:
                cubre = e["cota_L"] >= fmin * e["s_final"]
            filas.append({"criostato": h.get("criostato", ""), "ensayo": e.get("ensayo", ""),
                          "cierre": e.get("cierre", ""), "tipo": ref["tipo"], "beta": e.get("beta"),
                          "phi_min": fmin, "phi_max": fmax, "clas": clas, "esperada": esperada, "estado": estado,
                          "cota_cubre": cubre})
    # n efectivo de cada ensayo con φ conocido (y no ≈ 1, donde β no informa de n)
    ns = []
    for f in filas:
        if f["beta"] is not None and f["phi_min"] is not None and 0.5 * (f["phi_min"] + f["phi_max"]) < 0.9:
            n_i = exponente_de(f["beta"], 0.5 * (f["phi_min"] + f["phi_max"]))
            if n_i is not None:
                ns.append(n_i)
    n_ef = float(np.median(ns)) if len(ns) >= 3 else None
    cuenta = {k: sum(1 for f in filas if f["estado"] == k) for k in ("coherente", "cercano", "discrepante",
                                                                      "no evaluable")}
    return {"filas": filas, "cuenta": cuenta, "n_efectivo": n_ef, "n_puntos_n": len(ns),
            "umbrales_equivalentes": umbrales_equivalentes(n_ef) if n_ef else None,
            "cota_falla": sum(1 for f in filas if f["cota_cubre"] is False)}


def texto_validacion(v: Dict) -> str:
    L = ["SIGNIFICADO DE LOS UMBRALES DE β (dP/dt = L + B·t^-n; φ = fracción de la dP/dt final que es fuga;",
         "β ajustado en la última media década: β = -ln(φ + (1-φ)·a^n) / ln a, con a = raíz de 10)"]
    bf, bd = nf.CONFIG_DEFECTO["beta_fuga"], nf.CONFIG_DEFECTO["beta_desgas"]
    for n, ff, fd in significado_umbrales(bf, bd):
        txt_d = (f"β ≤ {bd:g} ⇔ fuga ≤ {100 * fd:.0f} %" if fd >= 0 else
                 f"β ≤ {bd:g} no se alcanza nunca (una desgasificación pura da β = -{n:g})")
        L.append(f"  n = {n:g}:  β ≥ {bf:g} ⇔ fuga ≥ {100 * ff:.0f} %   ·   {txt_d}")
    L.append("  n = 1: metales sin hornear (agua, decae como 1/t). n = 0,5: limitada por difusión (como 1/raíz de t).")
    L.append("")
    filas = v["filas"]
    L.append(f"ENSAYOS CON REFERENCIA: {len(filas)}")
    if not filas:
        L.append("  Ninguno todavía. En la pestaña Histórico, seleccione ensayos y pulse «Referencia…» para indicar si")
        L.append("  se confirmó una fuga con helio (y su caudal), si es estanco con helio o si se usó una fuga calibrada.")
        return "\n".join(L)
    c = v["cuenta"]
    L.append(f"  Coherentes: {c['coherente']} · a un paso (MIXTO): {c['cercano']} · discrepantes: {c['discrepante']} · "
             f"no evaluables: {c['no evaluable']}")
    if v["cota_falla"]:
        L.append(f"  ¡ATENCIÓN! En {v['cota_falla']} ensayo(s) con fuga calibrada la cota no cubre la fuga conocida.")
    if v["n_efectivo"]:
        bfe, bde = v["umbrales_equivalentes"]
        L.append(f"  n efectivo estimado (mediana de {v['n_puntos_n']} ensayos): {v['n_efectivo']:.2f}  →  umbrales "
                 f"equivalentes β_fuga = {bfe:.2f}, β_desgas = {bde:.2f} (actuales {bf:g} y {bd:g}).")
    else:
        L.append("  Hacen falta al menos 3 ensayos con fracción de fuga conocida (< 90 %) para estimar n.")
    L.append("")
    L.append(f"  {'Cierre':16s} {'Criostato':12s} {'Referencia':16s} {'β':>6s} {'φ real':>13s}  {'Clasificación':27s} "
             f"{'Esperada':27s} Estado")
    for f in filas:
        phi = ("—" if f["phi_min"] is None else f"{100 * f['phi_min']:.0f} %" if f["phi_min"] == f["phi_max"]
               else f"{100 * f['phi_min']:.0f}–{100 * f['phi_max']:.0f} %")
        beta = "—" if f["beta"] is None else f"{f['beta']:.2f}"
        L.append(f"  {f['cierre'][:16]:16s} {f['criostato'][:12]:12s} {f['tipo'][:16]:16s} {beta:>6s} {phi:>13s}  "
                 f"{f['clas'][:27]:27s} {(f['esperada'] or '—')[:27]:27s} {f['estado']}")
    return "\n".join(L)


# ---------------------------------------------------------------- informe de la simulación
def informe_simulacion(ruta_pdf: str, filas: Optional[List[Dict]] = None, repeticiones: int = 8,
                       progreso: Optional[Callable[[int, int], None]] = None) -> Dict:
    """Ejecuta la simulación (si no se dan filas) y genera un PDF con las gráficas y la tabla."""
    import tempfile
    from matplotlib.figure import Figure
    from fpdf import FPDF
    import graficos as gr
    filas = filas or simular(repeticiones=repeticiones, progreso=progreso)
    res = resumen_simulacion(filas)
    ns = sorted({f["n"] for f in filas})
    hs = sorted({f["horas"] for f in filas})
    phis = sorted({f["phi"] for f in filas})
    fig = Figure(figsize=(10, 3.4 * len(ns)), dpi=110, facecolor="white")
    clases = (("FUGA DOMINANTE", "#d03b3b"), ("MIXTO / NO CONCLUYENTE", gr.AMARILLO),
              ("DESGASIFICACIÓN DOMINANTE", gr.AZUL), ("SIN SUBIDA SIGNIFICATIVA", gr.AQUA))
    for i, n in enumerate(ns):
        for j, h in enumerate(hs):
            ax = fig.add_subplot(len(ns), len(hs), i * len(hs) + j + 1)
            abajo = np.zeros(len(phis))
            for c, col in clases:
                y = np.array([res["pct"].get((n, h, p), {}).get(c, 0.0) for p in phis])
                ax.bar(np.array(phis) * 100, y, bottom=abajo, width=8, color=col, label=c if i == j == 0 else None)
                abajo += y
            for x, ls in ((100 * PHI_DESGAS, ":"), (100 * PHI_FUGA, ":")):
                ax.axvline(x, color=gr.TINTA2, ls=ls, lw=0.8)
            ax.set_title(f"n = {n:g} · {h:g} h", fontsize=9, loc="left")
            ax.set_ylim(0, 100)
            ax.tick_params(labelsize=7)
            if j == 0:
                ax.set_ylabel("% de simulaciones", fontsize=8)
            if i == len(ns) - 1:
                ax.set_xlabel("Fracción de fuga al final φ (%)", fontsize=8)
    fig.legend(loc="upper center", ncol=4, fontsize=8, frameon=False)
    fig.subplots_adjust(left=0.07, right=0.99, top=0.92, bottom=0.07, hspace=0.45, wspace=0.18)
    with tempfile.TemporaryDirectory() as d:
        png = os.path.join(d, "sim.png")
        fig.savefig(png, dpi=150)
        pdf = FPDF(orientation="P", unit="mm", format="A4")
        import matplotlib
        ttf = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
        pdf.add_font("DV", "", os.path.join(ttf, "DejaVuSans.ttf"))
        pdf.add_font("DV", "B", os.path.join(ttf, "DejaVuSans-Bold.ttf"))
        pdf.set_auto_page_break(True, 15)
        pdf.add_page()
        pdf.set_font("DV", "B", 13)
        pdf.cell(0, 8, "Validación de los umbrales de β por simulación", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("DV", "", 8.5)
        pdf.multi_cell(0, 4.4, (
            f"Analizador de fugas DEPMEC v{nf.VERSION} · {datetime.now():%d/%m/%Y %H:%M} · {res['n_sim']} simulaciones "
            f"({len(filas) // max(len(ns) * len(hs) * len(phis), 1)} por caso).\n\n"
            "Modelo: dP/dt = L + B·(t + t0)^(−n), con dP/dt al final = 1e-7 mbar/s, de la que una fracción φ es fuga. "
            "Base de 1 h, muestreo de 20 s, ruido aleatorio del 1 % y cuantificación a 3 cifras como el CryoMonitor. "
            "Análisis con la configuración por defecto (umbrales β ≥ −0,2 y β ≤ −0,6), sin modelos.\n\n"
            "Significado analítico: el programa ajusta β en la última media década [T/√10, T], donde hay más "
            "desgasificación que al final, así que β = −ln(φ + (1−φ)·√10ⁿ)/ln √10 (más negativo que el exponente "
            "local −n·(1−φ) en el instante final). Con n = 1 (metales sin hornear, agua ∝ 1/t) los umbrales β ≥ −0,2 "
            "y β ≤ −0,6 equivalen a fuga ≥ 88 % y ≤ 54 % de la dP/dt final (líneas de puntos). Con n = 0,5 "
            "(difusión, ∝ 1/√t) una desgasificación pura da β = −0,5 y se clasifica como MIXTO, nunca como "
            "desgasificación, y una fuga del 67 % ya llega a β = −0,2. Con n = 1,5 equivalen a 94 % y 78 %."),
            new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)
        pdf.image(png, w=180)
        pdf.ln(2)
        pdf.set_font("DV", "B", 10)
        pdf.cell(0, 6, "Cobertura de la cota superior", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("DV", "", 8.5)
        cpp = ", ".join(f"φ={100 * p:.0f} %: {v}" for p, v in res["cota_no_cubre_por_phi"].items() if v)
        pdf.multi_cell(0, 4.4, (
            f"La cota (dP/dt final + 2σ) quedó por debajo de la fuga real en {res['cota_no_cubre']} de {res['n_sim']} "
            f"simulaciones ({res['cota_no_cubre_pct']:.1f} %)" + (f" [{cpp}]" if cpp else "") + ". Con ruido "
            "gaussiano y un σ bien estimado se espera ≈ 2,3 % en una fuga pura y menos cuanto más desgasificación hay.\n\n"
            "Limitaciones: el ruido simulado es independiente entre muestras; el de un registro real puede tener deriva "
            "o correlación (temperatura), que la simulación no reproduce. La simulación valida el comportamiento del "
            "clasificador frente a la fracción de fuga; qué n tiene cada criostato solo se sabe con ensayos reales con "
            "referencia (helio o fuga calibrada), que el programa recoge en el histórico."),
            new_x="LMARGIN", new_y="NEXT")
        pdf.output(ruta_pdf)
    return res
