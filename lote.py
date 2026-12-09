# -*- coding: utf-8 -*-
"""Modo por lotes del Analizador de Fugas DEPMEC (sin interfaz gráfica).

Analiza todos los registros del CryoMonitor de una carpeta: detecta cada ensayo
de subida (cierre de válvula) de cada fichero, lo analiza con el mismo núcleo que
la ventana y genera, en la subcarpeta «Informes_lote»:

  - Informe_lote_<fecha>_<ES|EN>.pdf   informe de todos los ensayos
  - Resumen_lote_<fecha>.csv           un ensayo por fila (Excel en español)
  - Registro_lote_<fecha>.txt          qué se ha analizado, qué se ha omitido y por qué

Uso:
  DET_FUGAS_IAC_V3.exe --lote <carpeta> [opciones]
  python analizador_fugas_v3.py --lote <carpeta> [opciones]
  ...o arrastrar la carpeta sobre el .exe o sobre analizar_lote.bat

El criterio (volumen, caudal admisible...) se toma de los argumentos o, si no se
dan, del fichero «analizador_lote.ini» de la carpeta (ver analizador_lote_ejemplo.ini).
Los ficheros de temperaturas de la carpeta se asocian automáticamente a los de
presión con los que coinciden en el tiempo.

Las ventanas de ensayo se detectan automáticamente y nadie las revisa: el informe
lo indica. Para ensayos dudosos, revise la ventana en la interfaz gráfica.
"""
from __future__ import annotations

import argparse
import configparser
import os
import sys
import traceback
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Dict, List, Optional, Sequence, Tuple


import nucleo_fugas as nf

EXTENSIONES = (".txt", ".dat", ".csv")
CARPETA_SALIDA = "Informes_lote"
FICHERO_INI = "analizador_lote.ini"
PREFIJOS_PROPIOS = ("Resumen_lote_", "Registro_lote_", "Informe_lote_")


@dataclass
class EnsayoLote:
    nombre: str
    res: nf.Resultado
    reg: nf.Registro
    temps: Optional[nf.Registro] = None


# ---------------------------------------------------------------- configuración
def _num(txt: Optional[str]) -> Optional[float]:
    """'1,5e-6' -> 1.5e-6; vacío -> None."""
    if txt is None:
        return None
    txt = str(txt).strip().replace(",", ".")
    return float(txt) if txt else None


def _si(txt: Optional[str], defecto: bool) -> bool:
    if txt is None or not str(txt).strip():
        return defecto
    return str(txt).strip().lower() in ("si", "sí", "s", "yes", "y", "true", "1")


def leer_ini(ruta: str) -> Dict[str, str]:
    """Lee analizador_lote.ini. Devuelve un diccionario plano clave -> texto."""
    cp = configparser.ConfigParser(inline_comment_prefixes=("#", ";"))
    with open(ruta, encoding="utf-8-sig") as f:
        cp.read_file(f)
    out: Dict[str, str] = {}
    for sec in cp.sections():
        for k, v in cp.items(sec):
            out[k.strip().lower()] = v
    return out


def _argumentos() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="DET_FUGAS_IAC_V3 --lote",
        description="Analiza todos los registros del CryoMonitor de una carpeta y genera informe PDF, CSV y registro.")
    ap.add_argument("carpeta", help="carpeta con los ficheros del CryoMonitor")
    ap.add_argument("--salida", help=f"carpeta de resultados (por defecto <carpeta>/{CARPETA_SALIDA})")
    ap.add_argument("--config", help=f"fichero .ini (por defecto <carpeta>/{FICHERO_INI} si existe)")
    ap.add_argument("--idioma", choices=("es", "en"), help="idioma del informe (es por defecto)")
    ap.add_argument("--volumen", help="volumen del criostato en L")
    ap.add_argument("--incert", help="incertidumbre del volumen en %% (10 por defecto)")
    ap.add_argument("--qadm", help="caudal admisible en mbar·L/s")
    ap.add_argument("--area", help="superficie interna en cm²")
    ap.add_argument("--pobj", help="presión objetivo en mbar (tiempo de retención)")
    ap.add_argument("--unidad", choices=tuple(nf.UNIDADES), help="unidad de presión del fichero (mbar por defecto)")
    ap.add_argument("--sin-modelos", action="store_true", help="no ajustar modelos (más rápido)")
    ap.add_argument("--comparar", action="store_true", help="incluir la comparación de ensayos en el informe")
    ap.add_argument("--recursivo", action="store_true", help="incluir subcarpetas")
    ap.add_argument("--sin-pdf", action="store_true", help="solo CSV y registro")
    ap.add_argument("--criostato", help="añadir los ensayos al histórico de este criostato")
    ap.add_argument("--historico-dir", help="carpeta del histórico (por defecto, la configurada en el programa)")
    return ap


