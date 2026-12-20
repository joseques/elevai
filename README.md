# elevai

Simulador de ascensor para desarrollar un kit externo de detección de fallas. Primer modelo: puerta con operador **Siemens SIDOOR AT40** sobre un ascensor de tracción típico de Buenos Aires.

## Capas

| Capa | Archivo | Qué hace |
|---|---|---|
| Física completa | `elevsim/plant_elevator.py` | Un solo sistema Chrono: máquina con reductor, polea, cables elásticos (EA/L), cabina, contrapeso, freno y la puerta montada en la cabina |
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
python export_full.py viewer/trips.json          # datos del visor
```

El visor (`viewer/`) es una página estática con three.js que reproduce lo que calculó Chrono. `experiments/mimii/` tiene la prueba con audios reales de rieles (MIMII).
