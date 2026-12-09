# Historial de cambios

## v3.5.0 (diciembre 2026)

- **Lectura del RGA** (botón «Lectura del RGA…», un registro por ensayo).
  - Picos de las masas 2, 4, 14, 16, 17, 18, 28, 32, 40 y 44 en las unidades del aparato.
  - Compara O2/N2 (32/28) y Ar/N2 (40/28) con los del aire (0,27 y 0,012, con un margen de un factor 3) y detecta agua, hidrógeno y helio.
  - Avisa si el RGA y la tendencia de dP/dt se contradicen: aire en un ensayo de desgasificación (posible fuga enmascarada), o fuga sin aire.
  - Aparece en el resultado, el informe, el CSV, el histórico y la sesión.
- **Validación de los umbrales de β.**
  - Relación exacta entre β (ajustado en la última media década) y la fracción de fuga al final φ: β = −ln(φ + (1−φ)·√10ⁿ)/ln √10. Con n = 1, los umbrales actuales equivalen a φ ≥ 88 % y ≤ 54 %.
  - Simulación de 990 casos (`docs/Validacion_beta_simulacion.pdf`): la clasificación depende sobre todo de n, no de la duración ni del ruido. Con n = 0,5 nunca sale desgasificación, y con un 70 % de fuga ya sale «fuga dominante». La cota cubrió la fuga en el 99,7 % de los casos (3 fallos, todos de fuga pura, lo esperable con 2σ).
  - En el histórico, **Referencia…** marca lo que se sabe por otra vía: fuga medida con helio, estanco con helio o fuga calibrada. **Validación de β…** compara con la clasificación y, con 3 o más ensayos, estima el n efectivo y los umbrales equivalentes.

## v3.4.0 (diciembre 2026)

- **Sesiones.** Menú **Archivo** › Guardar sesión (Ctrl+S) y Abrir sesión (Ctrl+O), en un fichero `.fugas` (JSON).
  - Guarda cada ensayo con su fichero y SHA-256, la ventana (como fechas), los sensores, las temperaturas y el criterio.
  - Al abrirla se vuelven a analizar los ensayos. Avisa si un fichero ha cambiado o no está, y encuentra los datos si se movió la carpeta entera.
  - Al salir, pregunta si hay cambios sin guardar.
- **Histórico por criostato.**
  - Nuevo campo **Criostato** y botón **Añadir al histórico**: guarda el resumen y la curva dP/dt de cada ensayo en `<criostato>.historico.json`, en una carpeta configurable que puede estar en la red. Volver a añadir un ensayo lo actualiza.
  - Nueva pestaña **Histórico**: cota de cada campaña frente a la fecha, dP/dt de todas las campañas superpuestas con las seleccionadas resaltadas, tabla, exportación a CSV y quitar entradas.
- **Lote:** `--criostato` (o `criostato` en el `.ini`) añade los ensayos analizados al histórico.

## v3.3.0 (diciembre 2026)

- **Modo por lotes sin interfaz.** `--lote <carpeta>`, o arrastrar la carpeta sobre el `.exe` o sobre `analizar_lote.bat`. Analiza todos los ensayos de todos los registros y genera un informe PDF, un CSV con un ensayo por fila y un registro de lo analizado y lo omitido. El criterio se da por argumentos o con `analizador_lote.ini`, y los ficheros de temperaturas se asocian solos. El informe advierte de que las ventanas no se han revisado.
- **Tiempo de retención.** Nuevo campo **Presión objetivo (mbar)**. Da el tiempo mínimo hasta alcanzarla con la cota superior de la fuga, válido con el sistema cerrado y a la misma temperatura.
- **Otras unidades de caudal:** Pa·m³/s, Torr·L/s, atm·cm³/s y sccm.
- **Equivalente en helio** de la cota, como rango: ×0,93 en flujo viscoso y ×2,7 en flujo molecular (Leybold, *Fundamentals of leak detection*, §2.2), con el régimen probable cuando el caudal lo permite.
- **CSV con columnas fijas,** común a la ventana y al modo por lotes. Los textos con `;` van entre comillas.
- El `--autotest` del ejecutable también prueba el modo por lotes.

## v3.2.1 (noviembre 2026)

Correcciones tras una revisión externa del código. Cada una tiene su test de regresión.