def opciones(argv: Sequence[str]) -> Dict:
    """Combina argumentos y fichero .ini (los argumentos mandan)."""
    a = _argumentos().parse_args(list(argv))
    carpeta = os.path.abspath(a.carpeta)
    ini_ruta = a.config or os.path.join(carpeta, FICHERO_INI)
    ini = leer_ini(ini_ruta) if os.path.isfile(ini_ruta) else {}
    if a.config and not ini:
        raise ValueError(f"No se pudo leer el fichero de configuración: {a.config}")

    def val(arg, clave):
        return arg if arg not in (None, "") else ini.get(clave)
    cfg = {}
    if _num(ini.get("excluir_inicio_min")) is not None:
        cfg["excluir_inicio_min"] = _num(ini["excluir_inicio_min"])
    if _num(ini.get("ventana_final_pct")) is not None:
        cfg["fraccion_final"] = _num(ini["ventana_final_pct"]) / 100.0
    vol = _num(val(a.volumen, "volumen_l"))
    qadm = _num(val(a.qadm, "q_admisible"))
    area = _num(val(a.area, "area_cm2"))
    if qadm and not vol:
        raise ValueError("Para aplicar el caudal admisible hace falta el volumen (--volumen o volumen_L).")
    if area and not vol:
        raise ValueError("Para la carga de gas por superficie hace falta el volumen.")
    incert = _num(val(a.incert, "incert_volumen_pct"))
    return dict(
        carpeta=carpeta,
        salida=os.path.abspath(a.salida) if a.salida else os.path.join(carpeta, CARPETA_SALIDA),
        ini=ini_ruta if ini else None,
        idioma=(a.idioma or ini.get("idioma") or "es").strip().lower(),
        unidad=(a.unidad or ini.get("unidad") or "mbar").strip(),
        criterio=nf.Criterio(vol, (incert if incert is not None else 10.0) / 100.0, qadm, area,
                             _num(val(a.pobj, "p_objetivo_mbar"))),
        config=cfg,
        con_modelos=not a.sin_modelos and _si(ini.get("modelos"), True),
        comparar=a.comparar or _si(ini.get("comparar"), False),
        recursivo=a.recursivo or _si(ini.get("recursivo"), False),
        pdf=not a.sin_pdf,
        criostato=(a.criostato or ini.get("criostato") or "").strip(),
        historico_dir=a.historico_dir or ini.get("carpeta_historico") or "",
    )


# ---------------------------------------------------------------- análisis
def buscar_ficheros(carpeta: str, recursivo: bool = False, excluir: Sequence[str] = ()) -> List[str]:
    excl = [os.path.abspath(e) for e in excluir]
    out = []
    for raiz, dirs, fichs in os.walk(carpeta):
        dirs[:] = sorted(d for d in dirs if os.path.abspath(os.path.join(raiz, d)) not in excl)
        for f in sorted(fichs):
            if f.lower().endswith(EXTENSIONES) and not f.startswith(PREFIJOS_PROPIOS):
                out.append(os.path.join(raiz, f))
        if not recursivo:
            break
    return out


