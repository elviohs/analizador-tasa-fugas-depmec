# -*- coding: utf-8 -*-
"""Histórico de ensayos por criostato del Analizador de Fugas DEPMEC.

Cada criostato tiene un fichero «<nombre>.historico.json» en la carpeta del
histórico (configurable; puede ser una carpeta compartida de la red). Cada
registro guarda el resumen del ensayo y su curva dP/dt, para ver cómo evoluciona
el criostato entre campañas y comparar ensayos de fechas distintas.

Un ensayo se identifica por el SHA-256 del fichero y la hora del cierre: volver
a añadirlo actualiza el registro en lugar de duplicarlo. La escritura es atómica
(fichero temporal + renombrado) y se vuelve a leer el fichero justo antes de
escribir, para no perder lo que haya añadido otra persona entretanto.
"""
from __future__ import annotations

import getpass
import json
import math
import os
import re
import sys
import tempfile
from datetime import datetime
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import nucleo_fugas as nf

FORMATO = "analizador-fugas-historico"
VERSION_FORMATO = 1
SUFIJO = ".historico.json"


# ---------------------------------------------------------------- configuración del usuario
def carpeta_config() -> str:
    """Carpeta de configuración del usuario (%APPDATA% en Windows)."""
    base = os.environ.get("APPDATA") if sys.platform == "win32" else None
    base = base or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "AnalizadorFugasDEPMEC")


def leer_config() -> Dict:
    try:
        with open(os.path.join(carpeta_config(), "config.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def guardar_config(cfg: Dict) -> None:
    os.makedirs(carpeta_config(), exist_ok=True)
    _escribir_json(os.path.join(carpeta_config(), "config.json"), cfg)


def carpeta_por_defecto() -> str:
    docs = os.path.join(os.path.expanduser("~"), "Documents")
    return os.path.join(docs if os.path.isdir(docs) else os.path.expanduser("~"), "AnalizadorFugas", "Historico")


def carpeta_historico() -> str:
    """Carpeta configurada por el usuario o, si no hay, la de por defecto."""
    return leer_config().get("carpeta_historico") or carpeta_por_defecto()


def fijar_carpeta_historico(ruta: str) -> None:
    cfg = leer_config()
    cfg["carpeta_historico"] = ruta
    guardar_config(cfg)


# ---------------------------------------------------------------- ficheros
def _escribir_json(ruta: str, datos) -> None:
    """Escritura atómica: un corte a mitad no deja el fichero corrupto."""
    carpeta = os.path.dirname(os.path.abspath(ruta))
    os.makedirs(carpeta, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=carpeta)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=1)
        os.replace(tmp, ruta)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def nombre_fichero(criostato: str) -> str:
    limpio = re.sub(r"[^\w\-. ]+", "_", criostato.strip()).strip(" ._") or "criostato"
    return limpio + SUFIJO


def ruta_historico(carpeta: str, criostato: str) -> str:
    return os.path.join(carpeta, nombre_fichero(criostato))


def vacio(criostato: str) -> Dict:
    return {"formato": FORMATO, "version": VERSION_FORMATO, "criostato": criostato.strip(), "ensayos": []}


def leer(carpeta: str, criostato: str) -> Dict:
    ruta = ruta_historico(carpeta, criostato)
    if not os.path.exists(ruta):
        return vacio(criostato)
    with open(ruta, encoding="utf-8") as f:
        h = json.load(f)
    if h.get("formato") != FORMATO:
        raise ValueError(f"{ruta} no es un histórico del analizador de fugas.")
    if int(h.get("version", 0)) > VERSION_FORMATO:
        raise ValueError(f"{ruta} es de una versión más nueva del programa: actualícelo.")
    h.setdefault("ensayos", [])
    return h


def listar_criostatos(carpeta: str) -> List[str]:
    """Nombres de los criostatos con histórico en la carpeta (orden alfabético)."""
    if not os.path.isdir(carpeta):
        return []
    nombres = []
    for f in os.listdir(carpeta):
        if f.endswith(SUFIJO):
            try:
                with open(os.path.join(carpeta, f), encoding="utf-8") as fh:
                    h = json.load(fh)
                if h.get("formato") == FORMATO:
                    nombres.append(h.get("criostato") or f[:-len(SUFIJO)])
            except (OSError, ValueError):
                continue
    return sorted(nombres, key=str.lower)


# ---------------------------------------------------------------- registros
def _f(x) -> Optional[float]:
    """float JSON-seguro (None en lugar de NaN)."""
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def clave(reg: Dict) -> Tuple[str, str]:
    return reg.get("sha256", ""), reg.get("cierre", "")


def registro(r: nf.Resultado, criostato: str, nombre: str, observaciones: str = "") -> Dict:
    """Resumen de un ensayo analizado para guardarlo en el histórico."""
    c = r.criterio
    try:
        usuario = getpass.getuser()
    except Exception:  # noqa: BLE001
        usuario = ""
    return {
        "criostato": criostato.strip(),
        "ensayo": nombre,
        "fichero": os.path.basename(r.fichero),
        "ruta": os.path.abspath(r.fichero),
        "sha256": r.sha256,
        "cierre": str(r.t_cierre).replace("T", " "),
        "fin": str(r.t_fin).replace("T", " "),
        "duracion_h": _f(r.duracion_s / 3600),
        "clasificacion": r.clasificacion,
        "estacionario": bool(r.estacionario),
        "beta": _f(r.beta), "beta_sig": _f(r.beta_sig),
        "s_final": _f(r.s_final), "s_final_sig": _f(r.s_final_sig),
        "cota_L": _f(r.cota_L),
        "L_estimada": [_f(r.L_estimada[0]), _f(r.L_estimada[1])] if r.L_estimada else None,
        "p_final": _f(r.p_final),
        "volumen_L": _f(c.volumen_L), "incert_volumen": _f(c.incert_volumen),
        "q_admisible": _f(c.q_admisible), "Q_cota": _f(r.Q_cota),
        "veredicto": r.veredicto,
        "observaciones": observaciones,
        "rga": {"picos": {str(m): _f(v) for m, v in r.rga.items()}, "firma": r.rga_firma, "notas": r.rga_notas}
        if r.rga else None,
        "pend": {"t_h": [_f(x / 3600) for x in r.pend.t], "s": [_f(x) for x in r.pend.s],
                 "sig": [_f(x) for x in r.pend.sig]},
        "programa": nf.VERSION,
        "registrado": f"{datetime.now():%Y-%m-%d %H:%M:%S}",
        "usuario": usuario,
    }


def anadir(carpeta: str, criostato: str, registros: Iterable[Dict]) -> Tuple[int, int]:
    """Añade registros al histórico del criostato. Devuelve (nuevos, actualizados)."""
    h = leer(carpeta, criostato)          # leer justo antes de escribir
    idx = {clave(e): i for i, e in enumerate(h["ensayos"])}
    nuevos = act = 0
    for reg in registros:
        k = clave(reg)
        if k in idx:
            anterior = h["ensayos"][idx[k]]
            if anterior.get("referencia") and not reg.get("referencia"):
                reg = {**reg, "referencia": anterior["referencia"]}     # no perder la referencia marcada
            h["ensayos"][idx[k]] = reg
            act += 1
        else:
            idx[k] = len(h["ensayos"])
            h["ensayos"].append(reg)
            nuevos += 1
    h["ensayos"].sort(key=lambda e: e.get("cierre", ""))
    _escribir_json(ruta_historico(carpeta, criostato), h)
    return nuevos, act


def marcar_referencia(carpeta: str, criostato: str, claves: Sequence[Tuple[str, str]],
                      tipo: str, q_mbar_l_s: Optional[float] = None, notas: str = "") -> int:
    """Marca la referencia (lo que se sabe por otra vía) de unos ensayos del histórico.
    tipo: '' (quitar), 'fuga_helio', 'estanco_helio' o 'fuga_calibrada'."""
    h = leer(carpeta, criostato)
    k_set = set(map(tuple, claves))
    n = 0
    for e in h["ensayos"]:
        if clave(e) in k_set:
            e["referencia"] = ({"tipo": tipo, "q_mbar_l_s": _f(q_mbar_l_s), "notas": notas,
                                "fecha": f"{datetime.now():%Y-%m-%d %H:%M:%S}"} if tipo else None)
            n += 1
    _escribir_json(ruta_historico(carpeta, criostato), h)
    return n


def todos(carpeta: str) -> List[Dict]:
    """Todos los históricos de la carpeta (para la validación conjunta)."""
    out = []
    for c in listar_criostatos(carpeta):
        try:
            out.append(leer(carpeta, c))
        except (OSError, ValueError):
            continue
    return out


def quitar(carpeta: str, criostato: str, claves: Sequence[Tuple[str, str]]) -> int:
    h = leer(carpeta, criostato)
    quitar_k = set(map(tuple, claves))
    antes = len(h["ensayos"])
    h["ensayos"] = [e for e in h["ensayos"] if clave(e) not in quitar_k]
    _escribir_json(ruta_historico(carpeta, criostato), h)
    return antes - len(h["ensayos"])


COLUMNAS_CSV = [
    ("Cierre", "cierre"), ("Ensayo", "ensayo"), ("Fichero", "fichero"), ("Duración (h)", "duracion_h"),
    ("Diagnóstico", "clasificacion"), ("Estacionario", "estacionario"), ("Beta", "beta"), ("Beta sigma", "beta_sig"),
    ("dP/dt final (mbar/s)", "s_final"), ("dP/dt final sigma", "s_final_sig"), ("Cota L (mbar/s)", "cota_L"),
    ("L estimada (mbar/s)", "L_estimada"), ("Presión final (mbar)", "p_final"), ("Volumen (L)", "volumen_L"),
    ("Q cota (mbar·L/s)", "Q_cota"), ("Q admisible (mbar·L/s)", "q_admisible"), ("Veredicto", "veredicto"),
    ("Referencia", "referencia"), ("Q referencia (mbar·L/s)", "q_referencia"), ("Firma RGA", "firma_rga"),
    ("Observaciones", "observaciones"), ("Registrado", "registrado"), ("Usuario", "usuario"),
    ("Versión del programa", "programa"), ("SHA-256", "sha256"), ("Ruta", "ruta"),
]


def exportar_csv(h: Dict, ruta: str) -> None:
    """Histórico a CSV para Excel en español (';' y coma decimal)."""
    def v(e, k):
        x = e.get(k)
        if k == "referencia":
            x = (x or {}).get("tipo") or None
        elif k == "q_referencia":
            x = (e.get("referencia") or {}).get("q_mbar_l_s")
        elif k == "firma_rga":
            x = (e.get("rga") or {}).get("firma") or None
        if k == "L_estimada":
            x = x[0] if x else None
        if isinstance(x, bool):
            return "sí" if x else "no"
        if isinstance(x, float):
            return f"{x:.6e}".replace(".", ",")
        return "" if x is None else str(x)
    with open(ruta, "w", encoding="utf-8-sig", newline="") as f:
        f.write(nf.campo_csv(f"Histórico del criostato {h.get('criostato', '')}") + "\n")
        f.write(";".join(nf.campo_csv(t) for t, _ in COLUMNAS_CSV) + "\n")
        for e in h["ensayos"]:
            f.write(";".join(nf.campo_csv(v(e, k)) for _, k in COLUMNAS_CSV) + "\n")
