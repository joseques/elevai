"use client";

import { useEffect, useRef } from "react";
import { elevator, floorLabel } from "@/lib/elevator-store";

const SAMPLES = 90;

/**
 * Indicador de piso tipo botonera + dos señales en vivo que "escucha" el kit:
 * corriente del motor de puerta y vibración de la cabina.
 */
export function FloorIndicator() {
  const floorRef = useRef<HTMLSpanElement>(null);
  const arrowRef = useRef<HTMLSpanElement>(null);
  const stateRef = useRef<HTMLSpanElement>(null);
  const currentPath = useRef<SVGPathElement>(null);
  const vibPath = useRef<SVGPathElement>(null);

  useEffect(() => {
    const current = new Array(SAMPLES).fill(0);
    const vib = new Array(SAMPLES).fill(0);
    let lastDoors = elevator.doors;
    let raf = 0;
    let t = 0;

    const toPath = (arr: number[], h: number) =>
      arr.map((v, i) => `${i === 0 ? "M" : "L"}${((i / (SAMPLES - 1)) * 100).toFixed(1)},${(h / 2 - v * (h / 2 - 2)).toFixed(1)}`).join(" ");

    const loop = () => {
      t += 1;
      const doorsMoving = Math.abs(elevator.doors - lastDoors) * 40;
      lastDoors = elevator.doors;
      const speed = Math.abs(elevator.velocity);
      // Corriente: picos cuando la puerta se mueve, ruido de base cuando no.
      current.push(Math.min(1, doorsMoving) * (0.75 + 0.15 * Math.sin(t * 0.7)) + (Math.random() - 0.5) * 0.06);
      // Vibración: crece con la velocidad de la cabina.
      vib.push((Math.random() - 0.5) * (0.08 + Math.min(1, speed * 0.9)) * 1.6);
      current.shift();
      vib.shift();
      currentPath.current?.setAttribute("d", toPath(current, 28));
      vibPath.current?.setAttribute("d", toPath(vib, 28));

      if (floorRef.current) floorRef.current.textContent = floorLabel(elevator.stop);
      if (arrowRef.current) {
        const moving = Math.abs(elevator.velocity) > 0.05;
        arrowRef.current.style.opacity = moving ? "1" : "0.15";
        arrowRef.current.textContent = elevator.velocity < 0 ? "▲" : "▼";
      }
      if (stateRef.current) {
        stateRef.current.textContent =
          Math.abs(elevator.velocity) > 0.05 ? "en viaje" : elevator.doors > 0.5 ? "puertas abiertas" : "detenido";
      }
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, []);

  return (
    <div
      className="pointer-events-none fixed right-3 bottom-3 z-30 w-auto rounded-xl md:w-56 border bg-black/55 p-3 font-mono text-[11px] text-muted-foreground shadow-2xl backdrop-blur-md md:right-6 md:bottom-6"
      aria-hidden
    >
      <div className="flex items-center gap-3">
        <div className="flex h-12 w-16 items-center justify-center gap-1 rounded-md border border-primary/30 bg-black text-primary shadow-[inset_0_0_12px_rgba(255,181,71,0.15)]">
          <span ref={arrowRef} className="text-xs transition-opacity">▼</span>
          <span ref={floorRef} className="text-2xl font-semibold tabular-nums [text-shadow:0_0_10px_rgba(255,181,71,0.7)]">6</span>
        </div>
        <div className="hidden leading-tight sm:block">
          <div className="text-foreground">Cabina A</div>
          <span ref={stateRef}>detenido</span>
        </div>
      </div>
      <div className="mt-3 hidden space-y-2 md:block">
        <Signal label="corriente motor puerta" pathRef={currentPath} className="stroke-primary" />
        <Signal label="vibración cabina" pathRef={vibPath} className="stroke-signal" />
      </div>
    </div>
  );
}

function Signal({
  label,
  pathRef,
  className,
}: {
  label: string;
  pathRef: React.RefObject<SVGPathElement | null>;
  className: string;
}) {
  return (
    <div>
      <div className="mb-0.5 flex justify-between">
        <span>{label}</span>
        <span className="text-primary/80">●</span>
      </div>
      <svg viewBox="0 0 100 28" preserveAspectRatio="none" className="h-7 w-full">
        <path ref={pathRef} className={className} fill="none" strokeWidth={1.2} vectorEffect="non-scaling-stroke" />
      </svg>
    </div>
  );
}
