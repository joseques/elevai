import type { Metadata } from "next";

import { CabinExperience } from "@/components/cabin/cabin-experience";

export const metadata: Metadata = {
  title: "ElevAI · Subí a la cabina",
};

/** Versión B: estás adentro de la cabina en un piso alto y la botonera es el menú. */
export default function CabinaPage() {
  return <CabinExperience />;
}
