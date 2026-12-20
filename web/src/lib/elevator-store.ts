/**
 * Estado compartido entre el scroll, la escena 3D y el indicador de piso.
 * Es un objeto mutable (no estado de React) para que el scroll no re-renderice nada:
 * la escena y el HUD lo leen en cada frame.
 */
export const FLOOR_COUNT = 7;
export const FLOOR_HEIGHT = 4;

export const elevator = {
  /** 0 = arriba de todo (primer sección), 1 = planta baja (última sección). */
  progress: 0,
  /** Posición continua de la cabina en "paradas": 0 = piso más alto, FLOOR_COUNT - 1 = PB. */
  stop: 0,
  /** Velocidad en paradas por segundo (con signo: + baja). */
  velocity: 0,
  /** Apertura de puertas, 0 cerrada, 1 abierta. */
  doors: 0,
};

/** Número de piso que se muestra en el indicador para una parada. */
export function floorLabel(stop: number) {
  const floor = FLOOR_COUNT - 1 - Math.round(stop);
  return floor <= 0 ? "PB" : String(floor);
}

const smoothstep = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/**
 * Lleva el progreso de scroll a una posición de cabina con "paradas":
 * la cabina queda quieta mientras la sección está centrada y viaja entre secciones.
 */
export function stopFromProgress(progress: number) {
  const f = Math.min(1, Math.max(0, progress)) * (FLOOR_COUNT - 1);
  const base = Math.floor(f);
  const u = f - base;
  return Math.min(FLOOR_COUNT - 1, base + smoothstep(0.28, 0.72, u));
}

/** Las puertas abren sólo cuando la cabina está detenida en un piso. */
export function doorsFromStop(stop: number) {
  const d = Math.abs(stop - Math.round(stop));
  return 1 - smoothstep(0.004, 0.06, d);
}
