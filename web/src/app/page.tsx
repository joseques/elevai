import {
  Activity,
  ArrowDown,
  ArrowRight,
  AudioWaveform,
  Building2,
  Cable,
  Gauge,
  Wrench,
  Zap,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { FloorIndicator } from "@/components/elevator/floor-indicator";
import { SceneLoader } from "@/components/elevator/scene-loader";
import { ScrollDriver } from "@/components/elevator/scroll-driver";
import { Reveal } from "@/components/site/reveal";

// TODO: reemplazar por el contacto real antes de publicar.
const CONTACT_HREF = "mailto:hola@elevai.com.ar?subject=Piloto%20ElevAI";

function Floor({
  id,
  floor,
  children,
}: {
  id: string;
  floor: string;
  children: React.ReactNode;
}) {
  return (
    <section id={id} className="relative flex min-h-[100svh] items-center px-5 py-24 md:px-12 lg:px-20">
      <Reveal className="w-full max-w-xl">
        <p className="mb-4 font-mono text-xs tracking-[0.2em] text-primary uppercase">{floor}</p>
        {children}
      </Reveal>
    </section>
  );
}

const faults = [
  { name: "Rodillos gastados", sensor: "Vibración", detail: "El colgador empieza a golpear en cada recorrido." },
  { name: "Correa floja", sensor: "Corriente", detail: "El motor patina al arrancar y el pico de corriente se corre." },
  { name: "Colgador desalineado", sensor: "Vibración + corriente", detail: "Roce en un tramo fijo del recorrido." },
  { name: "Umbral sucio", sensor: "Corriente", detail: "Más fuerza para cerrar justo al final de la carrera." },
  { name: "Cerrador débil", sensor: "Señales del controlador", detail: "La puerta de piso tarda más en confirmar cierre." },
];

export default function Home() {
  return (
    <>
      <ScrollDriver />
      <SceneLoader />
      {/* Degradé para que el texto se lea sobre la escena */}
      <div className="pointer-events-none fixed inset-0 z-0 bg-background/65 md:bg-gradient-to-r md:from-background/90 md:via-background/30 md:to-transparent" />

      <header className="fixed inset-x-0 top-0 z-40 border-b border-white/5 bg-background/40 backdrop-blur-md">
        <nav className="mx-auto flex h-14 items-center justify-between px-5 md:px-12 lg:px-20">
          <a href="#inicio" className="flex items-center gap-2 font-semibold tracking-tight">
            <span className="grid size-7 place-items-center rounded-md bg-primary text-primary-foreground">
              <AudioWaveform className="size-4" />
            </span>
            ElevAI
          </a>
          <div className="hidden items-center gap-6 text-sm text-muted-foreground md:flex">
            <a href="#kit" className="hover:text-foreground">El kit</a>
            <a href="#fallas" className="hover:text-foreground">Qué detecta</a>
            <a href="#como" className="hover:text-foreground">Cómo funciona</a>
            <a href="#para-quien" className="hover:text-foreground">Para quién</a>
          </div>
          <Button asChild size="sm">
            <a href="#piloto">Sumarme al piloto</a>
          </Button>
        </nav>
      </header>

      <main className="relative z-10">
        <Floor id="inicio" floor="Piso 6 · Subiendo a bordo">
          <Badge variant="outline" className="mb-6 border-primary/30 bg-primary/10 text-primary">
            Mantenimiento predictivo para ascensores · Buenos Aires
          </Badge>
          <h1 className="text-5xl leading-[1.02] font-semibold tracking-tight text-balance md:text-7xl">
            Tu ascensor avisa <span className="text-primary">antes</span> de fallar.
          </h1>
          <p className="mt-6 max-w-lg text-lg text-pretty text-muted-foreground">
            ElevAI es un kit que se engancha al operador de puerta y escucha la corriente del motor, la vibración de la
            cabina y las señales del controlador. Detecta el desgaste antes de que se convierta en un vecino encerrado.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Button asChild size="lg">
              <a href="#piloto">
                Sumarme al piloto <ArrowRight />
              </a>
            </Button>
            <Button asChild size="lg" variant="outline">
              <a href="#kit">Ver el kit</a>
            </Button>
          </div>
          <p className="mt-16 flex items-center gap-2 font-mono text-xs text-muted-foreground">
            <ArrowDown className="size-3.5 animate-bounce motion-reduce:animate-none" /> Bajá para viajar
          </p>
        </Floor>

        <Floor id="problema" floor="Piso 5 · El problema">
          <h2 className="text-4xl font-semibold tracking-tight text-balance md:text-5xl">
            La puerta es la parte que más trabaja.
          </h2>
          <p className="mt-5 text-lg text-pretty text-muted-foreground">
            Abre y cierra cientos de veces por día. Rodillos, correas y umbrales se gastan de a poco, y nadie se entera
            hasta que la puerta se traba. El técnico llega después, con el reclamo ya hecho.
          </p>
          <ul className="mt-8 space-y-3">
            {[
              "El mantenimiento va por calendario, no por el estado real de cada equipo.",
              "Las fallas se ven recién cuando el ascensor ya está parado.",
              "Un llamado de urgencia cuesta más que la visita que lo hubiera evitado.",
            ].map((t) => (
              <li key={t} className="flex gap-3 text-pretty">
                <span className="mt-2 size-1.5 shrink-0 rounded-full bg-primary" />
                {t}
              </li>
            ))}
          </ul>
        </Floor>

        <Floor id="kit" floor="Piso 4 · El kit">
          <h2 className="text-4xl font-semibold tracking-tight text-balance md:text-5xl">
            Se engancha. No se mete.
          </h2>
          <p className="mt-5 text-lg text-pretty text-muted-foreground">
            El kit no reemplaza ni toca la lógica del controlador: sólo escucha. Va sobre la cabina, al lado del operador
            de puerta, y se instala en una visita de mantenimiento.
          </p>
          <div className="mt-8 grid gap-3 sm:grid-cols-3">
            {[
              { icon: Zap, title: "Pinza amperométrica", text: "Corriente del motor de puerta, sin cortar cables." },
              { icon: Activity, title: "Acelerómetro", text: "Vibración en el colgador de la puerta." },
              { icon: Cable, title: "Señales", text: "Lectura de las salidas del controlador, sólo escucha." },
            ].map(({ icon: Icon, title, text }) => (
              <Card key={title} className="gap-3 py-4 backdrop-blur-md">
                <CardHeader className="px-4">
                  <Icon className="size-5 text-primary" />
                  <CardTitle className="mt-2 text-sm">{title}</CardTitle>
                </CardHeader>
                <CardContent className="px-4 text-sm text-muted-foreground">{text}</CardContent>
              </Card>
            ))}
          </div>
          <p className="mt-6 font-mono text-xs text-muted-foreground">
            Primer modelo soportado: operador de puerta Siemens SIDOOR AT40.
          </p>
        </Floor>

        <Floor id="fallas" floor="Piso 3 · Qué detecta">
          <h2 className="text-4xl font-semibold tracking-tight text-balance md:text-5xl">Cada falla tiene su firma.</h2>
          <p className="mt-5 text-lg text-pretty text-muted-foreground">
            Una puerta sana suena, consume y vibra siempre igual. Cuando algo se gasta, la huella cambia, y cada falla la
            delata un sensor distinto.
          </p>
          <div className="mt-8 divide-y divide-white/10 overflow-hidden rounded-xl border bg-card backdrop-blur-md">
            {faults.map((f) => (
              <div key={f.name} className="flex items-start justify-between gap-4 px-4 py-3">
                <div>
                  <div className="font-medium">{f.name}</div>
                  <div className="text-sm text-muted-foreground">{f.detail}</div>
                </div>
                <Badge variant="secondary" className="mt-0.5 font-mono text-[10px]">
                  {f.sensor}
                </Badge>
              </div>
            ))}
          </div>
        </Floor>

        <Floor id="como" floor="Piso 2 · Cómo funciona">
          <h2 className="text-4xl font-semibold tracking-tight text-balance md:text-5xl">
            Aprende cómo suena tu puerta sana.
          </h2>
          <ol className="mt-8 space-y-6">
            {[
              { icon: Wrench, title: "Instalación", text: "Se monta sobre la cabina en una visita, sin cambiar el controlador." },
              { icon: AudioWaveform, title: "Huella sana", text: "Los primeros días registra cada apertura y cierre y arma el patrón normal de esa puerta." },
              { icon: Gauge, title: "Aviso con contexto", text: "Cuando el patrón se aleja, avisa qué pieza es la sospechosa y cuánto apura." },
            ].map(({ icon: Icon, title, text }, i) => (
              <li key={title} className="flex gap-4">
                <div className="grid size-10 shrink-0 place-items-center rounded-full border border-primary/40 bg-primary/10 font-mono text-sm text-primary">
                  {i + 1}
                </div>
                <div>
                  <div className="flex items-center gap-2 font-medium">
                    <Icon className="size-4 text-muted-foreground" /> {title}
                  </div>
                  <p className="mt-1 text-pretty text-muted-foreground">{text}</p>
                </div>
              </li>
            ))}
          </ol>
        </Floor>

        <Floor id="para-quien" floor="Piso 1 · Para quién">
          <h2 className="text-4xl font-semibold tracking-tight text-balance md:text-5xl">
            Para quien responde cuando el ascensor se para.
          </h2>
          <div className="mt-8 grid gap-4 sm:grid-cols-2">
            <Card className="backdrop-blur-md">
              <CardHeader>
                <Wrench className="size-5 text-primary" />
                <CardTitle className="mt-2">Empresas de conservación</CardTitle>
                <CardDescription>
                  Mandá al técnico donde hace falta, con la pieza correcta en la valija, antes del llamado de urgencia.
                </CardDescription>
              </CardHeader>
            </Card>
            <Card className="backdrop-blur-md">
              <CardHeader>
                <Building2 className="size-5 text-primary" />
                <CardTitle className="mt-2">Administraciones de consorcio</CardTitle>
                <CardDescription>
                  Sabé el estado real de cada ascensor de tus edificios y menos reclamos de vecinos.
                </CardDescription>
              </CardHeader>
            </Card>
          </div>
        </Floor>

        <section id="piloto" className="relative flex min-h-[100svh] items-center px-5 py-24 md:px-12 lg:px-20">
          <Reveal className="w-full max-w-xl">
            <p className="mb-4 font-mono text-xs tracking-[0.2em] text-primary uppercase">Planta baja · Llegamos</p>
            <h2 className="text-4xl font-semibold tracking-tight text-balance md:text-6xl">
              Buscamos los primeros edificios.
            </h2>
            <p className="mt-5 text-lg text-pretty text-muted-foreground">
              El modelo ya se probó en simulación física de un ascensor completo y con audio real de mecanismos
              industriales. Ahora queremos escuchar ascensores de verdad. Si mantenés o administrás equipos en CABA,
              sumate al piloto.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Button asChild size="lg">
                <a href={CONTACT_HREF}>
                  Quiero el piloto <ArrowRight />
                </a>
              </Button>
              <Button asChild size="lg" variant="outline">
                <a href="#inicio">Volver arriba</a>
              </Button>
            </div>
          </Reveal>
        </section>
      </main>

      <footer className="relative z-10 border-t border-white/5 bg-background/70 px-5 py-8 text-sm text-muted-foreground backdrop-blur md:px-12 lg:px-20">
        <div className="flex flex-wrap items-center justify-between gap-4 md:pr-64">
          <span>© 2026 ElevAI · Buenos Aires</span>
          <span className="font-mono text-xs">Kit en desarrollo · prototipo</span>
        </div>
      </footer>

      <FloorIndicator />
    </>
  );
}
