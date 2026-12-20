# Datos reales de fallas por componente

Resumen de lo que se encontró (diciembre 2026) para calibrar el simulador con números reales.
Los valores están en código en `elevsim/failure_data.py`, cada uno con su fuente.

## 1. Cuánto falla cada parte: la mejor fuente es una ciudad china entera

El dato más útil es un estudio de 2025 con **19.930 intervenciones de emergencia en 2023 sobre 211.432 ascensores**
de una ciudad china ([Appl. Sci. 15(15) 8644](https://www.mdpi.com/2076-3417/15/15/8644)). Da 0,094 intervenciones
por ascensor por año y las reparte así:

| Subsistema | % de todas | Detalle que coincide con el simulador |
|---|---|---|
| Puertas | 26,3 % | cerradura 6,2 %, operador 4,4 %, contacto 2,7 %, patín-rodillo 2,1 %, **rueda del colgador 1,5 %**, guiado 0,8 % |
| Causa humana | 22,8 % | **basura que traba la puerta 11,8 %** (la causa individual más grande), puerta deformada 2,3 % |
| Externas | 12,1 % | corte de luz 2,5 %, agua 1,7 %, sala de máquinas recalentada 0,6 % |
| Control eléctrico | 10,6 % | |
| Protecciones de seguridad | 10,0 % | |
| Accionamiento eléctrico | 8,6 % | |
| Cabina | 3,4 % | |
| Tracción (cables, polea) | 3,3 % | |
| Guías y contrapeso | 2,8 % | |

Los datos crudos no son públicos (los tiene el centro de emergencias de Hangzhou). El simulador ya modela
el 25 % de estas causas; lo que más pesa y falta es **cerradura y contacto de puerta** (8,9 %).

Para el motor: en todas las encuestas grandes de motores de inducción, **los rodamientos son 41-51 %** de las fallas,
el estator 16-36 % y el rotor 5-9 %, con 3 a 7 fallas cada 100 motores por año (EPRI 1982, IEEE-IAS 1985, Bonnett 2008).

## 2. Hasta dónde se degrada cada pieza: límites reales

| Pieza | Límite real | Fuente |
|---|---|---|
| Cables | Se descartan con 6,25 % menos de diámetro (3,1 % si hay óxido rojo), 32 alambres rotos por paso repartidos o 10 juntos, o más de 1 rotura en el valle | ASME A17.6 vía Elevator World y TSSA |
| Cables | Estiramiento permanente 0,45-1 % del largo en las primeras semanas; el módulo **sube** ~20 % con el uso | Elevator World (AISI, CIMAF) |
| Freno | Entrehierro 0,6 ± 0,1 mm, máximo 0,8 mm; cinta con 3 mm mínimo | Manual ZIEHL-ABEGG ZAS |
| Freno | Debe abrir en menos de 0,5 s y con 80 % de la tensión nominal; una prueba real midió 0,87 s en un lado | IOS Press ATDE231158 |
| Reductor sin fin | Juego máximo 3 mm medido a 260 mm de radio (2,2 mm con picado); carcasa hasta 80 °C; aceite a los 3 años y después cada 6 | ZIEHL-ABEGG ZAS |
| Motor | Vibración ISO 20816-3, base rígida: bueno < 1,4 mm/s, aceptable < 2,8, limitado < 4,5, peligroso por encima | ISO 20816-3 (vía vibromera) |
| Cabina | Vibración horizontal < 25 milli-g pico a pico; un ascensor malo midió 58 mg vertical | Lift & Escalator Library 00000087 |

## 3. Qué choca con el simulador actual

* **Desgaste de cables (`rope_wear`)**: hoy baja la rigidez hasta 60 %. En la realidad un cable se descarta con
  6,25 % menos de diámetro, o sea ~12 % menos de sección, y el módulo incluso sube con el uso. Con datos reales,
  severidad 1 debería ser ~12 % menos de rigidez, más el estiramiento permanente (el coche queda más abajo y hay
  que acortar cables). La señal real del desgaste no es el rebote: son los alambres rotos y la nivelación que se corre.
* **Freno (`brake_wear`)**: el escenario de 4 mm de desgaste sin reajuste es posible como "nadie lo mantiene",
  pero el entrehierro real se pasa del máximo con solo 0,2 mm. El kit debería avisar mucho antes de los 4 mm.
* **Rodamiento del motor**: conviene expresar la vibración del modelo en mm/s rms para compararla con las zonas ISO.
* **Basura en el umbral (`dirty_sill`)** es, con datos reales, la falla más frecuente del catálogo; vale la pena
  que sea la primera en el kit.

## 4. Datos crudos que se pueden bajar

| Dataset | Qué tiene | Sirve para |
|---|---|---|
| MIMII (Zenodo) | Sonido de máquinas reales sanas y con falla | Ya usado (slider) |
| Huawei Munich, [Zenodo 3653909](https://zenodo.org/records/3653909) | 112.000 muestras a 4 Hz de una puerta de cabina real: rodamiento, humedad, vibración. Sin etiquetas de falla | Poco: sirve de ruido de fondo de una puerta sana |
| [Zenodo 15613954](https://zenodo.org/records/15613954) | Corriente y vibración de un ascensor real con motor PMSM, sano y con falla | El mejor para el motor, pero está restringido (acceso pedido) |
| SOON motor vibrations, [Zenodo 6473455](https://zenodo.org/records/6473455) | Vibración de motores eléctricos de laboratorio (35 MB) | Firmas de rodamiento |
| NASA IMS, XJTU-SY, FEMTO | Rodamientos llevados hasta la rotura | La curva real de cómo crece la vibración de un rodamiento hasta romperse |
| [Figshare 26807974](https://figshare.com/articles/dataset/Traction_Elevator_Predictive_maintenance_XLSX/26807974) | 1.416 muestras de velocidad, aceleración y vibración de un ascensor de tracción | Chico; el host está bloqueado en este entorno |

No se encontró ninguna base pública con tiempos de falla (Weibull) por componente de ascensor. Las empresas
(Otis, Schindler, KONE) no publican sus datos de callbacks.
