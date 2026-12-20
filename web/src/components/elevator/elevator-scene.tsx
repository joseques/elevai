"use client";

import { useMemo, useRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { EffectComposer, Bloom, Vignette } from "@react-three/postprocessing";
import { Environment, Lightformer } from "@react-three/drei";
import * as THREE from "three";

import {
  FLOOR_COUNT,
  FLOOR_HEIGHT,
  doorsFromStop,
  elevator,
  stopFromProgress,
} from "@/lib/elevator-store";

const AMBER = new THREE.Color("#ffb547");
const CYAN = new THREE.Color("#5fe3f0");
const SHAFT_W = 3.2;
const SHAFT_D = 3.2;
const CAR_W = 2.2;
const CAR_D = 2.1;
const CAR_H = 2.7;
const TOP_Y = (FLOOR_COUNT - 1) * FLOOR_HEIGHT;
const MACHINE_Y = TOP_Y + FLOOR_HEIGHT + 0.6;

/** Altura de la cabina para una parada (0 = arriba). */
const carY = (stop: number) => TOP_Y - stop * FLOOR_HEIGHT;

function useReducedMotion() {
  return useMemo(
    () => typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    []
  );
}

/* ---------- Edificio: losas, rieles, puertas de piso ---------- */

function Slab({ y, index }: { y: number; index: number }) {
  // Losa con un hueco para el ascensor: cuatro placas alrededor del hueco.
  const outer = 9;
  const t = 0.22;
  const side = (outer - SHAFT_W) / 2;
  return (
    <group position={[0, y - t / 2, 0]}>
      <mesh position={[-(SHAFT_W / 2 + side / 2), 0, 0]} receiveShadow>
        <boxGeometry args={[side, t, outer]} />
        <meshStandardMaterial color="#1a1f27" roughness={0.85} />
      </mesh>
      <mesh position={[SHAFT_W / 2 + side / 2, 0, 0]} receiveShadow>
        <boxGeometry args={[side, t, outer]} />
        <meshStandardMaterial color="#1a1f27" roughness={0.85} />
      </mesh>
      <mesh position={[0, 0, -(SHAFT_D / 2 + (outer - SHAFT_D) / 4)]} receiveShadow>
        <boxGeometry args={[SHAFT_W, t, (outer - SHAFT_D) / 2]} />
        <meshStandardMaterial color="#1a1f27" roughness={0.85} />
      </mesh>
      <mesh position={[0, 0, SHAFT_D / 2 + (outer - SHAFT_D) / 4]} receiveShadow>
        <boxGeometry args={[SHAFT_W, t, (outer - SHAFT_D) / 2]} />
        <meshStandardMaterial color="#1a1f27" roughness={0.85} />
      </mesh>
      {/* Borde luminoso del hueco: la "línea de piso" */}
      <mesh position={[0, t / 2 + 0.005, SHAFT_D / 2 + 0.02]}>
        <boxGeometry args={[SHAFT_W + 0.04, 0.02, 0.04]} />
        <meshBasicMaterial color={index === FLOOR_COUNT - 1 ? AMBER : CYAN} toneMapped={false} />
      </mesh>
      <LandingDoor />
    </group>
  );
}

function LandingDoor() {
  // Marco de la puerta de piso, en la cara frontal del hueco.
  const w = CAR_W * 0.62;
  const h = CAR_H * 0.88;
  const z = SHAFT_D / 2 + 0.05;
  return (
    <group position={[0, 0.11, z]}>
      <mesh position={[-w / 2 - 0.05, h / 2, 0]}>
        <boxGeometry args={[0.08, h, 0.1]} />
        <meshStandardMaterial color="#2a313c" metalness={0.8} roughness={0.35} />
      </mesh>
      <mesh position={[w / 2 + 0.05, h / 2, 0]}>
        <boxGeometry args={[0.08, h, 0.1]} />
        <meshStandardMaterial color="#2a313c" metalness={0.8} roughness={0.35} />
      </mesh>
      <mesh position={[0, h + 0.04, 0]}>
        <boxGeometry args={[w + 0.18, 0.08, 0.1]} />
        <meshStandardMaterial color="#2a313c" metalness={0.8} roughness={0.35} />
      </mesh>
    </group>
  );
}

function Shaft() {
  const height = MACHINE_Y + 1;
  const posts: [number, number][] = [
    [-SHAFT_W / 2, -SHAFT_D / 2],
    [SHAFT_W / 2, -SHAFT_D / 2],
    [-SHAFT_W / 2, SHAFT_D / 2],
    [SHAFT_W / 2, SHAFT_D / 2],
  ];
  return (
    <group>
      {posts.map(([x, z], i) => (
        <mesh key={i} position={[x, height / 2 - 0.5, z]}>
          <boxGeometry args={[0.07, height, 0.07]} />
          <meshStandardMaterial color="#39414d" metalness={0.9} roughness={0.3} />
        </mesh>
      ))}
      {/* Rieles guía de la cabina (laterales) */}
      {[-1, 1].map((s) => (
        <mesh key={s} position={[s * (CAR_W / 2 + 0.22), height / 2 - 0.5, 0]}>
          <boxGeometry args={[0.06, height, 0.12]} />
          <meshStandardMaterial color="#8792a2" metalness={1} roughness={0.25} />
        </mesh>
      ))}
      {Array.from({ length: FLOOR_COUNT }, (_, i) => (
        <Slab key={i} y={i * FLOOR_HEIGHT} index={FLOOR_COUNT - 1 - i} />
      ))}
      {/* Losa de la sala de máquinas */}
      <Slab y={TOP_Y + FLOOR_HEIGHT} index={-1} />
    </group>
  );
}

/* ---------- Cabina con puertas, operador y kit ---------- */

function SignalRings({ reduced }: { reduced: boolean }) {
  const rings = useRef<THREE.Mesh[]>([]);
  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    rings.current.forEach((m, i) => {
      if (!m) return;
      const phase = reduced ? 0.35 + i * 0.2 : (t * 0.55 + i / 3) % 1;
      const s = 0.12 + phase * 0.85;
      m.scale.setScalar(s);
      (m.material as THREE.MeshBasicMaterial).opacity = (1 - phase) * 0.7;
    });
  });
  return (
    <group rotation={[Math.PI / 2, 0, 0]}>
      {[0, 1, 2].map((i) => (
        <mesh key={i} ref={(m) => void (m && (rings.current[i] = m))}>
          <torusGeometry args={[1, 0.012, 8, 64]} />
          <meshBasicMaterial color={AMBER} transparent toneMapped={false} depthWrite={false} />
        </mesh>
      ))}
    </group>
  );
}

