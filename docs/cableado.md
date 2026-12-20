# Cableado del tablero y conexiones del kit

Así está cableado el modelo de Chrono (`elevsim/wiring.py`). El tablero es un tablero genérico de microprocesador con variador para un ascensor a tracción con reductor. Los nombres de los bornes siguen la práctica común, pero **cambian según la marca del tablero**: antes de conectar el kit hay que verificarlos con el esquema eléctrico de cada equipo.

## Recorrido de los cables

- **Bandeja portacables** colgada del techo de la sala de máquinas, a 2,25 m del piso: un tramo a lo largo de la pared del fondo y otro sobre la máquina.
- **Del tablero a la máquina**, por la bandeja y bajando a cada equipo: cable de potencia del motor (a la bornera del motor, entra por un prensacable lateral), cable del freno (al imán), cable del encoder (a la tapa trasera del motor).
- **Por el piso**, en una canaleta junto a la pared izquierda: la alimentación desde el interruptor principal (que baja del techo en caño) y el cable del contacto del limitador.
- **Del hueco**, subiendo por una canaleta vertical en la pared izquierda y entrando al tablero por abajo: cerraduras de las puertas de piso (una caja por piso), finales de carrera arriba y abajo, cableado del foso (stop, luz, tomacorriente) y la caja del medio del hueco donde se fija el cable viajero.
- **En la cabina**, el cable viajero sube por atrás hasta la caja de inspección del techo. De ahí, por una canaleta sobre el techo, salen la alimentación y el comando del SIDOOR AT40. Al AT40 llegan también la cortina de luz y el contacto de puerta. Del AT40 sale el cable al motor M3. El sensor de zona de puerta lee los imanes de la pared en cada piso.

## Cómo se conecta el kit (solo escucha)

- **Módulo controlador**: módulo amarillo en el riel DIN de abajo, al lado de la bornera X1. Le salen 16 cables naranjas que entran a la canaleta y van a los bornes marcados abajo con "kit", incluidos +24 V y 0 V para alimentarse. Tiene entradas aisladas y no puede mandar nada al tablero. Un cable sube por el prensacable de arriba y va por la bandeja hasta la base madre.
- **Pinza del motor de tracción**: sensor de corriente de núcleo partido que abraza la fase U entre el variador y el cable del motor, adentro del tablero. Su cable va con el del módulo controlador hasta la base madre.
- **Base madre**: caja en la pared del fondo de la sala de máquinas, con antena. Recibe los dos cables, se alimenta con los 24 V que le trae el módulo controlador y recibe por radio los demás módulos.
- **Módulo de cabina**: en el techo de cabina. Se alimenta del circuito de luz de la caja de inspección. Adentro de esa caja, una pinza abraza el cable de fase que alimenta al AT40. Un acelerómetro está atornillado al travesaño del chasis.
- **Acelerómetro de la hoja** (a pila), **módulo de contrapeso** (a batería) y **módulo del foso** (enchufado al tomacorriente del foso): todos por radio.

## Bornera X1

| Borne | Qué lleva | Lo lee el kit |
|---|---|---|
| L1 | Alimentación 3x380 V, fase 1 |  |
| L2 | Alimentación, fase 2 |  |
| L3 | Alimentación, fase 3 |  |
| N | Neutro |  |
| PE | Tierra |  |
| U | Motor de tracción U |  |
| V | Motor de tracción V |  |
| W | Motor de tracción W |  |
| PE | Tierra del motor |  |
| B+ | Bobina del freno + |  |
| B- | Bobina del freno - |  |
| +24 | Comando +24 V | alimentación del kit |
| 0V | Comando 0 V | alimentación del kit |
| S1 | Serie: limitador de velocidad |  |
| S2 | Serie: stop del foso |  |
| S3 | Serie: finales de carrera |  |
| S4 | Serie: cerraduras de piso |  |
| S5 | Serie: contacto de puerta de cabina |  |
| S6 | Serie: stop del techo de cabina |  |
| SUB | Orden subir (bobina K1) | dir_up |
| BAJ | Orden bajar (bobina K2) | dir_down |
| FR | Liberar freno (bobina KB) | brake_release |
| ZP | Zona de puerta (sensor magnético) | door_zone |
| P1 | Piso, bit 1 | floor |
| P2 | Piso, bit 2 | floor |
| P4 | Piso, bit 4 | floor |
| RS | Cambio de velocidad, subida |  |
| RB | Cambio de velocidad, bajada |  |
| PES | Pesacargas 0-10 V | load_kg |
| EA | Encoder canal A |  |
| EB | Encoder canal B |  |
| AP | Orden abrir puerta | cmd_open |
| CP | Orden cerrar puerta | cmd_close |
| PA | Puerta abierta | door_opened |
| PC | Puerta cerrada | door_closed |
| OB | Obstáculo / reapertura | obstacle |
| CL | Cortina de luz | light_curtain |
| LC | Luz de cabina, fase |  |
| LN | Luz de cabina, neutro |  |
| AL | Alarma |  |
