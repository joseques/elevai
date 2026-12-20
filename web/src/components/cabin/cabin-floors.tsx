import { Activity, ArrowRight, Building2, Cable, Wrench, Zap } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { audiences, CONTACT_EMAIL, CONTACT_HREF, faults, intro, kitInputs, pilot, problems, steps } from "@/lib/content";

export type CabinFloor = {
  id: string;
  /** Lo que muestra el display y el botón. */
  label: string;
  /** Nombre del piso en la botonera. */
  name: string;
  /** Tono del palier de ese piso. */
  tint: string;
  content: React.ReactNode;
};

const kitIcons = { corriente: Zap, vibracion: Activity, senales: Cable } as const;

const H2 = ({ children }: { children: React.ReactNode }) => (
  <h2 className="text-3xl leading-[1.05] font-semibold tracking-tight text-balance md:text-4xl xl:text-5xl">{children}</h2>
);
const Lead = ({ children }: { children: React.ReactNode }) => (
  <p className="mt-4 max-w-xl text-pretty text-muted-foreground md:text-lg">{children}</p>
);

/** Pisos de arriba (6) a planta baja. Cada uno es lo que se ve al abrir la puerta. */
export const cabinFloors: CabinFloor[] = [
  {
    id: "inicio",
    label: "6",
    name: "Inicio",
    tint: "from-[#1a1410] to-[#0c0b0a]",
    content: (
      <>
        <Badge variant="outline" className="mb-5 whitespace-normal border-primary/30 bg-primary/10 text-primary">
          Mantenimiento predictivo para ascensores · Buenos Aires
        </Badge>
        <h1 className="text-4xl leading-[1.02] font-semibold tracking-tight text-balance md:text-5xl xl:text-6xl">
          Tu ascensor avisa antes de fallar.
        </h1>
        <Lead>{intro}</Lead>
        <p className="mt-8 text-sm text-muted-foreground">
          Elegí un piso en la botonera, o bajá un piso con la rueda o deslizando.
        </p>
      </>
    ),
  },
  {
    id: "problema",
    label: "5",
    name: "El problema",
    tint: "from-[#18120f] to-[#0b0a0a]",
    content: (
      <>
        <H2>La puerta es la parte que más trabaja.</H2>
        <Lead>
          Abre y cierra cientos de veces por día. Rodillos, correas y umbrales se gastan de a poco, y nadie se entera
          hasta que la puerta se traba.
        </Lead>
        <ul className="mt-6 space-y-3">
          {problems.map((t) => (
            <li key={t} className="flex gap-3 text-pretty">
              <span className="mt-2 size-1.5 shrink-0 rounded-full bg-primary" />
              {t}
            </li>
          ))}
        </ul>
      </>
    ),
  },
  {
    id: "kit",
    label: "4",
    name: "El kit",
    tint: "from-[#10151a] to-[#090b0d]",
    content: (
      <>
        <H2>Se engancha. No se mete.</H2>
        <Lead>
          No reemplaza ni toca la lógica del controlador: sólo escucha. Va sobre la cabina, al lado del operador de
          puerta.
        </Lead>
        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          {kitInputs.map(({ key, title, text }) => {
            const Icon = kitIcons[key];
            return (
              <div key={key} className="rounded-xl border bg-card p-4">
                <Icon className="size-5 text-primary" />
                <div className="mt-3 text-sm font-medium">{title}</div>
                <p className="mt-1 text-sm text-muted-foreground">{text}</p>
              </div>
            );
          })}
        </div>
        <p className="mt-5 text-sm text-muted-foreground">Primer modelo: operador de puerta Siemens SIDOOR AT40.</p>
      </>
    ),
  },
  {
    id: "fallas",
    label: "3",
    name: "Qué detecta",
    tint: "from-[#121316] to-[#0a0a0b]",
    content: (
      <>
        <H2>Cada falla tiene su firma.</H2>
        <div className="mt-6 divide-y divide-white/10 overflow-hidden rounded-xl border bg-card">
          {faults.map((f) => (
            <div key={f.name} className="flex items-start justify-between gap-4 px-4 py-2.5">
              <div>
                <div className="font-medium">{f.name}</div>
                <div className="text-sm text-muted-foreground">{f.detail}</div>
              </div>
              <Badge variant="secondary" className="mt-0.5 hidden sm:inline-flex">
                {f.sensor}
              </Badge>
            </div>
          ))}
        </div>
      </>
    ),
  },
  {
    id: "como",
    label: "2",
    name: "Cómo funciona",
    tint: "from-[#141210] to-[#0b0a09]",
    content: (
      <>
        <H2>Aprende cómo suena tu puerta sana.</H2>
        <ol className="mt-7 space-y-5">
          {steps.map(({ title, text }, i) => (
            <li key={title} className="flex gap-4">
              <div className="grid size-10 shrink-0 place-items-center rounded-full border border-primary/40 bg-primary/10 text-sm text-primary">
                {i + 1}
              </div>
              <div>
                <div className="font-medium">{title}</div>
                <p className="mt-1 text-pretty text-muted-foreground">{text}</p>
              </div>
            </li>
          ))}
        </ol>
      </>
    ),
  },
  {
    id: "para-quien",
    label: "1",
    name: "Para quién",
    tint: "from-[#0f1314] to-[#090a0b]",
    content: (
      <>
        <H2>Para quien responde cuando el ascensor se para.</H2>
        <div className="mt-6 grid gap-3 sm:grid-cols-2">
          {audiences.map(({ title, text }, i) => {
            const Icon = i === 0 ? Wrench : Building2;
            return (
              <div key={title} className="rounded-xl border bg-card p-5">
                <Icon className="size-5 text-primary" />
                <div className="mt-3 font-medium">{title}</div>
                <p className="mt-1 text-sm text-muted-foreground">{text}</p>
              </div>
            );
          })}
        </div>
      </>
    ),
  },
  {
    id: "piloto",
    label: "PB",
    name: "Piloto",
    tint: "from-[#1d150c] to-[#0d0a07]",
    content: (
      <>
        <H2>Buscamos los primeros edificios.</H2>
        <Lead>{pilot}</Lead>
        <div className="mt-7 flex flex-wrap items-center gap-4">
          <Button asChild size="lg">
            <a href={CONTACT_HREF}>
              Quiero el piloto <ArrowRight />
            </a>
          </Button>
          <span className="text-sm text-muted-foreground">{CONTACT_EMAIL}</span>
        </div>
      </>
    ),
  },
];