function Car({ reduced }: { reduced: boolean }) {
  const group = useRef<THREE.Group>(null);
  const left = useRef<THREE.Mesh>(null);
  const right = useRef<THREE.Mesh>(null);
  const led = useRef<THREE.MeshBasicMaterial>(null);
  const light = useRef<THREE.PointLight>(null);
  const doorW = CAR_W * 0.31;

  useFrame(({ clock }) => {
    if (!group.current) return;
    group.current.position.y = carY(elevator.stop);
    const open = elevator.doors * doorW * 0.96;
    if (left.current) left.current.position.x = -doorW / 2 - open;
    if (right.current) right.current.position.x = doorW / 2 + open;
    if (led.current) {
      const blink = reduced ? 1 : 0.6 + 0.4 * Math.sin(clock.getElapsedTime() * 6);
      led.current.color.copy(AMBER).multiplyScalar(1.5 + blink * 2.5);
    }
    if (light.current) light.current.intensity = 6 + elevator.doors * 10;
  });

  const wallMat = <meshStandardMaterial color="#454d59" metalness={0.75} roughness={0.35} envMapIntensity={0.8} />;

  return (
    <group ref={group}>
      {/* Piso y techo */}
      <mesh position={[0, 0.05, 0]}>
        <boxGeometry args={[CAR_W, 0.1, CAR_D]} />
        <meshStandardMaterial color="#2b2520" roughness={0.6} />
      </mesh>
      <mesh position={[0, CAR_H, 0]}>
        <boxGeometry args={[CAR_W, 0.08, CAR_D]} />
        {wallMat}
      </mesh>
      {/* Plafón de luz */}
      <mesh position={[0, CAR_H - 0.05, 0]}>
        <boxGeometry args={[CAR_W * 0.6, 0.02, CAR_D * 0.6]} />
        <meshBasicMaterial color={new THREE.Color("#ffe2b0").multiplyScalar(2)} toneMapped={false} />
      </mesh>
      <pointLight ref={light} position={[0, CAR_H - 0.4, 0.2]} color="#ffcf8a" distance={9} decay={1.6} />
      {/* Paredes: fondo y laterales */}
      <mesh position={[0, CAR_H / 2, -CAR_D / 2]}>
        <boxGeometry args={[CAR_W, CAR_H, 0.05]} />
        {wallMat}
      </mesh>
      {[-1, 1].map((s) => (
        <mesh key={s} position={[s * (CAR_W / 2), CAR_H / 2, 0]}>
          <boxGeometry args={[0.05, CAR_H, CAR_D]} />
          {wallMat}
        </mesh>
      ))}
      {/* Pasamanos */}
      <mesh position={[0, 0.95, -CAR_D / 2 + 0.08]}>
        <boxGeometry args={[CAR_W * 0.8, 0.03, 0.03]} />
        <meshStandardMaterial color="#c9ced6" metalness={1} roughness={0.15} />
      </mesh>
      {/* Frente: columnas fijas y puertas */}
      {[-1, 1].map((s) => (
        <mesh key={s} position={[s * (CAR_W / 2 - CAR_W * 0.095), CAR_H / 2, CAR_D / 2]}>
          <boxGeometry args={[CAR_W * 0.19, CAR_H, 0.05]} />
          {wallMat}
        </mesh>
      ))}
      <mesh ref={left} position={[-doorW / 2, CAR_H / 2, CAR_D / 2 + 0.04]}>
        <boxGeometry args={[doorW, CAR_H - 0.12, 0.03]} />
        <meshStandardMaterial color="#9aa3af" metalness={1} roughness={0.22} />
      </mesh>
      <mesh ref={right} position={[doorW / 2, CAR_H / 2, CAR_D / 2 + 0.04]}>
        <boxGeometry args={[doorW, CAR_H - 0.12, 0.03]} />
        <meshStandardMaterial color="#9aa3af" metalness={1} roughness={0.22} />
      </mesh>
      {/* Operador de puerta sobre la cabina */}
      <mesh position={[0, CAR_H + 0.13, CAR_D / 2 - 0.12]}>
        <boxGeometry args={[CAR_W * 0.85, 0.18, 0.22]} />
        <meshStandardMaterial color="#3a414c" metalness={0.7} roughness={0.4} />
      </mesh>
      {/* Kit ElevAI: caja chica con LED, enganchada al operador */}
      <group position={[CAR_W * 0.28, CAR_H + 0.3, CAR_D / 2 - 0.12]}>
        <mesh>
          <boxGeometry args={[0.26, 0.14, 0.16]} />
          <meshStandardMaterial color="#0d0f12" metalness={0.4} roughness={0.5} />
        </mesh>
        <mesh position={[0.07, 0.02, 0.081]}>
          <boxGeometry args={[0.04, 0.04, 0.005]} />
          <meshBasicMaterial ref={led} color={AMBER} toneMapped={false} />
        </mesh>
        <SignalRings reduced={reduced} />
      </group>
      {/* Colgador de cables */}
      <mesh position={[0, CAR_H + 0.35, 0]}>
        <boxGeometry args={[0.5, 0.12, 0.3]} />
        <meshStandardMaterial color="#2b313a" metalness={0.8} roughness={0.35} />
      </mesh>
    </group>
  );
}

