"""Brake degradation scenarios over time, as states of the brake model in plant_elevator.

Each scenario maps a day number to plant parameters. Day 0 is a brake just adjusted by the
technician. The unsafe point is computed from the model, not guessed:
  * holding: the closed brake must hold 125 % of rated load (static unbalance at the sheave);
  * applying: the shoes must reach the drum after the release signal drops;
  * lifting: while running, the linings must not rub the drum.
"""
import numpy as np

# unbalance at the sheave with 125 % of rated load (car 600 kg + 562.5 kg vs counterweight 802.5 kg)
HOLD_125 = (600.0 + 1.25 * 450.0 - 802.5) * 9.81 * 0.30

SCENARIOS = {
    "lining_wear": dict(
        label="Desgaste de las cintas sin reajuste", days=360,
        note="0,33 mm por mes: lo normal en un freno que frena en cada parada si nadie lo reajusta",
        params=lambda d: dict(brake_wear=0.004 * d / 360)),
    "oil": dict(
        label="Aceite del reductor en el tambor", days=21,
        note="un retén que pierde: la fricción baja de golpe en tres semanas",
        params=lambda d: dict(brake_mu=1.0 - 0.65 * d / 21)),
    "sticking": dict(
        label="Perno o émbolo que se traba", days=40,
        note="óxido o grasa seca en los pernos de los brazos y en el émbolo",
        params=lambda d: dict(brake_stick=1600.0 * d / 40)),
    "spring": dict(
        label="Resorte que pierde fuerza", days=60,
        note="fatiga del resorte de cierre",
        params=lambda d: dict(brake_spring=1.0 - 0.45 * d / 60)),
}


def sample_days(key, n=9):
    D = SCENARIOS[key]["days"]
    return [round(D * k / (n - 1), 2) for k in range(n)]
