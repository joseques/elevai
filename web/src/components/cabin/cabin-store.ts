/**
 * Estado de la cabina compartido entre la línea de tiempo (React) y la escena 3D.
 * Mutable a propósito: la escena lo lee en cada frame sin re-renderizar.
 */
export const cabin = {
  /** 0 = puertas cerradas, 1 = abiertas. */
  doors: 1,
  /** 0..1, cuánto "empuja" el viaje en este momento (arranque y frenado suaves). */
  travel: 0,
  /** +1 bajando, -1 subiendo. */
  dir: 1,
};

export type PortalRect = { left: number; top: number; width: number; height: number };