/* ---------- Cables, contrapeso y máquina ---------- */

function Ropes() {
  const ropes = useRef<THREE.Group>(null);
  const cw = useRef<THREE.Group>(null);
  const cwRopes = useRef<THREE.Group>(null);
  const sheave = useRef<THREE.Mesh>(null);
  const CW_Z = -CAR_D / 2 - 0.45;

  useFrame((_, dt) => {
    const top = carY(elevator.stop) + CAR_H + 0.4;
    const len = MACHINE_Y - top;
    if (ropes.current) {
      ropes.current.position.y = top + len / 2;
      ropes.current.scale.y = Math.max(0.001, len);
    }
    // El contrapeso sube cuando la cabina baja.
    const cwY = carY(FLOOR_COUNT - 1 - elevator.stop) + 1.2;
    if (cw.current) cw.current.position.y = cwY;
    const cwLen = MACHINE_Y - (cwY + 1.2);
    if (cwRopes.current) {
      cwRopes.current.position.y = cwY + 1.2 + cwLen / 2;
      cwRopes.current.scale.y = Math.max(0.001, cwLen);
    }
    if (sheave.current) sheave.current.rotation.x += elevator.velocity * dt * 6;
  });

  return (
    <group>
      <group ref={ropes}>
        {[-0.09, -0.03, 0.03, 0.09].map((x) => (
          <mesh key={x} position={[x, 0, 0]}>
            <cylinderGeometry args={[0.012, 0.012, 1, 6]} />
            <meshStandardMaterial color="#6b7480" metalness={1} roughness={0.4} />
          </mesh>
        ))}
      </group>
      <group ref={cwRopes} position={[0, 0, CW_Z]}>
        {[-0.06, 0, 0.06].map((x) => (
          <mesh key={x} position={[x, 0, 0]}>
            <cylinderGeometry args={[0.012, 0.012, 1, 6]} />
            <meshStandardMaterial color="#6b7480" metalness={1} roughness={0.4} />
          </mesh>
        ))}
      </group>
      <group ref={cw} position={[0, 0, CW_Z]}>
        <mesh>
          <boxGeometry args={[0.9, 2.4, 0.22]} />
          <meshStandardMaterial color="#2a2f37" metalness={0.5} roughness={0.6} />
        </mesh>
        {Array.from({ length: 8 }, (_, i) => (
          <mesh key={i} position={[0, -1.05 + i * 0.3, 0.115]}>
            <boxGeometry args={[0.86, 0.02, 0.005]} />
            <meshStandardMaterial color="#14171c" />
          </mesh>
        ))}
      </group>
      {/* Máquina de tracción */}
      <group position={[0, MACHINE_Y + 0.35, -0.2]}>
        <mesh ref={sheave} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.38, 0.38, 0.3, 32]} />
          <meshStandardMaterial color="#59626e" metalness={1} roughness={0.3} />
        </mesh>
        <mesh position={[0.7, 0, 0]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.32, 0.32, 0.8, 24]} />
          <meshStandardMaterial color="#1f4b5a" metalness={0.6} roughness={0.4} />
        </mesh>
      </group>
    </group>
  );
}