def es_temperaturas(reg: nf.Registro) -> bool:
    """Un registro sin columnas de presión es de temperaturas."""
    return not reg.columnas_presion()


def _solape_s(a: nf.Registro, b: nf.Registro) -> float:
    ini, fin = max(a.tiempo[0], b.tiempo[0]), min(a.tiempo[-1], b.tiempo[-1])
    return float((fin - ini).astype("timedelta64[s]").astype(float)) if fin > ini else 0.0


def analizar_carpeta(op: Dict, log: Callable[[str], None] = print
                     ) -> Tuple[List[EnsayoLote], List[Tuple[str, str]]]:
    """Analiza todos los ensayos de la carpeta. Devuelve (ensayos, omitidos[(fichero, motivo)])."""
    ficheros = buscar_ficheros(op["carpeta"], op["recursivo"], excluir=[op["salida"]])
    log(f"{len(ficheros)} ficheros candidatos en {op['carpeta']}")
    presiones: List[nf.Registro] = []
    temperaturas: List[nf.Registro] = []
    omitidos: List[Tuple[str, str]] = []
    for f in ficheros:
        rel = os.path.relpath(f, op["carpeta"])
        try:
            reg = nf.leer_registro(f)
        except Exception as ex:  # noqa: BLE001 - cualquier fichero que no sea del CryoMonitor
            omitidos.append((rel, f"no es un registro del CryoMonitor ({ex})"))
            continue
        (temperaturas if es_temperaturas(reg) else presiones).append(reg)
    for t in temperaturas:
        log(f"Temperaturas: {os.path.relpath(t.ruta, op['carpeta'])}")

    ensayos: List[EnsayoLote] = []
    for reg in presiones:
        rel = os.path.relpath(reg.ruta, op["carpeta"])
        try:
            a, b, ventanas = nf.ensayos_en_registro(reg, op["unidad"])
        except Exception as ex:  # noqa: BLE001
            omitidos.append((rel, f"error al detectar los ensayos: {ex}"))
            continue
        if not ventanas:
            omitidos.append((rel, "no se ha detectado ningún cierre de válvula (subida brusca y sostenida > 1 h)"))
            continue
        temps = max(temperaturas, key=lambda t: _solape_s(reg, t), default=None)
        if temps is not None and _solape_s(reg, temps) <= 0:
            temps = None
        base = os.path.splitext(os.path.basename(reg.ruta))[0]
        for v in ventanas:
            nombre = f"{base} · {reg.tiempo[v.i0].astype(object):%d/%m/%Y %H:%M}"
            try:
                r = nf.analizar(reg, a, op["unidad"], v.i0, v.i1, sensor_ref=b, criterio=op["criterio"],
                                config=op["config"], temperaturas=temps, con_modelos=op["con_modelos"],
                                ventana_detectada=v)
            except Exception as ex:  # noqa: BLE001
                omitidos.append((rel, f"ensayo {nombre}: error en el análisis: {ex}"))
                continue
            ensayos.append(EnsayoLote(nombre, r, reg, temps))
            log(f"  {nombre}: {r.clasificacion} · cota {nf.fmt(r.cota_L, 'mbar/s')} · {r.veredicto}")
    return ensayos, omitidos


# ---------------------------------------------------------------- salidas
def escribir_csv(ensayos: Sequence[EnsayoLote], ruta: str) -> None:
    filas = [nf.filas_csv(e.res, e.nombre) for e in ensayos]
    with open(ruta, "w", encoding="utf-8-sig", newline="") as f:
        f.write(";".join(nf.campo_csv(k) for k, _ in filas[0]) + "\n")
        for fila in filas:
            f.write(";".join(nf.campo_csv(v) for _, v in fila) + "\n")