- **Presión que baja al final del ensayo.** Nuevo diagnóstico **PRESIÓN DESCENDENTE**: la fuga queda «no acotable» y el veredicto es NO CONCLUYENTE. Antes salía una cota negativa y el veredicto APTO.
- **Lecturas ≤ 0 o no numéricas.** Ya no cortan el ensayo (antes cuatro ceros seguidos se tomaban como re-bombeo). La caída tiene que mantenerse al menos 5 min para considerarse re-bombeo.
- **Incertidumbre de β.** A los pesos les faltaba el factor ln(10)², y σ(β) salía hasta 2,3 veces mayor. No cambia ningún diagnóstico de los ejemplos; solo afecta a casos en el límite.
- **Cabecera separada por tabuladores.** Se leen bien los nombres de columna.
- **Cambio de hora** (último domingo de octubre y de marzo). Se detecta y se corrige la base de tiempos sin perder datos. Si el contador de segundos del CryoMonitor también salta, se trata como un hueco real.
- **Mensajes de NO CONCLUYENTE más precisos.** Con fuga dominante, indica si lo que impide decidir es la incertidumbre del volumen o la de la pendiente. También hay mensajes propios para «sin subida significativa» y para ensayos no estacionarios.
- **Informe:** columna de veredicto más ancha en la tabla resumen.

## v3.2.0 (noviembre 2026)

- **Carga de gas específica.** Nuevo campo **Superficie interna (cm²)**. Con el volumen y la superficie se calcula q = V·(dP/dt)/A al final del ensayo, en mbar·L·s⁻¹·cm⁻² y en Pa·m³·s⁻¹·m⁻², con su incertidumbre y su cota. Aparece en el resultado, en el informe PDF y en el CSV.
- **Exportar gráficas…** dP/dt, subida P(t), serie completa con temperaturas y, con dos o más ensayos seleccionados, la comparación. En español o en inglés; PNG a 300 ppp, PDF, EPS y SVG.
- **Aviso** si el fichero de temperaturas no coincide en fechas con el de presiones.
- **Gráficas más legibles:** la leyenda de dP/dt ya no tapa la cota y la etiqueta «cierre» ya no se superpone a la leyenda.

## v3.1.0 (noviembre 2026)

- **Varios ensayos a la vez.**
  - **Añadir ficheros…** admite selección múltiple, y cada cierre de válvula detectado es un ensayo de la lista (un mismo fichero puede tener varios).
  - Cada ensayo guarda su ventana, sus sensores, su criterio y sus opciones.
  - Nuevos botones **Analizar todos** y **Copiar criterio y opciones a todos**. Los ensayos se renombran con doble clic.
- **Comparar seleccionados:** compara los ensayos marcados en la lista.
- **Generar informe… (ES / EN):**
  - Informe PDF en español o en inglés del ensayo actual, de los seleccionados o de todos.
  - Incluye tabla resumen y, opcionalmente, la comparación entre ensayos.
  - Analiza antes los ensayos que falten.
- **Detección más robusta.** Descarta los falsos cierres causados por caídas momentáneas del sensor de la turbo y las ventanas en las que la cámara no sube.
- **Modo `--autotest`:** análisis y PDF sin ventanas, usado por la compilación automática.

## v3.0.1

- **`ejecutar_v3.bat` más robusto:**
  - Busca Python (`py -3` o `python`).
  - Comprueba los paquetes con `comprobar_entorno.py` y ofrece instalar los que falten.
  - Si algo falla, deja la ventana abierta con el error.
- **El programa abre aunque falte `fpdf2`,** que solo se necesita para el informe PDF.
- **Errores de arranque visibles:** si el arranque falla, se muestra el error y se guarda en `error_v3.log`.

## v3.0.0 (versión inicial de la v3)

Rehecha a partir de la revisión del prototipo V1/V2.

- **Diagnóstico:**
  - El resultado principal se calcula sin modelo: la cota superior de la fuga es dP/dt final + 2σ.
  - Se añaden dP/dt en ventanas logarítmicas y el exponente β al final del ensayo.
  - Se sustituyen el criterio R² ≥ 0,92 (V1) y el criterio A > L·T (V2).
  - La fuga solo se estima si es separable de la desgasificación. Si no lo es, se indica.
  - Modelos P(t) con parámetros escalados, varios puntos de partida, τ ≤ T, AIC, IC de L y avisos.
  - Si un ajuste falla, ya no se diagnostica «fuga» por defecto.
  - Se detectan los ensayos no estacionarios.
  - Criterio APTO / NO APTO / NO CONCLUYENTE.
  - Comparación de ensayos repetidos.
- **Datos:**
  - Columnas leídas de la cabecera y tiempo por fecha y hora.
  - Detección del cierre (confirmado con el lado turbo) y del final del ensayo.
  - Corrección del escalón Pirani/cátodo frío, eliminación de picos y exclusión del transitorio inicial.
  - Avisos de zona Pirani y de unidades. Fichero de temperaturas opcional.
- **Software:**
  - Cálculo separado de la interfaz, tests automáticos e informe PDF trazable.
  - Exportación CSV y análisis en segundo plano.