/* ---------- Animación: scroll → cabina → cámara ---------- */

function Rig({ reduced }: { reduced: boolean }) {
  const { camera, size } = useThree();
  const look = useRef(new THREE.Vector3(0, TOP_Y + 1.3, 0));
  const pos = useRef(new THREE.Vector3());
  const first = useRef(true);

  useFrame((_, dt) => {
    const step = Math.min(dt, 1 / 20);
    const target = stopFromProgress(elevator.progress);
    // Amortiguado: la cabina acelera y frena aunque el scroll sea brusco.
    const k = reduced ? 1 : 1 - Math.exp(-step * 4.5);
    const prev = elevator.stop;
    elevator.stop = first.current ? target : prev + (target - prev) * k;
    elevator.velocity = step > 0 ? (elevator.stop - prev) / step : 0;
    elevator.doors = doorsFromStop(elevator.stop) * (Math.abs(elevator.velocity) < 0.08 ? 1 : 0.5);

    const y = carY(elevator.stop);
    const p = elevator.progress;
    const narrow = size.width < 768;
    // La cámara orbita lentamente alrededor del hueco mientras baja.
    const angle = -0.55 + p * 1.25;
    const radius = narrow ? 14 : 11;
    const lift = 2.6 - p * 1.4;
    pos.current.set(Math.sin(angle) * radius, y + lift + 0.6, Math.cos(angle) * radius);
    // En desktop el ascensor queda a la derecha del texto.
    const offset = narrow ? 0 : -2.9;
    const right = new THREE.Vector3(Math.cos(angle), 0, -Math.sin(angle));
    pos.current.addScaledVector(right, offset);
    const lookTarget = new THREE.Vector3(0, y + 1.3, 0).addScaledVector(right, offset);

    if (first.current) {
      camera.position.copy(pos.current);
      look.current.copy(lookTarget);
      first.current = false;
    } else {
      const c = reduced ? 1 : 1 - Math.exp(-step * 3);
      camera.position.lerp(pos.current, c);
      look.current.lerp(lookTarget, c);
    }
    camera.lookAt(look.current);
  });
  return null;
}

