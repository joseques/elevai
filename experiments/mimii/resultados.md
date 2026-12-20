# Prueba 1: detector de anomalías en rieles deslizantes (MIMII, 6 dB)

Datos: MIMII `6_dB_slider` (Zenodo 3384388), 4 rieles (id_00/02/04/06), audio canal 0, 10 s por clip.
Método: por cada riel se aprende "lo normal" solo con clips sanos; se prueba con clips sanos apartados + todos los dañados (misma cantidad).
AUC: 1.0 = separa perfecto, 0.5 = moneda al aire.

| Riel | Regla tonta (volumen) | Huella espectral (Mahalanobis) | Reconstrucción PCA | Detecta con 5% falsas alarmas |
|---|---|---|---|---|
| id_00 | 1.000 | 1.000 | 0.994 | 100% |
| id_02 | 0.986 | 0.992 | 0.965 | 99% |
| id_04 | 0.877 | 1.000 | 0.983 | 100% |
| id_06 | 0.485 | 1.000 | 0.923 | 100% |

Con pocos clips sanos para aprender (AUC Mahalanobis, promedio de 5 sorteos):

| Riel | 5 clips | 10 | 20 | 50 |
|---|---|---|---|---|
| id_00 | 0.999 | 1.000 | 0.999 | 1.000 |
| id_02 | 0.885 | 0.915 | 0.944 | 0.966 |
| id_04 | 0.798 | 0.873 | 0.960 | 0.995 |
| id_06 | 0.649 | 0.772 | 0.826 | 0.939 |

Advertencias: 6 dB es la versión con menos ruido de fábrica; en MIMII los clips dañados se grabaron en sesiones aparte, así que parte de la separación puede venir de condiciones de grabación y no solo de la falla. Las fallas son de laboratorio, no de puertas de ascensor reales.

Scripts: `fetch.py` (descarga), `detect.py` (prueba principal), `fewshot.py` (pocos clips).

# Prueba 2: misma prueba con ruido de fábrica fuerte (-6 dB)

| Riel | Regla tonta (volumen) | Huella espectral (Mahalanobis) | Reconstrucción PCA | Detecta con 5% falsas alarmas (mejor método) |
|---|---|---|---|---|
| id_00 | 1.000 | 0.977 | 0.973 | 100% (volumen) |
| id_02 | 0.988 | 0.802 | 0.799 | 96% (volumen) |
| id_04 | 0.874 | 0.991 | 0.943 | 99% (huella) |
| id_06 | 0.496 | 0.883 | 0.661 | 14% (huella) |

Pocos clips sanos (AUC Mahalanobis): id_00 5:0.87 10:0.86 20:0.93 50:0.93 · id_02 0.64/0.62/0.70/0.73 · id_04 0.58/0.64/0.76/0.90 · id_06 0.51/0.54/0.54/0.64

Lectura: con ruido, las fallas fuertes (que cambian el volumen) se siguen viendo; las sutiles (id_06) se pierden casi del todo. Ningún método gana en todos los rieles. Implica: el sensor tiene que estar pegado a la pieza (vibración por contacto) para no competir con el ruido ambiente, y conviene combinar volumen + huella.
Scripts: `fetch_m6.py` (descarga -6 dB), `results_m6.json`.
