# -*- coding: utf-8 -*-
"""Sesiones del Analizador de Fugas DEPMEC (fichero .fugas, JSON).

Una sesión guarda la lista de ensayos: qué fichero de datos (con su SHA-256),
qué ventana (como fechas, no como índices), qué sensores, el fichero de
temperaturas y los datos del criterio y las opciones. Los resultados no se
guardan: al abrir la sesión se vuelven a calcular, así que salen idénticos y con
la versión del programa que los abre.

Rutas: se guarda la ruta absoluta y la relativa a la sesión. Si se mueve la
carpeta entera (sesión + datos), se encuentran por la relativa; si no, se busca
un fichero del mismo nombre junto a la sesión. Si el contenido del fichero ha
cambiado (SHA-256 distinto) se avisa.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

import nucleo_fugas as nf
from historico import _escribir_json

FORMATO = "analizador-fugas-sesion"
VERSION_FORMATO = 1
EXTENSION = ".fugas"


@dataclass
class EnsayoSesion:
    """Un ensayo tal como se guarda en la sesión (sin resultados)."""
    nombre: str
    fichero: str                      # ruta absoluta al guardar
    sha256: str
    sensor: str
    ref: str
    unidad: str = "mbar"
    cierre: Optional[str] = None      # "AAAA-MM-DD hh:mm:ss"
    fin: Optional[str] = None
    auto: bool = True
    nota_ventana: str = ""
    temps: Optional[str] = None
    temps_sha256: Optional[str] = None
    campos: Dict = field(default_factory=dict)


def _fecha(t64) -> str:
    return str(np.datetime64(t64, "s")).replace("T", " ")


def indice_de_fecha(reg: nf.Registro, fecha: Optional[str]) -> Optional[int]:
    """Índice de la muestra más próxima a la fecha (None si no hay fecha)."""
    if not fecha:
        return None
    t = np.datetime64(fecha.replace(" ", "T"), "s")
    i = int(np.searchsorted(reg.tiempo, t))
    if i >= len(reg.tiempo):
        return len(reg.tiempo) - 1
    if i > 0 and abs(reg.tiempo[i - 1] - t) <= abs(reg.tiempo[i] - t):
        i -= 1
    return i


def fecha_de_indice(reg: nf.Registro, i: Optional[int]) -> Optional[str]:
    return None if i is None else _fecha(reg.tiempo[i])


def guardar(ruta: str, ensayos: List[EnsayoSesion], extra: Optional[Dict] = None) -> None:
    base = os.path.dirname(os.path.abspath(ruta))

    def rel(p):
        if not p:
            return None
        try:
            return os.path.relpath(os.path.abspath(p), base)
        except ValueError:          # otra unidad en Windows
            return None
    datos = {
        "formato": FORMATO, "version": VERSION_FORMATO, "programa": nf.VERSION,
        **(extra or {}),
        "ensayos": [{**e.__dict__, "fichero": os.path.abspath(e.fichero), "fichero_rel": rel(e.fichero),
                     "temps": os.path.abspath(e.temps) if e.temps else None, "temps_rel": rel(e.temps)}
                    for e in ensayos],
    }
    _escribir_json(ruta, datos)


def resolver(abs_: Optional[str], rel_: Optional[str], base: str) -> Optional[str]:
    """Ruta existente del fichero: absoluta, relativa a la sesión o mismo nombre junto a ella."""
    candidatos = []
    if rel_:
        candidatos.append(os.path.normpath(os.path.join(base, rel_)))
    if abs_:
        candidatos += [abs_, os.path.join(base, os.path.basename(abs_.replace("\\", "/")))]
    for c in candidatos:
        if c and os.path.isfile(c):
            return c
    return None


def leer(ruta: str) -> Tuple[List[EnsayoSesion], Dict, List[str]]:
    """Lee una sesión. Devuelve (ensayos con rutas resueltas, datos extra, avisos).
    Los ensayos cuyo fichero no se encuentra conservan la ruta original y se avisa."""
    with open(ruta, encoding="utf-8") as f:
        d = json.load(f)
    if d.get("formato") != FORMATO:
        raise ValueError("No es un fichero de sesión del analizador de fugas.")
    if int(d.get("version", 0)) > VERSION_FORMATO:
        raise ValueError("La sesión es de una versión más nueva del programa: actualícelo.")
    base = os.path.dirname(os.path.abspath(ruta))
    avisos: List[str] = []
    ensayos: List[EnsayoSesion] = []
    campos_validos = set(EnsayoSesion.__dataclass_fields__)
    for e in d.get("ensayos", []):
        es = EnsayoSesion(**{k: v for k, v in e.items() if k in campos_validos})
        encontrado = resolver(e.get("fichero"), e.get("fichero_rel"), base)
        if encontrado is None:
            avisos.append(f"{es.nombre}: no se encuentra {e.get('fichero')}")
        else:
            es.fichero = encontrado
        if es.temps:
            t = resolver(e.get("temps"), e.get("temps_rel"), base)
            if t is None:
                avisos.append(f"{es.nombre}: no se encuentra el fichero de temperaturas {es.temps}; se omite")
                es.temps, es.temps_sha256 = None, None
            else:
                es.temps = t
        ensayos.append(es)
    extra = {k: v for k, v in d.items() if k not in ("formato", "version", "ensayos")}
    return ensayos, extra, avisos


@dataclass
class EnsayoAbierto:
    """Ensayo de una sesión ya listo para la interfaz: registro leído y ventana en índices."""
    spec: EnsayoSesion
    reg: nf.Registro
    temps: Optional[nf.Registro]
    i0: Optional[int]
    i1: Optional[int]
    ventana_det: Optional[nf.Ventana]


def abrir(ruta: str) -> Tuple[List[EnsayoAbierto], Dict, List[str]]:
    """Lee la sesión y sus ficheros de datos. Los ensayos de un mismo fichero
    comparten el mismo Registro. Devuelve (ensayos, datos extra, avisos)."""
    ensayos, extra, avisos = leer(ruta)
    regs: Dict[str, nf.Registro] = {}
    detectados: Dict[Tuple[str, str], List[nf.Ventana]] = {}
    cambiados = set()
    out: List[EnsayoAbierto] = []
    for es in ensayos:
        if not os.path.isfile(es.fichero):
            continue
        reg = regs.get(es.fichero)
        if reg is None:
            try:
                reg = regs[es.fichero] = nf.leer_registro(es.fichero)
            except Exception as ex:  # noqa: BLE001
                avisos.append(f"{es.nombre}: no se pudo leer {es.fichero} ({ex})")
                continue
        if es.sha256 and reg.sha256 != es.sha256 and es.fichero not in cambiados:
            cambiados.add(es.fichero)
            avisos.append(f"{os.path.basename(es.fichero)}: el contenido ha cambiado desde que se guardó la sesión "
                          "(SHA-256 distinto); los resultados pueden no coincidir con los anteriores")
        if es.sensor not in reg.columnas:
            avisos.append(f"{es.nombre}: el fichero ya no tiene la columna {es.sensor}")
            continue
        i0, i1 = indice_de_fecha(reg, es.cierre), indice_de_fecha(reg, es.fin)
        det = None
        if es.auto and i0 is not None:
            k = (es.fichero, es.unidad)
            if k not in detectados:
                detectados[k] = nf.ensayos_en_registro(reg, es.unidad)[2]
            det = next((v for v in detectados[k] if v.i0 == i0 and v.i1 == i1), None)
            if det is None:
                es.auto = False   # la detección ya no da esa ventana: se conserva como manual
        temps = None
        if es.temps:
            try:
                temps = nf.leer_registro(es.temps)
                if es.temps_sha256 and temps.sha256 != es.temps_sha256:
                    avisos.append(f"{os.path.basename(es.temps)}: el fichero de temperaturas ha cambiado desde que "
                                  "se guardó la sesión")
            except Exception as ex:  # noqa: BLE001
                avisos.append(f"{es.nombre}: no se pudo leer las temperaturas {es.temps} ({ex})")
        out.append(EnsayoAbierto(es, reg, temps, i0, i1, det))
    return out, extra, avisos
