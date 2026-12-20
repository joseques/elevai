# Web de marketing de ElevAI

Dos versiones para comparar:

- **A (`/`)**: vista de afuera. Landing de una página donde el scroll baja un ascensor 3D: cada sección es un piso (del 6 a planta baja), la cabina frena en cada uno, abre las puertas y el indicador de piso con las señales del kit acompaña el viaje.
- **C (`/viaje`)**: como la B, pero la botonera está sólo en la portada (piso 6). Al bajar se esconde y la cabina ocupa toda la pantalla; el número de piso queda sobre la puerta.
- **B (`/cabina`)**: vista de adentro de la cabina, en el piso 6. La botonera de la derecha es el menú: cada botón es un piso (una sección). Click en un botón = cierran las puertas, viaja, el display cuenta los pisos y abren las puertas en esa sección. La rueda, las flechas o un swipe llaman al piso de abajo o de arriba.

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
| Textos compartidos | `src/lib/content.ts` |
| Secciones versión A | `src/app/page.tsx` |
| Pisos versión B | `src/components/cabin/cabin-floors.tsx` |
| Cabina 3D, puertas y viaje (B) | `src/components/cabin/cabin-scene.tsx`, `cabin-experience.tsx` |
| Botonera (B) | `src/components/cabin/car-panel.tsx` |
| Escena 3D (hueco, cabina, kit, cables, cámara) | `src/components/elevator/elevator-scene.tsx` |
| Scroll → posición de cabina, paradas y puertas | `src/lib/elevator-store.ts` |
| Indicador de piso y señales en vivo | `src/components/elevator/floor-indicator.tsx` |
| Colores del tema | `src/app/globals.css` |

El mail de contacto (`CONTACT_EMAIL` en `src/lib/content.ts`) es provisorio. `npm run build` genera el sitio estático en `web/out`.
Con `prefers-reduced-motion` la cabina y la cámara saltan sin animación y los anillos del kit quedan quietos.
