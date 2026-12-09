<img src="logo_depmec.png" alt="IAC DEPMEC" width="260">

# Analizador de tasa de fugas DEPMEC (v3)

Herramienta de escritorio para analizar **ensayos de subida de presión** (*rate-of-rise*) en criostatos de vacío a partir de los registros del **CryoMonitor** (galgas Pfeiffer de rango completo). Distingue, cuando los datos lo permiten, entre **fuga real** y **desgasificación**, y da siempre una **cota superior de la fuga**.

Desarrollada en la Línea de Vacío y Criogenia del Departamento de Mecánica (DEPMEC) del Instituto de Astrofísica de Canarias. Está basada en el prototipo V1/V2 de Haroldo.

> **Software en pruebas.** Revise los resultados y confirme los críticos con un detector de helio.

## Descarga (Windows)

Descargue `DET_FUGAS_IAC_V3.exe` desde **[Releases](https://github.com/elviohs/analizador-tasa-fugas-depmec/releases/latest)**. No hace falta instalar Python. El ejecutable no está firmado, así que Windows SmartScreen puede pedir confirmación la primera vez («Más información → Ejecutar de todas formas»).

## Qué hace

- **Lee los ficheros del CryoMonitor tal cual.** Toma las columnas de la cabecera y usa fecha y hora como base de tiempos. Tolera huecos, duplicados, valores no numéricos y coma decimal.
- **Admite varios ficheros y varios ensayos a la vez.** Cada cierre de válvula detectado es un ensayo de la lista.
- **Detecta el ensayo automáticamente:** el cierre de la válvula (confirmado con el sensor del lado turbo) y el final (venteo o re-bombeo). También propone qué sensor es la cámara y cuál el lado turbo.
- **Preprocesa los datos:** corrige el escalón de la galga al cambiar de Pirani a cátodo frío (~5e-3 mbar), elimina picos aislados y excluye el transitorio inicial.
- **Da un resultado principal sin modelo:**
  - dP/dt en ventanas a lo largo del ensayo.
  - Cota superior de la fuga: dP/dt final + 2σ.
  - Tendencia β (dP/dt ∝ t^β): ≈ 0 indica fuga dominante; ≈ −1 o menor, desgasificación dominante.
- **Hace una estimación secundaria con modelos:** exponencial, doble exponencial, potencia y logarítmico, con y sin fuga. Compara los modelos por AIC, da intervalos de confianza y avisa de los casos «no separable», «compatible con 0» o «inconsistente».
- **Avisa de ensayos no estacionarios,** de la zona Pirani (lectura dependiente del gas) y de variaciones de temperatura si se carga ese fichero.
- **Aplica un criterio de aceptación:** APTO / NO APTO / NO CONCLUYENTE a partir del volumen (± incertidumbre) y el caudal admisible.
- **Calcula la carga de gas por superficie:** con el volumen y la superficie interna, q = V·(dP/dt)/A en mbar·L·s⁻¹·cm⁻² y Pa·m³·s⁻¹·m⁻² (desgasificación específica, o una cota de ella si hay fuga).
- **Expresa el caudal en otras unidades** (Pa·m³/s, Torr·L/s, atm·cm³/s, sccm) y da su **equivalente en helio** para compararlo con un detector de fugas. No hay un único factor: es ≈ 0,93 en flujo viscoso y ≈ 2,7 en flujo molecular, según el tamaño de la fuga, así que se da el rango.
- **Calcula el tiempo de retención:** con una presión objetivo, el tiempo mínimo hasta alcanzarla con la cota superior. Vale con el sistema cerrado y a la misma temperatura, no en frío.
- **Guarda y abre sesiones** (`.fugas`): la lista de ensayos con sus ficheros, ventanas, sensores y criterio. Al abrirla se vuelven a analizar, y avisa si un fichero de datos ha cambiado (SHA-256) o no está.
- **Lleva un histórico por criostato:** la cota de la fuga de cada campaña a lo largo del tiempo y sus curvas dP/dt superpuestas, para ver cómo evoluciona. La carpeta del histórico puede estar en la red.
- **Incorpora la lectura del RGA:** compara O2/N2 (32/28) y Ar/N2 (40/28) con los del aire, detecta agua, hidrógeno y helio, y avisa si el RGA y la tendencia de dP/dt se contradicen (por ejemplo, aire en un ensayo clasificado como desgasificación).
- **Valida los umbrales de β:** muestra qué fracción de fuga representan, simula el clasificador y, con ensayos marcados con su referencia (helio o fuga calibrada), estima el exponente de desgasificación de cada sistema y los umbrales equivalentes.
- **Compara ensayos repetidos:** misma dP/dt a igual tiempo desde el cierre indica fuga; dP/dt menor indica desgasificación.
- **Genera un informe PDF en español o en inglés,** de uno o varios ensayos, con tabla resumen, gráficas, modelos y trazabilidad (SHA-256 del fichero, ventana analizada, configuración y versión). También exporta a CSV.
- **Exporta las gráficas para publicaciones** en español o en inglés: PNG a 300 ppp, PDF, EPS y SVG.

## Uso

1. Pulse **Añadir ficheros…** y seleccione uno o varios registros del CryoMonitor.
2. Revise en la pestaña **Datos** la ventana detectada. Puede corregirla arrastrando con el ratón o escribiendo las fechas.
3. Introduzca, si los conoce, el volumen y el caudal admisible. **Copiar criterio y opciones a todos** los aplica a toda la lista.
4. Pulse **ANALIZAR** o **Analizar todos**.
5. Revise **Resultado** y **dP/dt**. Para ensayos repetidos del mismo sistema, selecciónelos con Ctrl+clic y pulse **Comparar seleccionados**.
6. Pulse **Generar informe… (ES / EN)**.

### Sesiones e histórico

- **Archivo › Guardar sesión** (Ctrl+S) y **Abrir sesión** (Ctrl+O). También se abre arrastrando el `.fugas` sobre el `.exe`. Si se mueve la carpeta con la sesión y los datos, se encuentran solos.
- **Añadir al histórico:** indique el nombre en el campo **Criostato** y pulse **Añadir al histórico** con los ensayos analizados seleccionados. Volver a añadir un ensayo lo actualiza; no lo duplica.
- **Pestaña Histórico:** muestra la cota de cada ensayo frente a la fecha y las dP/dt de todas las campañas superpuestas. Si la dP/dt se mantiene a igual tiempo desde el cierre, es fuga; si baja de una campaña a otra, desgasificación. Al seleccionar filas en la tabla, se resaltan sus curvas. Exporta a CSV.
- **Carpeta del histórico:** se elige en el menú **Histórico** y se recuerda para el usuario. Cada criostato es un fichero `<nombre>.historico.json`.

### Modo por lotes (sin ventana)

Analiza todos los registros de una carpeta y deja en `<carpeta>\Informes_lote` un informe PDF, un CSV con un ensayo por fila y un registro de lo analizado y lo omitido.

- **Arrastrando:** suelte la carpeta sobre `DET_FUGAS_IAC_V3.exe` (o sobre `analizar_lote.bat` si usa el código). Al terminar aparece un resumen.
- **Desde la consola:**

  ```bat
  DET_FUGAS_IAC_V3.exe --lote "C:\ruta\carpeta" --volumen 140 --qadm 1e-6 --pobj 1e-3 --idioma en
  ```

  Otras opciones: `--incert`, `--area`, `--unidad`, `--comparar`, `--recursivo`, `--sin-modelos`, `--sin-pdf`, `--salida`. Con `--criostato NOMBRE` (y opcionalmente `--historico-dir`), los ensayos se añaden también al histórico de ese criostato.
- **Con fichero de configuración:** copie `analizador_lote_ejemplo.ini` a la carpeta como `analizador_lote.ini` y rellene los datos del criostato. Los argumentos tienen prioridad.

Los ficheros de temperaturas de la carpeta se asocian solos a los de presión con los que coinciden en el tiempo. Las ventanas de ensayo se detectan automáticamente y nadie las revisa; el informe lo advierte. Para un ensayo dudoso, revíselo en la ventana.

## Ejecutar desde el código

Requiere Python 3.10 a 3.12 con tkinter (incluido en el instalador de python.org).

```bat
py -m pip install -r requirements.txt
py analizador_fugas_v3.py
```

En Windows, `ejecutar_v3.bat` comprueba el entorno, ofrece instalar los paquetes que falten y arranca el programa.

## Tests

```bat
py -m pip install pytest
py -m pytest -q tests
```

Los tests usan curvas sintéticas con fuga conocida. Comprueban, entre otras cosas, que la cota superior nunca queda por debajo de la fuga real. Los tests con ficheros reales se saltan si no está la carpeta `Ejemplos de datos`.

## Compilar el ejecutable

- **En local:** `build_exe.bat` crea un entorno aislado, pasa los tests y genera `dist\DET_FUGAS_IAC_V3.exe` con PyInstaller.
- **En GitHub:** el flujo `.github/workflows/compilar-exe.yml` compila en Windows cada vez que se sube una etiqueta `v*`. Antes de publicar el `.exe` en Releases, lo prueba con `--autotest` (análisis, PDF y un lote, sin ventanas).

## Estructura

| Fichero | Contenido |
|---|---|
| `nucleo_fugas.py` | Lectura, detección, análisis, modelos y criterio. No depende de la interfaz. |
| `graficos.py` | Gráficas, compartidas por la ventana y el informe. |
| `informe_pdf.py` | Informe PDF de uno o varios ensayos (ES/EN). |
| `textos.py` | Textos traducibles español/inglés. |
| `analizador_fugas_v3.py` | Interfaz gráfica (Tkinter + matplotlib). |
| `lote.py` | Modo por lotes sin interfaz (`--lote`). |
| `sesion.py` | Guardar y abrir sesiones (`.fugas`). |
| `historico.py` | Histórico de ensayos por criostato. |
| `rga.py` | Lectura del RGA: cocientes frente al aire, firma y cruce con β. |
| `validacion.py` | Validación de los umbrales de β: relación con la fracción de fuga, simulación y ensayos de referencia. |
| `docs/` | Informe de la simulación de β. |
| `analizar_lote.bat`, `analizador_lote_ejemplo.ini` | Lote arrastrando una carpeta y configuración de ejemplo. |
| `comprobar_entorno.py` | Comprobación de dependencias que usa `ejecutar_v3.bat`. |
| `logo_depmec.png`, `icono.png`, `icono.ico` | Logo del Departamento de Mecánica (informe y ventana) e icono del ejecutable. |
| `tests/` | Tests automáticos (pytest). |

## Limitaciones

- Con una sola curva, fuga y desgasificación suelen no ser separables. En ese caso el programa lo indica y la referencia es la cota superior.
- Por encima de ~1e-2 mbar la galga de rango completo mide con la Pirani, cuya lectura depende del gas.
- Los cambios de temperatura durante el ensayo alteran la presión y la desgasificación.
- Si la presión baja al final del ensayo (criobombeo, readsorción, válvula que no cierra), la subida no acota la fuga: el programa da «no acotable» y NO CONCLUYENTE.
- El cambio de hora se corrige para las fechas oficiales de la UE (último domingo de marzo y de octubre).
- El formato del fichero de temperaturas del CryoMonitor se ha supuesto igual al de presiones y está pendiente de validar con un fichero real.
- Los umbrales de β (−0,2 y −0,6) equivalen a una fuga ≥ 88 % y ≤ 54 % de la dP/dt final si la desgasificación decae como 1/t (metales sin hornear). Si decae más despacio (polímeros, elastómeros, MLI; ~1/√t), un ensayo con solo un 67 % de fuga ya sale como «fuga dominante». La cota no se ve afectada. Ver `docs/Validacion_beta_simulacion.pdf` y, con datos propios, **Histórico › Validación de β**.

## Referencias

- Leybold, *Pressure rise and drop tests* (fundamentos de detección de fugas).
- Pfeiffer Vacuum, *Pressure Decay Methods* (Knowledge Hub, 2026).
- EN 13184: Ensayos no destructivos. Ensayo de fugas. Método de cambio de presión.

Historial de cambios: [CHANGELOG.md](CHANGELOG.md).
