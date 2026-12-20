"use client";

import { useEffect, useMemo, useRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Environment, Lightformer } from "@react-three/drei";
import * as THREE from "three";

import { cabin, type PortalRect } from "./cabin-store";

const WALL_W = 3.1;
const WALL_H = 2.75;
const DEPTH = 5;
const OPEN_H = 2.15;
const FOV = 46;
/** Qué parte del alto de pantalla ocupa el vano de la puerta. */
const FILL = 0.74;

/** Textura de acero cepillado generada en un canvas: líneas verticales finas con ruido. */
function makeBrushed(tint: string) {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 256;
  const g = c.getContext("2d")!;
  g.fillStyle = tint;
  g.fillRect(0, 0, 256, 256);
  let seed = 11;
  const rand = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
  for (let i = 0; i < 900; i++) {
    const x = rand() * 256;
    const a = rand() * 0.08;
    g.fillStyle = rand() > 0.5 ? `rgba(255,255,255,${a})` : `rgba(0,0,0,${a})`;
    g.fillRect(x, 0, 0.6 + rand(), 256);
  }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function useBrushedTexture(tint: string) {
  return useMemo(() => makeBrushed(tint), [tint]);
}

function Interior({ openW }: { openW: number }) {
  const steel = useBrushedTexture("#9aa1aa");
  const doorSteel = useBrushedTexture("#b4bac2");
  const side = (WALL_W - openW) / 2;
  const lintel = WALL_H - OPEN_H;
  const left = useRef<THREE.Mesh>(null);
  const right = useRef<THREE.Mesh>(null);
  const panel = useRef<THREE.MeshBasicMaterial>(null);
  const doorW = openW / 2 + 0.03;

  useFrame(() => {
    const slide = cabin.doors * (doorW + 0.02);
    if (left.current) left.current.position.x = -doorW / 2 - slide;
    if (right.current) right.current.position.x = doorW / 2 + slide;
    if (panel.current) {
      // La luz del techo titila apenas al arrancar y al frenar.
      const flick = 1 - cabin.travel * 0.12 * (0.5 + 0.5 * Math.sin(performance.now() * 0.05));
      panel.current.color.setRGB(1.0 * flick, 0.92 * flick, 0.78 * flick);
    }
  });

  const wallMat = (
    <meshStandardMaterial map={steel} metalness={0.85} roughness={0.38} envMapIntensity={1.1} />
  );

  return (
    <group>
      {/* Pared frontal con el vano de la puerta (cara en z = 0) */}
      <mesh position={[-(openW / 2 + side / 2), WALL_H / 2, -0.05]}>
        <boxGeometry args={[side, WALL_H, 0.1]} />
        {wallMat}
      </mesh>
      <mesh position={[openW / 2 + side / 2, WALL_H / 2, -0.05]}>
        <boxGeometry args={[side, WALL_H, 0.1]} />
        {wallMat}
      </mesh>
      <mesh position={[0, OPEN_H + lintel / 2, -0.05]}>
        <boxGeometry args={[openW, lintel, 0.1]} />
        {wallMat}
      </mesh>
      {/* Marco del vano */}
      {[-1, 1].map((s) => (
        <mesh key={s} position={[s * (openW / 2 + 0.02), OPEN_H / 2, 0.01]}>
          <boxGeometry args={[0.04, OPEN_H + 0.04, 0.04]} />
          <meshStandardMaterial color="#d7dbe0" metalness={1} roughness={0.18} />
        </mesh>
      ))}
      <mesh position={[0, OPEN_H + 0.02, 0.01]}>
        <boxGeometry args={[openW + 0.08, 0.04, 0.04]} />
        <meshStandardMaterial color="#d7dbe0" metalness={1} roughness={0.18} />
      </mesh>
      {/* Umbral con la ranura de las puertas */}
      <mesh position={[0, 0.005, 0.06]}>
        <boxGeometry args={[openW + 0.1, 0.012, 0.14]} />
        <meshStandardMaterial color="#c2c7cd" metalness={1} roughness={0.3} />
      </mesh>
      <mesh position={[0, 0.012, 0.06]}>
        <boxGeometry args={[openW + 0.1, 0.004, 0.015]} />
        <meshStandardMaterial color="#1a1c20" />
      </mesh>

      {/* Hojas de la puerta: corren por detrás de la pared frontal */}
      <mesh ref={left} position={[-doorW / 2, OPEN_H / 2, -0.13]}>
        <boxGeometry args={[doorW, OPEN_H, 0.03]} />
        <meshStandardMaterial map={doorSteel} metalness={0.9} roughness={0.28} envMapIntensity={1.2} />
      </mesh>
      <mesh ref={right} position={[doorW / 2, OPEN_H / 2, -0.13]}>
        <boxGeometry args={[doorW, OPEN_H, 0.03]} />
        <meshStandardMaterial map={doorSteel} metalness={0.9} roughness={0.28} envMapIntensity={1.2} />
      </mesh>

      {/* Paredes laterales con paneles */}
      {[-1, 1].map((s) => (
        <group key={s} position={[s * (WALL_W / 2), 0, DEPTH / 2]}>
          <mesh position={[0, WALL_H / 2, 0]}>
            <boxGeometry args={[0.06, WALL_H, DEPTH]} />
            <meshStandardMaterial color="#3a2e26" roughness={0.55} metalness={0.1} />
          </mesh>
          {[-1.1, 0, 1.1].map((z) => (
            <mesh key={z} position={[-s * 0.035, WALL_H / 2, z]}>
              <boxGeometry args={[0.01, WALL_H - 0.5, 0.9]} />
              <meshStandardMaterial map={steel} metalness={0.8} roughness={0.35} />
            </mesh>
          ))}
          {/* Pasamanos */}
          <mesh position={[-s * 0.09, 0.95, 0]} rotation={[Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[0.02, 0.02, DEPTH - 0.6, 12]} />
            <meshStandardMaterial color="#e3e6ea" metalness={1} roughness={0.12} />
          </mesh>
        </group>
      ))}

      {/* Piso de granito y techo con plafón */}
      <mesh position={[0, -0.01, DEPTH / 2]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[WALL_W, DEPTH]} />
        <meshStandardMaterial color="#1d1f23" roughness={0.35} metalness={0.2} />
      </mesh>
      <mesh position={[0, WALL_H, DEPTH / 2]} rotation={[Math.PI / 2, 0, 0]}>
        <planeGeometry args={[WALL_W, DEPTH]} />
        <meshStandardMaterial color="#15171a" roughness={0.8} />
      </mesh>
      <mesh position={[0, WALL_H - 0.01, DEPTH / 2]} rotation={[Math.PI / 2, 0, 0]}>
        <planeGeometry args={[WALL_W * 0.7, DEPTH * 0.6]} />
        <meshBasicMaterial ref={panel} color="#fff0d6" side={THREE.DoubleSide} />
      </mesh>
      <pointLight position={[0, WALL_H - 0.3, DEPTH / 2]} intensity={9} distance={8} decay={1.5} color="#ffe2b8" />
      <pointLight position={[0, 1.4, -1.5]} intensity={2.5} distance={4} decay={2} color="#ffffff" />
    </group>
  );
}

/** Cámara a la altura de los ojos, encuadra el vano y tiembla un poco al viajar. */
function Rig({ openW, onRect }: { openW: number; onRect: (r: PortalRect) => void }) {
  const { camera, size } = useThree();
  const cam = camera as THREE.PerspectiveCamera;
  const last = useRef("");
  const v = useMemo(() => new THREE.Vector3(), []);

  useFrame(() => {
    const aspect = size.width / size.height;
    const tan = Math.tan(THREE.MathUtils.degToRad(FOV / 2));
    const zH = OPEN_H / FILL / (2 * tan);
    const zW = openW / 0.86 / (2 * tan * aspect);
    const z = Math.max(zH, zW);
    const eye = OPEN_H / 2 + 0.02;
    const t = performance.now() / 1000;
    const shake = cabin.travel * 0.006;
    cam.position.set(Math.sin(t * 37) * shake, eye + Math.sin(t * 53) * shake, z);
    cam.lookAt(0, eye, 0);
    cam.updateMatrixWorld();

    // Proyecta las esquinas del vano para alinear el contenido HTML detrás de la puerta.
    v.set(-openW / 2, OPEN_H, 0).project(cam);
    const x0 = ((v.x + 1) / 2) * size.width;
    const y0 = ((1 - v.y) / 2) * size.height;
    v.set(openW / 2, 0, 0).project(cam);
    const x1 = ((v.x + 1) / 2) * size.width;
    const y1 = ((1 - v.y) / 2) * size.height;
    const rect = { left: Math.round(x0), top: Math.round(y0), width: Math.round(x1 - x0), height: Math.round(y1 - y0) };
    const key = `${rect.left},${rect.top},${rect.width},${rect.height}`;
    if (key !== last.current && cabin.travel === 0) {
      last.current = key;
      onRect(rect);
    }
  });
  return null;
}

export default function CabinScene({ onRect, narrow }: { onRect: (r: PortalRect) => void; narrow: boolean }) {
  const openW = narrow ? 1.45 : 1.75;
  useEffect(() => {
    cabin.travel = 0;
  }, []);
  return (
    <Canvas
      dpr={[1, 2]}
      gl={{ alpha: true, antialias: true }}
      camera={{ fov: FOV, near: 0.05, far: 30, position: [0, 1.1, 4] }}
      style={{ background: "transparent" }}
      aria-hidden
    >
      <Environment resolution={256} frames={1}>
        <Lightformer intensity={2.2} color="#fff1dc" position={[0, 4, 2]} rotation-x={Math.PI / 2} scale={[4, 3, 1]} />
        <Lightformer intensity={1.2} color="#bcd3ff" position={[-4, 1.5, 2]} rotation-y={Math.PI / 2} scale={[4, 2, 1]} />
        <Lightformer intensity={1.2} color="#ffd7a8" position={[4, 1.5, 2]} rotation-y={-Math.PI / 2} scale={[4, 2, 1]} />
      </Environment>
      <ambientLight intensity={0.35} />
      <Interior openW={openW} />
      <Rig openW={openW} onRect={onRect} />
    </Canvas>
  );
}
