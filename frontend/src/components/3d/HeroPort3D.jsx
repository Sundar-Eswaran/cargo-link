import { useMemo, useRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Float, Sparkles } from "@react-three/drei";
import * as THREE from "three";
import { WebGLErrorBoundary, isWebGLAvailable } from "./WebGLGuard";

function useCorrugatedTexture() {
  return useMemo(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 128;
    canvas.height = 64;
    const ctx = canvas.getContext("2d");
    for (let x = 0; x < 128; x += 8) {
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(x, 0, 4, 64);
      ctx.fillStyle = "#888888";
      ctx.fillRect(x + 4, 0, 4, 64);
    }
    const tex = new THREE.CanvasTexture(canvas);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(3, 1);
    return tex;
  }, []);
}

function PortScene({ reducedMotion }) {
  const camGroup = useRef();
  const bumpTex = useCorrugatedTexture();

  useFrame((state) => {
    if (reducedMotion || !camGroup.current) return;
    const t = state.clock.getElapsedTime();
    camGroup.current.rotation.y = Math.sin(t * 0.14) * 0.12 - 0.15;
    camGroup.current.position.y = Math.sin(t * 0.25) * 0.15;
  });

  const containers = [
    { pos: [-2.8, 0.5, -1.5], color: "#5B4632", size: [2.4, 1.0, 1.0] },
    { pos: [-2.8, 1.55, -1.5], color: "#C8792C", size: [2.4, 1.0, 1.0] },
    { pos: [-0.2, 0.5, -2.0], color: "#3E2F21", size: [2.4, 1.0, 1.0] },
    { pos: [-0.2, 1.55, -2.0], color: "#7A9A6B", size: [2.4, 1.0, 1.0] },
    { pos: [-0.2, 2.6, -2.0], color: "#C8792C", size: [2.4, 1.0, 1.0] },
    { pos: [2.5, 0.5, -1.2], color: "#5B4632", size: [2.4, 1.0, 1.0] },
    { pos: [2.5, 1.55, -1.2], color: "#8C5A2B", size: [2.4, 1.0, 1.0] },
    { pos: [1.3, 0.5, -3.5], color: "#4A3728", size: [2.8, 1.0, 1.0] },
  ];

  return (
    <group ref={camGroup}>
      <ambientLight intensity={0.45} color="#F4D9A0" />
      <directionalLight position={[6, 9, 5]} intensity={1.8} color="#F4D9A0" />
      <pointLight position={[-4, 4, 2]} intensity={1.4} color="#C8792C" />

      {/* Port deck */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.05, -2]}>
        <planeGeometry args={[32, 22]} />
        <meshStandardMaterial color="#1E1610" roughness={0.85} metalness={0.15} />
      </mesh>

      {/* Stacked corrugated containers */}
      {containers.map((c, idx) => (
        <mesh key={idx} position={c.pos} castShadow receiveShadow>
          <boxGeometry args={c.size} />
          <meshStandardMaterial
            color={c.color}
            bumpMap={bumpTex}
            bumpScale={0.04}
            roughness={0.55}
            metalness={0.35}
          />
        </mesh>
      ))}

      {/* Cargo ship silhouette in warm mist */}
      <Float speed={reducedMotion ? 0 : 0.8} floatIntensity={0.15} rotationIntensity={0.02}>
        <group position={[1.5, 0.4, -7.2]}>
          <mesh>
            <boxGeometry args={[9.5, 1.1, 2.2]} />
            <meshStandardMaterial color="#241A13" roughness={0.7} metalness={0.4} />
          </mesh>
          <mesh position={[-3.2, 1.2, 0]}>
            <boxGeometry args={[1.6, 1.5, 1.8]} />
            <meshStandardMaterial color="#3E2F21" roughness={0.6} />
          </mesh>
          <mesh position={[-3.2, 1.7, 0.92]}>
            <boxGeometry args={[1.1, 0.18, 0.05]} />
            <meshStandardMaterial color="#F4D9A0" emissive="#C8792C" emissiveIntensity={2.0} />
          </mesh>
        </group>
      </Float>

      {/* Gold dust particles */}
      {!reducedMotion && (
        <Sparkles count={70} scale={[12, 5, 8]} size={2.2} speed={0.25} opacity={0.55} color="#F4D9A0" />
      )}
    </group>
  );
}

function HeroFallback() {
  return (
    <div className="absolute inset-0 overflow-hidden pointer-events-none">
      <svg viewBox="0 0 1200 500" className="w-full h-full opacity-35" preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id="ray" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#F4D9A0" stopOpacity="0.25" />
            <stop offset="100%" stopColor="#2B2018" stopOpacity="0" />
          </linearGradient>
        </defs>
        <polygon points="750,0 1200,0 980,500 450,500" fill="url(#ray)" />
        <rect x="120" y="310" width="190" height="75" rx="4" fill="#5B4632" stroke="#F4D9A0" strokeOpacity="0.3" />
        <rect x="120" y="230" width="190" height="75" rx="4" fill="#C8792C" fillOpacity="0.7" stroke="#F4D9A0" strokeOpacity="0.35" />
        <rect x="330" y="310" width="210" height="75" rx="4" fill="#3E2F21" stroke="#F4D9A0" strokeOpacity="0.25" />
        <rect x="330" y="230" width="210" height="75" rx="4" fill="#7A9A6B" fillOpacity="0.65" stroke="#F4D9A0" strokeOpacity="0.3" />
      </svg>
    </div>
  );
}

export default function HeroPort3D() {
  const reducedMotion =
    typeof window !== "undefined" &&
    window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  const webglOk = typeof window !== "undefined" && isWebGLAvailable();

  if (!webglOk) {
    return <HeroFallback />;
  }

  return (
    <WebGLErrorBoundary fallback={<HeroFallback />}>
      <div className="absolute inset-0 pointer-events-none opacity-80">
        <Canvas camera={{ position: [0, 2.3, 6.2], fov: 45 }} dpr={[1, 1.5]}>
          <fog attach="fog" args={["#2B2018", 5, 16]} />
          <PortScene reducedMotion={reducedMotion} />
        </Canvas>
      </div>
    </WebGLErrorBoundary>
  );
}
