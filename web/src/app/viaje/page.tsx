import type { Metadata } from "next";

import { CabinExperience } from "@/components/cabin/cabin-experience";

export const metadata: Metadata = {
  title: "ElevAI · Bajando",
};

/** Versión C: arranca como la B (botonera en la portada) y después la cabina ocupa toda la pantalla. */
export default function ViajePage() {
  return <CabinExperience panelOnlyAtStart />;
}