def ejecutar(argv: Sequence[str], log: Callable[[str], None] = print) -> Tuple[int, str]:
    """Ejecuta el lote. Devuelve (código de salida, resumen en texto)."""
    lineas: List[str] = []

    def reg_log(msg: str):
        lineas.append(msg)
        log(msg)
    op = opciones(argv)
    os.makedirs(op["salida"], exist_ok=True)
    sello = f"{datetime.now():%Y%m%d_%H%M%S}"
    reg_log(f"Analizador de fugas DEPMEC v{nf.VERSION} · modo por lotes · {datetime.now():%d/%m/%Y %H:%M}")
    if op["ini"]:
        reg_log(f"Configuración: {op['ini']}")
    c = op["criterio"]
    def g(x, u):
        return f"{x:g} {u}" if x else "—"
    reg_log(f"Criterio: volumen {g(c.volumen_L, 'L')} ± {100 * c.incert_volumen:.0f} % · Q admisible "
            f"{g(c.q_admisible, 'mbar·L/s')} · superficie {g(c.area_cm2, 'cm²')} · presión objetivo "
            f"{g(c.p_objetivo_mbar, 'mbar')}")
    ensayos, omitidos = analizar_carpeta(op, reg_log)
    if omitidos:
        reg_log("")
        reg_log("Omitidos:")
        for f, m in omitidos:
            reg_log(f"  {f}: {m}")
    codigo = 0
    salidas = []
    if ensayos:
        ruta_csv = os.path.join(op["salida"], f"Resumen_lote_{sello}.csv")
        escribir_csv(ensayos, ruta_csv)
        salidas.append(ruta_csv)
        if op["pdf"]:
            try:
                import informe_pdf as ip
                from textos import et
                ruta_pdf = os.path.join(op["salida"], f"Informe_lote_{sello}_{op['idioma'].upper()}.pdf")
                obs = et("lote_obs", op["idioma"], n=len(ensayos),
                         m=len({e.reg.ruta for e in ensayos}), c=op["carpeta"])
                ip.generar_informe_multi([ip.EnsayoInforme(e.nombre, e.res, e.reg, e.temps) for e in ensayos],
                                         ruta_pdf, lang=op["idioma"], comparar=op["comparar"] and len(ensayos) > 1,
                                         observaciones=obs)
                salidas.append(ruta_pdf)
            except Exception:  # noqa: BLE001 - el CSV y el registro siguen siendo útiles
                codigo = 3
                reg_log("")
                reg_log("No se pudo generar el informe PDF:\n" + traceback.format_exc())
    else:
        codigo = 1
        reg_log("")
        reg_log("No se ha analizado ningún ensayo.")
    if ensayos and op["criostato"]:
        try:
            import historico as hi
            carpeta = op["historico_dir"] or hi.carpeta_historico()
            nuevos, act = hi.anadir(carpeta, op["criostato"],
                                    [hi.registro(e.res, op["criostato"], e.nombre, "modo por lotes") for e in ensayos])
            reg_log("")
            reg_log(f"Histórico de «{op['criostato']}»: {nuevos} ensayos nuevos, {act} actualizados "
                    f"({hi.ruta_historico(carpeta, op['criostato'])})")
        except Exception:  # noqa: BLE001
            codigo = codigo or 3
            reg_log("")
            reg_log("No se pudo actualizar el histórico:\n" + traceback.format_exc())
    ruta_log = os.path.join(op["salida"], f"Registro_lote_{sello}.txt")
    reg_log("")
    reg_log(f"{len(ensayos)} ensayos analizados, {len(omitidos)} omitidos. Resultados:")
    for s in salidas + [ruta_log]:
        reg_log(f"  {s}")
    with open(ruta_log, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    resumen = (f"{len(ensayos)} ensayos analizados, {len(omitidos)} ficheros o ensayos omitidos.\n\n"
               f"Resultados en:\n{op['salida']}")
    return codigo, resumen


def main(argv: Optional[Sequence[str]] = None) -> int:
    try:
        codigo, _ = ejecutar(sys.argv[1:] if argv is None else argv)
        return codigo
    except SystemExit as ex:      # argparse
        return int(ex.code or 0)
    except Exception:  # noqa: BLE001
        print(traceback.format_exc(), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
