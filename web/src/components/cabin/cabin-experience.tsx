"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useRef, useState } from "react";

import { cn } from "@/lib/utils";
import { cabin, type PortalRect } from "./cabin-store";
import { cabinFloors } from "./cabin-floors";
import { CarPanel } from "./car-panel";

const CabinScene = dynamic(() => import("./cabin-scene"), { ssr: false });

const LAST = cabinFloors.length - 1;
const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);

/** Anima un valor con requestAnimationFrame y resuelve al terminar. */
function tween(ms: number, step: (t: number) => void) {
  return new Promise<void>((resolve) => {
    if (ms <= 0) {
      step(1);
      return resolve();
    }
    const start = performance.now();
    const frame = (now: number) => {
      const t = Math.min(1, (now - start) / ms);
      step(t);
      if (t < 1) requestAnimationFrame(frame);
      else resolve();
    };
    requestAnimationFrame(frame);
  });
}

/** Busca si el gesto lo tiene que consumir un bloque con scroll propio (contenido largo en pantallas chicas). */
function innerCanScroll(target: EventTarget | null, dy: number) {
  let el = target as HTMLElement | null;
  while (el && el !== document.body) {
    if (el.dataset?.floorScroll !== undefined) {
      if (el.scrollHeight <= el.clientHeight + 1) return false;
      return dy > 0 ? el.scrollTop + el.clientHeight < el.scrollHeight - 1 : el.scrollTop > 0;
    }
    el = el.parentElement;
  }
  return false;
}

/**
 * `panelOnlyAtStart`: la botonera se ve sólo en el piso 6 (portada). Al salir se esconde y la cabina
 * ocupa toda la pantalla; vuelve cuando regresás al 6.
 */
