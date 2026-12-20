/** Textos compartidos por las dos versiones de la web. */

export const CONTACT_EMAIL = "hola@elevai.com.ar"; // TODO: provisorio, reemplazar por el real.
export const CONTACT_HREF = `mailto:${CONTACT_EMAIL}?subject=Piloto%20ElevAI`;

export const intro =
  "ElevAI es un kit que se engancha al operador de puerta y escucha la corriente del motor, la vibración de la cabina y las señales del controlador. Detecta el desgaste antes de que se convierta en un vecino encerrado.";

export const problems = [
  "El mantenimiento va por calendario, no por el estado real de cada equipo.",
  "Las fallas se ven recién cuando el ascensor ya está parado.",
  "Un llamado de urgencia cuesta más que la visita que lo hubiera evitado.",
];

export const kitInputs = [
  { key: "corriente", title: "Pinza amperométrica", text: "Corriente del motor de puerta, sin cortar cables." },
  { key: "vibracion", title: "Acelerómetro", text: "Vibración en el colgador de la puerta." },
  { key: "senales", title: "Señales", text: "Lectura de las salidas del controlador, sólo escucha." },
] as const;

export const faults = [
  { name: "Rodillos gastados", sensor: "Vibración", detail: "El colgador empieza a golpear en cada recorrido." },
  { name: "Correa floja", sensor: "Corriente", detail: "El motor patina al arrancar y el pico de corriente se corre." },
  { name: "Colgador desalineado", sensor: "Vibración + corriente", detail: "Roce en un tramo fijo del recorrido." },
  { name: "Umbral sucio", sensor: "Corriente", detail: "Más fuerza para cerrar justo al final de la carrera." },
  { name: "Cerrador débil", sensor: "Señales del controlador", detail: "La puerta de piso tarda más en confirmar cierre." },
];

export const steps = [
  { title: "Instalación", text: "Se monta sobre la cabina en una visita, sin cambiar el controlador." },
  { title: "Huella sana", text: "Los primeros días registra cada apertura y cierre y arma el patrón normal de esa puerta." },
  { title: "Aviso con contexto", text: "Cuando el patrón se aleja, avisa qué pieza es la sospechosa y cuánto apura." },
];

export const audiences = [
  {
    title: "Empresas de conservación",
    text: "Mandá al técnico donde hace falta, con la pieza correcta en la valija, antes del llamado de urgencia.",
  },
  {
    title: "Administraciones de consorcio",
    text: "Sabé el estado real de cada ascensor de tus edificios y recibí menos reclamos de vecinos.",
  },
];

export const pilot =
  "El modelo ya se probó en simulación física de un ascensor completo y con audio real de mecanismos industriales. Ahora queremos escuchar ascensores de verdad. Si mantenés o administrás equipos en CABA, sumate al piloto.";
