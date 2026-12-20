"use client";

import { useEffect } from "react";
import { elevator } from "@/lib/elevator-store";

/** Traduce el scroll de la página a progreso del ascensor (0 arriba, 1 planta baja). */
export function ScrollDriver() {
  useEffect(() => {
    const update = () => {
      const max = document.documentElement.scrollHeight - window.innerHeight;
      elevator.progress = max > 0 ? window.scrollY / max : 0;
    };
    update();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    return () => {
      window.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
    };
  }, []);
  return null;
}
