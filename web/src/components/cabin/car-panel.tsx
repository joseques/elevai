"use client";

import { useEffect, useRef } from "react";

import { cn } from "@/lib/utils";
import { cabin } from "./cabin-store";
import type { CabinFloor } from "./cabin-floors";

const steel =
  "bg-[linear-gradient(100deg,#7f8790_0%,#c5cad0_22%,#9ba3ac_48%,#d3d7dc_70%,#8e969f_100%)]";
const brushed =
  "before:pointer-events-none before:absolute before:inset-0 before:bg-[repeating-linear-gradient(0deg,rgba(255,255,255,0.07)_0px,rgba(255,255,255,0.07)_1px,rgba(0,0,0,0.05)_2px,transparent_3px)] before:content-['']";
const engraved = "text-[#2b2f35] [text-shadow:0_1px_0_rgba(255,255,255,0.55)]";

/** Botonera de cabina: display, un botón por piso y la pantalla del kit. Es la navegación del sitio. */
export function CarPanel({
  floors,
  display,
  current,
  target,
  moving,
  dir,
  onSelect,
}: {
  floors: CabinFloor[];
  display: number;
  current: number;
  target: number | null;
  moving: boolean;
  dir: number;
  onSelect: (i: number) => void;
}) {
  const shown = floors[display];

  return (
    <nav
      aria-label="Pisos"
      className={cn(
        "relative z-10 flex shrink-0 flex-col border-black/50 shadow-[0_0_40px_rgba(0,0,0,0.6)]",
        "h-auto w-full border-t md:h-full md:w-[340px] md:min-w-[340px] md:border-t-0 md:border-l",
        steel,
        brushed
      )}
    >
      <div className="relative flex items-center gap-3 px-4 pt-3 md:flex-col md:items-stretch md:gap-0 md:px-7 md:pt-8">
        <div className={cn("hidden items-baseline justify-between md:flex", engraved)}>
          <span className="text-lg font-semibold tracking-tight">ElevAI</span>
          <span className="text-[11px]">Cabina A</span>
        </div>

        {/* Display */}
        <div
          className="flex h-14 shrink-0 items-center justify-center gap-2 rounded-lg border border-black/60 bg-[#060606] px-4 shadow-[inset_0_2px_10px_rgba(0,0,0,0.9),0_1px_0_rgba(255,255,255,0.5)] md:mt-5 md:h-24 md:gap-3"
          aria-live="polite"
        >
          <span
            className={cn(
              "text-sm transition-opacity md:text-xl",
              moving ? "text-primary opacity-100" : "opacity-0"
            )}
            aria-hidden
          >
            {dir > 0 ? "▼" : "▲"}
          </span>
          <span className="font-mono text-3xl font-bold text-primary tabular-nums [text-shadow:0_0_14px_rgba(255,181,71,0.75)] md:text-6xl">
            {shown.label}
          </span>
          <span className="sr-only">{`Piso ${shown.label}, ${shown.name}`}</span>
        </div>

        <KitScreen />
      </div>

      {/* Botones */}
      <ol className="relative flex justify-between gap-1.5 overflow-x-auto px-4 py-3 [scrollbar-width:none] md:mt-6 md:flex-1 md:flex-col md:gap-0 md:overflow-visible md:px-7 md:py-0">
        {floors.map((f, i) => {
          const lit = target === i || (!moving && current === i);
          return (
            <li key={f.id} className="md:flex-1 md:max-h-16">
              <button
                type="button"
                onClick={() => onSelect(i)}
                aria-current={current === i && !moving ? "page" : undefined}
                className="group flex h-full w-full items-center gap-4 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-primary md:py-1"
              >
                <span
                  className={cn(
                    "grid size-10 shrink-0 md:size-12 place-items-center rounded-full border-2 border-[#5d646d] bg-[radial-gradient(circle_at_35%_30%,#e9ecef,#9aa1aa_60%,#7b838c)] shadow-[0_2px_3px_rgba(0,0,0,0.45),inset_0_1px_0_rgba(255,255,255,0.8)] transition-all duration-150 group-active:translate-y-px group-active:shadow-[0_1px_1px_rgba(0,0,0,0.4)]",
                    lit && "border-primary shadow-[0_0_14px_rgba(255,181,71,0.85),inset_0_1px_0_rgba(255,255,255,0.8)]"
                  )}
                >
                  <span
                    className={cn(
                      "text-sm font-semibold transition-colors",
                      lit ? "text-[#b86a00] [text-shadow:0_0_6px_rgba(255,181,71,0.9)]" : "text-[#30353b]"
                    )}
                  >
                    {f.label}
                  </span>
                </span>
                <span className={cn("hidden text-left text-[15px] font-medium md:block", engraved)}>{f.name}</span>
                {/* Braille decorativo, como en las botoneras reales */}
                <span className="ml-auto hidden grid-cols-2 gap-[3px] opacity-60 md:grid" aria-hidden>
                  {[0, 1, 2, 3].map((d) => (
                    <span key={d} className={cn("size-[3px] rounded-full", (i + d) % 3 ? "bg-[#3a3f46]" : "bg-transparent")} />
                  ))}
                </span>
              </button>
            </li>
          );
        })}
      </ol>

      <div className={cn("relative hidden px-7 pt-4 pb-6 text-[11px] md:block", engraved)}>
        <div className="flex justify-between border-t border-black/20 pt-3">
          <span>Capacidad 6 personas · 450 kg</span>
          {/* Recarga completa a propósito: cada versión es una experiencia aparte. */}
          {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
          <a href="/" className="underline underline-offset-2 hover:text-black">
            Ver versión A
          </a>
        </div>
      </div>
    </nav>
  );
}

/** Pantallita del kit: la corriente del motor de puerta salta cuando las puertas se mueven. */
function KitScreen() {
  const path = useRef<SVGPathElement>(null);
  const state = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const n = 70;
    const data = new Array(n).fill(0);
    let last = cabin.doors;
    let raf = 0;
    let t = 0;
    const loop = () => {
      t++;
      const moving = Math.min(1, Math.abs(cabin.doors - last) * 45);
      last = cabin.doors;
      data.push(moving * (0.75 + 0.2 * Math.sin(t * 0.6)) + cabin.travel * 0.25 * Math.sin(t * 1.7) + (Math.random() - 0.5) * 0.07);
      data.shift();
      path.current?.setAttribute(
        "d",
        data.map((v, i) => `${i ? "L" : "M"}${((i / (n - 1)) * 100).toFixed(1)},${(14 - v * 12).toFixed(1)}`).join("")
      );
      if (state.current)
        state.current.textContent = moving > 0.05 ? "puerta en movimiento" : cabin.travel > 0.05 ? "en viaje" : "escuchando";
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, []);
  return (
    <div className="min-w-0 flex-1 rounded-lg border border-black/60 bg-[#07090a] px-3 py-2 shadow-[inset_0_2px_8px_rgba(0,0,0,0.9)] md:mt-4 md:flex-none">
      <div className="flex items-center justify-between font-mono text-[10px] text-signal/80">
        <span>kit ElevAI</span>
        <span ref={state}>escuchando</span>
      </div>
      <svg viewBox="0 0 100 16" preserveAspectRatio="none" className="mt-1 h-6 w-full" aria-hidden>
        <path ref={path} className="stroke-signal" fill="none" strokeWidth={1.2} vectorEffect="non-scaling-stroke" />
      </svg>
      <div className="font-mono text-[10px] text-white/35">corriente motor de puerta</div>
    </div>
  );
}