/** Polvo suspendido en el hueco. Pseudoaleatorio con semilla fija: igual en cada carga. */
function makeDust(n = 500) {
  let seed = 7;
  const rand = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
  const arr = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    arr[i * 3] = (rand() - 0.5) * 7;
    arr[i * 3 + 1] = rand() * (MACHINE_Y + 2) - 1;
    arr[i * 3 + 2] = (rand() - 0.5) * 7;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(arr, 3));
  return g;
}

function Dust() {
  const geo = useMemo(() => makeDust(), []);
  const ref = useRef<THREE.Points>(null);
  useFrame((_, dt) => {
    if (ref.current) ref.current.rotation.y += dt * 0.01;
  });
  return (
    <points ref={ref} geometry={geo}>
      <pointsMaterial size={0.025} color="#ffd9a0" transparent opacity={0.45} depthWrite={false} />
    </points>
  );
}

export default function ElevatorScene() {
  const reduced = useReducedMotion();
  return (
    <Canvas
      dpr={[1, 1.75]}
      gl={{ antialias: false, powerPreference: "high-performance" }}
      camera={{ fov: 38, near: 0.1, far: 120, position: [6, TOP_Y + 3, 8] }}
      aria-hidden
    >
      <color attach="background" args={["#07090d"]} />
      <fog attach="fog" args={["#07090d", 12, 34]} />
      <Environment resolution={256} frames={1}>
        {/* Entorno armado con paneles de luz: da reflejos al acero sin bajar un HDR */}
        <Lightformer intensity={2} color="#9cc4ff" position={[-6, 4, 4]} scale={[6, 10, 1]} />
        <Lightformer intensity={3} color="#ffd29a" position={[5, 2, 6]} scale={[4, 6, 1]} />
        <Lightformer intensity={1} color="#ffffff" position={[0, 8, -6]} rotation-x={Math.PI / 4} scale={[10, 2, 1]} />
      </Environment>
      <ambientLight intensity={0.35} />
      <hemisphereLight args={["#6f8fb3", "#0b0d10", 0.5]} />
      <directionalLight position={[-6, 30, 10]} intensity={0.9} color="#9cc4ff" />
      <Shaft />
      <Car reduced={reduced} />
      <Ropes />
      <Dust />
      <Rig reduced={reduced} />
      <EffectComposer multisampling={4}>
        <Bloom intensity={0.9} luminanceThreshold={0.85} luminanceSmoothing={0.2} mipmapBlur />
        <Vignette offset={0.25} darkness={0.75} />
      </EffectComposer>
    </Canvas>
  );
}