export function CabinExperience({ panelOnlyAtStart = false }: { panelOnlyAtStart?: boolean }) {
  const [current, setCurrent] = useState(0); // piso cuyo palier está detrás de la puerta
  const [display, setDisplay] = useState(0); // piso que muestra el display
  const [target, setTarget] = useState<number | null>(null); // botón iluminado
  const [moving, setMoving] = useState(false);
  const [dir, setDir] = useState(1);
  const [doorsOpen, setDoorsOpen] = useState(true);
  const [arrived, setArrived] = useState(0); // cambia en cada llegada: dispara el destello del farol
  const [rect, setRect] = useState<PortalRect | null>(null);
  const [narrow, setNarrow] = useState(false);
  const busy = useRef(false);
  const currentRef = useRef(0);
  const reduced = useRef(false);
  const quietUntil = useRef(0);

  useEffect(() => {
    reduced.current = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const mq = window.matchMedia("(max-width: 767px)");
    const onMq = () => setNarrow(mq.matches);
    mq.addEventListener("change", onMq);
    const raf = requestAnimationFrame(() => {
      onMq();
      // Entrar directo a un piso con #id.
      const fromHash = cabinFloors.findIndex((f) => `#${f.id}` === window.location.hash);
      if (fromHash > 0) {
        currentRef.current = fromHash;
        setCurrent(fromHash);
        setDisplay(fromHash);
      }
    });
    return () => {
      cancelAnimationFrame(raf);
      mq.removeEventListener("change", onMq);
    };
  }, []);

  const goTo = useCallback(async (to: number) => {
    const from = currentRef.current;
    to = Math.max(0, Math.min(LAST, to));
    if (busy.current || to === from) return;
    busy.current = true;
    const k = reduced.current ? 0.1 : 1;
    setTarget(to);
    setMoving(true);
    cabin.dir = to > from ? 1 : -1;
    setDir(cabin.dir);

    // 1. Cierran las puertas.
    setDoorsOpen(false);
    await tween(650 * k, (t) => (cabin.doors = 1 - ease(t)));

    // 2. Con las puertas cerradas cambia el palier, y viaja.
    currentRef.current = to;
    setCurrent(to);
    const floors = Math.abs(to - from);
    let shown = from;
    await tween((700 + floors * 380) * k, (t) => {
      cabin.travel = Math.sin(Math.PI * t);
      const now = from + Math.round(ease(t) * (to - from));
      if (now !== shown) {
        shown = now;
        setDisplay(now);
      }
    });
    cabin.travel = 0;
    setDisplay(to);
    setMoving(false);
    setTarget(null);
    setArrived((n) => n + 1);
    history.replaceState(null, "", to === 0 ? window.location.pathname : `#${cabinFloors[to].id}`);

    // 3. Abren las puertas.
    await tween(220 * k, () => {});
    setDoorsOpen(true);
    await tween(800 * k, (t) => (cabin.doors = ease(t)));
    busy.current = false;
    // Ignora la inercia del trackpad que sigue llegando después del viaje.
    quietUntil.current = performance.now() + 450;
  }, []);

  // Rueda, teclado y swipe: un piso por gesto, como apretar el botón de al lado.
  useEffect(() => {
    let acc = 0;
    let lastWheel = 0;
    const onWheel = (e: WheelEvent) => {
      if (innerCanScroll(e.target, e.deltaY)) return;
      e.preventDefault();
      const now = performance.now();
      if (busy.current || now < quietUntil.current) {
        // Mientras dure el gesto que ya disparó un viaje, no se acumula.
        quietUntil.current = Math.max(quietUntil.current, now + 180);
        acc = 0;
        return;
      }
      if (now - lastWheel > 250) acc = 0;
      lastWheel = now;
      acc += e.deltaY;
      if (Math.abs(acc) > 50) {
        void goTo(currentRef.current + Math.sign(acc));
        acc = 0;
      }
    };
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.closest?.("input, textarea")) return;
      const map: Record<string, number> = {
        ArrowDown: 1,
        PageDown: 1,
        " ": 1,
        ArrowUp: -1,
        PageUp: -1,
      };
      if (e.key in map) {
        e.preventDefault();
        void goTo(currentRef.current + map[e.key]);
      } else if (e.key === "Home") void goTo(0);
      else if (e.key === "End") void goTo(LAST);
    };
    let startY = 0;
    let startTarget: EventTarget | null = null;
    const onTouchStart = (e: TouchEvent) => {
      startY = e.touches[0].clientY;
      startTarget = e.target;
    };
    const onTouchEnd = (e: TouchEvent) => {
      const dy = startY - e.changedTouches[0].clientY;
      if (Math.abs(dy) < 50 || innerCanScroll(startTarget, dy)) return;
      void goTo(currentRef.current + Math.sign(dy));
    };
    window.addEventListener("wheel", onWheel, { passive: false });
    window.addEventListener("keydown", onKey);
    window.addEventListener("touchstart", onTouchStart, { passive: true });
    window.addEventListener("touchend", onTouchEnd, { passive: true });
    return () => {
      window.removeEventListener("wheel", onWheel);
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("touchstart", onTouchStart);
      window.removeEventListener("touchend", onTouchEnd);
    };
  }, [goTo]);

  const floor = cabinFloors[current];
  const panelShown = !panelOnlyAtStart || (current === 0 && !moving);

  return (
    <div className="fixed inset-0 flex flex-col overflow-hidden bg-[#0b0b0c] md:flex-row">
      {/* Cabina: el palier (HTML) queda detrás de la escena 3D, que es transparente en el vano */}
      <div className="relative min-h-0 flex-1">
        <div
          className={cn(
            "absolute overflow-hidden bg-gradient-to-br transition-opacity",
            floor.tint,
            !rect && "inset-0 opacity-0"
          )}
          style={rect ?? undefined}
          inert={!doorsOpen}
          aria-live="polite"
        >
          <span
            className="pointer-events-none absolute -right-4 -bottom-10 text-[14rem] leading-none font-semibold text-white/[0.035] select-none"
            aria-hidden
          >
            {floor.label}
          </span>
          <div className="pointer-events-none absolute inset-x-0 top-0 h-24 bg-gradient-to-b from-[#ffd9a0]/10 to-transparent" />
          <div data-floor-scroll className="relative h-full overflow-y-auto overscroll-contain [scrollbar-width:none]">
            <div className="flex min-h-full flex-col justify-center px-6 py-8 md:px-10 xl:px-14">
              <p className="mb-4 text-sm text-primary">
                {floor.label === "PB" ? "Planta baja" : `Piso ${floor.label}`} · {floor.name}
              </p>
              {floor.content}
            </div>
          </div>
        </div>

        <div className="pointer-events-none absolute inset-0">
          <CabinScene onRect={setRect} narrow={narrow} />
        </div>

        {/* Farol de llegada sobre la puerta */}
        {rect && (
          <div
            className="pointer-events-none absolute flex -translate-x-1/2 gap-2"
            style={{ left: rect.left + rect.width / 2, top: Math.max(6, rect.top - 30) }}
            aria-hidden
          >
            <Lantern on={moving && dir < 0} up />
            <span className="grid h-5 min-w-8 place-items-center rounded-sm border border-black/40 bg-black/80 px-1.5 font-mono text-xs font-bold text-primary [text-shadow:0_0_8px_rgba(255,181,71,0.8)]">
              {cabinFloors[display].label}
            </span>
            <Lantern on={moving && dir > 0} />
            <span key={arrived} className="absolute inset-0 -m-2 rounded-full bg-primary/40 opacity-0 blur-md motion-safe:animate-[ping_0.9s_ease-out_1]" />
          </div>
        )}
      </div>

      <div
        className={cn(
          "shrink-0 overflow-hidden transition-[width,max-height] duration-700 ease-in-out motion-reduce:transition-none md:max-h-none",
          panelShown ? "max-h-64 md:w-[340px]" : "max-h-0 md:w-0"
        )}
        inert={!panelShown}
      >
        <CarPanel
          floors={cabinFloors}
          display={display}
          current={current}
          target={target}
          moving={moving}
          dir={dir}
          onSelect={goTo}
        />
      </div>
    </div>
  );
}

function Lantern({ on, up }: { on: boolean; up?: boolean }) {
  return (
    <span
      className={cn(
        "grid size-5 place-items-center rounded-sm border border-black/40 bg-black/70 text-[10px] transition-colors",
        on ? "text-primary [text-shadow:0_0_8px_rgba(255,181,71,0.9)]" : "text-white/15"
      )}
    >
      {up ? "▲" : "▼"}
    </span>
  );
}
