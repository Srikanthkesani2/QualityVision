import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { Box, RotateCcw } from "lucide-react";

// Procedural visualization only — not a reconstruction of any inspected image.
function profile() {
  const pts: [number, number][] = [
    [0, 0], [0.62, 0], [0.7, 0.05], [0.72, 0.2], [0.72, 1.55], [0.7, 1.75], [0.6, 2.0],
    [0.42, 2.25], [0.27, 2.45], [0.24, 2.6], [0.24, 2.85], [0.27, 2.88], [0.27, 2.92], [0, 2.92],
  ];
  return pts.map(([x, y]) => new THREE.Vector2(x, y - 1.45));
}

function Controls({ resetKey, idle }: { resetKey: number; idle: boolean }) {
  const { camera, gl, invalidate } = useThree();
  const ref = useRef<OrbitControls | null>(null);
  useEffect(() => {
    const c = new OrbitControls(camera, gl.domElement);
    c.enableDamping = true;
    c.enablePan = false;
    c.minDistance = 3.6;
    c.maxDistance = 7.5;
    c.minPolarAngle = 0.5;
    c.maxPolarAngle = 2.0;
    c.saveState();
    ref.current = c;
    return () => c.dispose();
  }, [camera, gl]);
  useEffect(() => {
    ref.current?.reset();
    invalidate();
  }, [resetKey, invalidate]);
  useFrame(() => {
    const c = ref.current;
    if (!c) return;
    c.autoRotate = idle;
    c.autoRotateSpeed = 0.6;
    c.update();
  });
  return null;
}

function Bottle({ wire, idle }: { wire: boolean; idle: boolean }) {
  const geo = useMemo(() => new THREE.LatheGeometry(profile(), 72), []);
  const cap = useMemo(() => new THREE.CylinderGeometry(0.29, 0.29, 0.34, 48), []);
  const scan = useRef<THREE.Mesh>(null);
  const t = useRef(0);
  useFrame((_, d) => {
    if (!idle) return;
    t.current += Math.min(d, 0.05);
    if (scan.current) scan.current.position.y = Math.sin(t.current * 0.9) * 1.45;
  });
  return (
    <group>
      {!wire && (
        <mesh geometry={geo}>
          <meshPhysicalMaterial color="#2a3a44" metalness={0.35} roughness={0.18} transmission={0.55} thickness={0.6} transparent opacity={0.9} clearcoat={1} />
        </mesh>
      )}
      <mesh geometry={geo} scale={1.002}>
        <meshBasicMaterial color="#49DDF2" wireframe transparent opacity={wire ? 0.55 : 0.08} />
      </mesh>
      <mesh geometry={cap} position={[0, 1.62, 0]}>
        <meshStandardMaterial color="#C7FA45" metalness={0.6} roughness={0.35} wireframe={wire} />
      </mesh>
      <mesh ref={scan} rotation-x={-Math.PI / 2}>
        <ringGeometry args={[0.8, 1.15, 64]} />
        <meshBasicMaterial color="#C7FA45" transparent opacity={0.35} side={THREE.DoubleSide} />
      </mesh>
    </group>
  );
}

function hasWebGL() {
  try {
    const c = document.createElement("canvas");
    return !!(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}

export default function Bottle3D({ reduceMotion }: { reduceMotion: boolean }) {
  const wrap = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(true);
  const [wire, setWire] = useState(false);
  const [resetKey, setResetKey] = useState(0);
  const [gl] = useState(hasWebGL);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setVisible(!!e?.isIntersecting && !document.hidden));
    io.observe(el);
    const vis = () => setVisible(!document.hidden);
    document.addEventListener("visibilitychange", vis);
    return () => (io.disconnect(), document.removeEventListener("visibilitychange", vis));
  }, []);

  if (!gl) return <Fallback />;
  const idle = visible && !reduceMotion;

  return (
    <div ref={wrap} className="relative h-full w-full" data-scene-ready={ready || undefined}>
      <Canvas
        dpr={[1, 1.5]}
        frameloop={visible ? "always" : "never"}
        camera={{ position: [3.2, 1.4, 4], fov: 38 }}
        gl={{ antialias: true, alpha: true, powerPreference: "low-power" }}
        onCreated={() => setReady(true)}
        aria-label="Interactive 3D bottle visualization"
      >
        <ambientLight intensity={0.35} />
        <directionalLight position={[3, 4, 2]} intensity={1.4} />
        <pointLight position={[-3, 1, -2]} intensity={18} color="#49DDF2" />
        <pointLight position={[2, -1, 3]} intensity={6} color="#C7FA45" />
        <Bottle wire={wire} idle={idle} />
        <gridHelper args={[8, 32, "#2b3a46", "#1a242d"]} position={[0, -1.46, 0]} />
        <Controls resetKey={resetKey} idle={idle} />
      </Canvas>
      <div className="absolute bottom-3 right-3 flex gap-1.5">
        <button onClick={() => setWire((w) => !w)} className="flex items-center gap-1.5 border border-border bg-background/80 px-2.5 py-1 font-mono text-[0.62rem] uppercase tracking-wider hover:text-primary" aria-pressed={wire}>
          <Box className="h-3 w-3" /> {wire ? "Solid" : "Wireframe"}
        </button>
        <button onClick={() => setResetKey((k) => k + 1)} className="flex items-center gap-1.5 border border-border bg-background/80 px-2.5 py-1 font-mono text-[0.62rem] uppercase tracking-wider hover:text-primary">
          <RotateCcw className="h-3 w-3" /> Reset
        </button>
      </div>
    </div>
  );
}

export function Fallback() {
  return (
    <div className="flex h-full items-center justify-center">
      <svg viewBox="0 0 100 200" className="h-4/5 opacity-70" aria-label="Bottle visualization (static)">
        <path d="M38 10h24v14l4 6v12l14 22v120q0 6-6 6H26q-6 0-6-6V64l14-22V30l4-6z" fill="none" stroke="var(--cyan)" strokeWidth="1" />
        <rect x="37" y="4" width="26" height="8" fill="var(--lime)" />
      </svg>
    </div>
  );
}
