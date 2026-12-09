# -*- coding: utf-8 -*-
"""Lectura del analizador de gas residual (RGA) asociada a un ensayo.

La subida de presión mide la suma fuga + desgasificación; el RGA dice QUÉ gas
entra. Una fuga de aire trae N₂, O₂ y Ar en la proporción de la atmósfera; la
desgasificación de un sistema sin hornear es sobre todo agua (16, 17, 18), y la
de metales limpios u horneados, hidrógeno (2). La masa 28 sola no basta: el CO
también da 28 (el N₂ se puede seguir en la masa 14).

Los valores se introducen en las unidades del RGA (presión parcial o corriente
iónica): solo se usan cocientes. Como cada gas tiene una sensibilidad distinta
en el RGA, los cocientes medidos solo se comparan con los del aire en orden de
magnitud (factor 3).

Referencias: SRS, Application Note #7 «Vacuum diagnosis with an RGA»;
composición del aire seco: N₂ 78,08 %, O₂ 20,95 %, Ar 0,93 % (en volumen).
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

from textos import Msg

MASAS = (2, 4, 14, 16, 17, 18, 28, 32, 40, 44)
ESPECIES = {2: "H2", 4: "He", 14: "N", 16: "O, CH4", 17: "OH", 18: "H2O", 28: "N2, CO", 32: "O2", 40: "Ar",
            44: "CO2"}
AIRE_32_28 = 20.95 / 78.08      # ≈ 0,27
AIRE_40_28 = 0.934 / 78.08      # ≈ 0,012
FACTOR = 3.0                    # margen por las sensibilidades distintas de cada gas


def leer_picos(datos: Optional[Dict]) -> Dict[int, float]:
    """{'18': '2,1e-8', '28': '', ...} -> {18: 2.1e-8}. Ignora vacíos, no numéricos y negativos."""
    picos: Dict[int, float] = {}
    for k, v in (datos or {}).items():
        try:
            m = int(k)
            x = float(str(v).strip().replace(",", "."))
        except (TypeError, ValueError):
            continue
        if m in MASAS and math.isfinite(x) and x >= 0 and str(v).strip():
            picos[m] = x
    return picos


def cocientes(picos: Dict[int, float]) -> Dict[str, Optional[float]]:
    p28 = picos.get(28)
    def r(m):
        return picos[m] / p28 if p28 and m in picos else None
    return {"32/28": r(32), "40/28": r(40)}


def diagnostico(picos: Dict[int, float]) -> Tuple[str, List[str]]:
    """Firma dominante y observaciones. Firma: 'aire', 'agua', 'hidrogeno', 'helio' o ''.
    Las observaciones son Msg traducibles."""
    obs: List[str] = []
    if not picos:
        return "", obs
    total = sum(picos.values())
    if total <= 0:
        return "", obs
    mayor = max(picos, key=picos.get)
    c = cocientes(picos)
    r40, r32 = c["40/28"], c["32/28"]
    firma = ""
    if r40 is not None:
        if AIRE_40_28 / FACTOR <= r40 <= AIRE_40_28 * FACTOR:
            firma = "aire"
            obs.append(Msg("rga_aire", r=r40, a=AIRE_40_28))
        elif r40 < AIRE_40_28 / FACTOR:
            obs.append(Msg("rga_poco_ar", r=r40, a=AIRE_40_28))
        else:
            obs.append(Msg("rga_mucho_ar", r=r40, a=AIRE_40_28))
    elif r32 is not None:
        if AIRE_32_28 / FACTOR <= r32 <= AIRE_32_28 * FACTOR:
            firma = "aire"
            obs.append(Msg("rga_aire_o2", r=r32, a=AIRE_32_28))
        else:
            obs.append(Msg("rga_o2_fuera", r=r32, a=AIRE_32_28))
    if mayor in (16, 17, 18) or (18 in picos and picos[18] >= 0.5 * picos[mayor]):
        obs.append(Msg("rga_agua", pct=100 * sum(picos.get(m, 0.0) for m in (16, 17, 18)) / total))
        firma = firma or "agua"
    if mayor == 2:
        obs.append(Msg("rga_h2", pct=100 * picos[2] / total))
        firma = firma or "hidrogeno"
    if picos.get(4, 0.0) > 0.01 * total:
        obs.append(Msg("rga_he", pct=100 * picos[4] / total))
        firma = "helio" if firma in ("", "agua", "hidrogeno") else firma
    if 28 in picos and 40 not in picos and 32 not in picos:
        obs.append(Msg("rga_28_solo"))
    return firma, obs


def aire_evaluable(picos: Dict[int, float]) -> bool:
    """¿Hay datos para decir si hay aire o no (28 con 40 o con 32)?"""
    c = cocientes(picos)
    return c["40/28"] is not None or c["32/28"] is not None


def cruce_con_diagnostico(firma: str, clasificacion: str, evaluable: bool = True) -> Optional[str]:
    """Aviso cuando el RGA y la tendencia de dP/dt no cuentan lo mismo."""
    if clasificacion == "FUGA DOMINANTE" and evaluable and firma in ("agua", "hidrogeno", ""):
        return Msg("rga_x_fuga_sin_aire")
    if clasificacion in ("DESGASIFICACIÓN DOMINANTE", "MIXTO / NO CONCLUYENTE") and firma == "aire":
        return Msg("rga_x_aire_enmascarado")
    if firma == "helio":
        return Msg("rga_x_helio")
    return None
