# Web de marketing de ElevAI

Landing de una página donde el scroll baja un ascensor 3D: cada sección es un piso (del 6 a planta baja), la cabina frena en cada uno, abre las puertas y el indicador de piso con las señales del kit acompaña el viaje.

- Next.js (App Router) + Tailwind v4 + componentes shadcn/ui (`src/components/ui`)
- three.js vía `@react-three/fiber`, `@react-three/drei` y bloom de `@react-three/postprocessing`

## Correr

```bash
cd web
npm install
npm run dev     # http://localhost:3000
npm run build
```

## Dónde tocar

| Qué | Archivo |
|---|---|
| Textos y secciones | `src/app/page.tsx` |
| Escena 3D (hueco, cabina, kit, cables, cámara) | `src/components/elevator/elevator-scene.tsx` |
| Scroll → posición de cabina, paradas y puertas | `src/lib/elevator-store.ts` |
| Indicador de piso y señales en vivo | `src/components/elevator/floor-indicator.tsx` |
| Colores del tema | `src/app/globals.css` |

El mail de contacto del botón final (`CONTACT_HREF` en `page.tsx`) es provisorio.
Con `prefers-reduced-motion` la cabina y la cámara saltan sin animación y los anillos del kit quedan quietos.
