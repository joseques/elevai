# elevai

Simulador de ascensor para desarrollar un kit externo de detección de fallas. Primer modelo: puerta con operador **Siemens SIDOOR AT40** sobre un ascensor de tracción típico de Buenos Aires.

## Capas

| Capa | Archivo | Qué hace |
|---|---|---|
| Física completa | `elevsim/plant_elevator.py` | Un solo sistema Chrono donde cada pieza que se mueve es un cuerpo: polea de tracción y rotor del motor unidos por un reductor rígido (`ChShaftsGear`), zapatas de freno con resorte e imán, limitador de velocidad y polea tensora movidos por la cabina, polea de desvío movida por el contrapeso, cables elásticos (EA/L), cabina, contrapeso, puerta SIDOOR con polea de correa y rodillos, y una puerta de piso por piso que la cabina arrastra con el patín |
| Geometría | `elevsim/geometry.py` | Corte del edificio (foso, pisos, sala de máquinas) y formas visuales de cada cuerpo, en Chrono y para el visor |
| Topología del kit | `elevsim/kit_modules.py` | Base madre en sala de máquinas, módulo controlador y pinza cableados, módulos inalámbricos en cabina, contrapeso y foso |
| Variador | `elevsim/drive.py` | Lazo de velocidad, perfil por distancia según encoder, nivelación con imanes de piso, secuencia de freno |
| Corrida completa | `elevsim/sim_full.py` | Viaje tras viaje, con pasajeros que cambian la carga |
| Física solo puerta | `elevsim/plant_door.py` | Puerta en Project Chrono: motor → polea → correa → puerta de cabina acoplada a la de piso (cerrador, umbral, rozamiento, topes) |
| Controlador de puerta | `elevsim/door_controller.py` | Lógica tipo SIDOOR: perfil de velocidad, PI, límite de 150 N, reversa por obstáculo, relés |
| Controlador de ascensor | `elevsim/car_controller.py` | Viajes, piso, dirección, órdenes de abrir y cerrar |
| Cables | `elevsim/bus.py` | Señales entre partes. El kit recibe un `Tap` de solo lectura |
| Sensores | `elevsim/sensors.py` | Pinza amperométrica, acelerómetro en el colgador |
| Kit externo | `elevsim/kit.py` | Solo escucha: cables del controlador + sus dos sensores. Corta ciclos y saca features |
| Fallas | `elevsim/faults.py` | Rodillos gastados, correa floja, colgador desalineado, umbral sucio, cerrador débil |
| Modelo | `elevsim/model_sidoor_at40.py` | Parámetros con su origen: `manual`, `en81` o `estimate` |

## Correr

```bash
# PyChrono 10 vía conda (el paquete "pychrono" de pip es otro proyecto)
micromamba create -n chrono -c projectchrono -c conda-forge python=3.12 pychrono=10.0.0 numpy scikit-learn
python run_experiment.py results.json        # solo puerta
python run_full_experiment.py results_full.json   # ascensor completo
python export_scene.py viewer/                 # formas + pose de cada cuerpo, cuadro por cuadro, para el visor
python live_chrono.py [falla] [severidad]      # en vivo en la ventana 3D de Chrono (VSG)
```

El visor (`viewer/`) es una página estática con three.js que no calcula nada: pone cada cuerpo en la posición y el giro que exportó Chrono (100 cuadros por segundo). Solo los cables se dibujan entre sus puntos de enganche. `experiments/mimii/` tiene la prueba con audios reales de rieles (MIMII).
