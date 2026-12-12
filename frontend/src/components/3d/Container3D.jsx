import { useMemo, useRef, useState } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Html, OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import { Box, DoorOpen, Eye, ShieldAlert } from "lucide-react";
import { WebGLErrorBoundary, isWebGLAvailable } from "./WebGLGuard";

function ContainerModel({
  containerType = "40ft Standard",
  capacityM3 = 67,
  availableSpaceM3 = 30,
  cargoBlocks = [],
  damageHotspots = [],
  doorsOpen = false,
  xray = false,
  highlightRisky = false,
  riskyCargoIds = [],
  onSelectHotspot,
}) {
  const leftDoorRef = useRef();
  const rightDoorRef = useRef();

  const is20ft = (containerType || "").includes("20ft");
  const isHC = (containerType || "").toLowerCase().includes("high cube");
  const isReefer = (containerType || "").toLowerCase().includes("reefer");

  const length = is20ft ? 2.8 : 4.4;
  const height = isHC ? 1.45 : 1.25;
  const width = 1.3;

  const bumpTex = useMemo(() => {
    const c = document.createElement("canvas");
    c.width = 128;
    c.height = 64;
    const ctx = c.getContext("2d");
    for (let x = 0; x < 128; x += 8) {
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(x, 0, 4, 64);
      ctx.fillStyle = "#666666";
      ctx.fillRect(x + 4, 0, 4, 64);
    }
    const t = new THREE.CanvasTexture(c);
    t.wrapS = THREE.RepeatWrapping;
    t.repeat.set(is20ft ? 4 : 7, 1);
    return t;
  }, [is20ft]);

  useFrame((_, delta) => {
    const targetLeft = doorsOpen ? -1.8 : 0;
    const targetRight = doorsOpen ? 1.8 : 0;
    if (leftDoorRef.current) {
      leftDoorRef.current.rotation.y = THREE.MathUtils.lerp(
        leftDoorRef.current.rotation.y,
        targetLeft,
        Math.min(1, delta * 6)
      );
    }
    if (rightDoorRef.current) {
      rightDoorRef.current.rotation.y = THREE.MathUtils.lerp(
        rightDoorRef.current.rotation.y,
        targetRight,
        Math.min(1, delta * 6)
      );
    }
  });

  const usedM3 = Math.max(0, capacityM3 - availableSpaceM3);
  const usedRatio = Math.min(1, Math.max(0, usedM3 / Math.max(1, capacityM3)));
  const freeRatio = Math.max(0.05, 1 - usedRatio);

  // Lay out cargo blocks inside container interior along X axis
  const blocksToRender = useMemo(() => {
    if (cargoBlocks.length > 0) {
      const totalBlockVol = cargoBlocks.reduce((acc, b) => acc + (b.volume_m3 || 4), 0);
      const scale = Math.min(usedRatio, 0.92) / Math.max(0.1, totalBlockVol / Math.max(1, capacityM3));
      let cursor = -length / 2 + 0.12;
      return cargoBlocks.map((b, idx) => {
        const frac = ((b.volume_m3 || 4) / Math.max(1, capacityM3)) * scale;
        const bx = Math.max(0.28, Math.min(length * 0.7, length * frac));
        const posX = cursor + bx / 2;
        cursor += bx + 0.05;
        return { ...b, bx, posX, idx };
      });
    }
    if (usedRatio > 0.03) {
      const bx = (length - 0.25) * usedRatio;
      return [
        {
          cargo_id: "EXISTING_LOAD",
          cargo_type: "Allocated Cargo",
          exporter_name: "Onboard Load",
          volume_m3: Number(usedM3.toFixed(1)),
          color: "#7A9A6B",
          bx,
          posX: -length / 2 + 0.12 + bx / 2,
          idx: 0,
        },
      ];
    }
    return [];
  }, [cargoBlocks, usedRatio, capacityM3, length, usedM3]);

  const freeLen = Math.max(0.2, (length - 0.22) * freeRatio);
  const freePosX = length / 2 - 0.12 - freeLen / 2;

  const shellOpacity = xray ? 0.16 : 0.85;
  const shellColor = isReefer ? "#E8DFCE" : "#5B4632";

  return (
    <group>
      {/* Floor */}
      <mesh position={[0, -height / 2, 0]} receiveShadow>
        <boxGeometry args={[length, 0.06, width]} />
        <meshStandardMaterial color="#3E2F21" roughness={0.8} />
      </mesh>

      {/* Back wall (Reefer unit end) */}
      <mesh position={[-length / 2, 0, 0]}>
        <boxGeometry args={[0.06, height, width]} />
        <meshStandardMaterial
          color={isReefer ? "#D4C6AA" : "#4A3728"}
          transparent={xray}
          opacity={xray ? 0.28 : 1}
        />
      </mesh>

      {/* Roof & Side walls */}
      <mesh position={[0, height / 2, 0]}>
        <boxGeometry args={[length, 0.05, width]} />
        <meshStandardMaterial
          color={shellColor}
          bumpMap={bumpTex}
          bumpScale={0.025}
          transparent
          opacity={xray ? 0.12 : 0.92}
        />
      </mesh>
      <mesh position={[0, 0, -width / 2]}>
        <boxGeometry args={[length, height, 0.05]} />
        <meshStandardMaterial
          color={shellColor}
          bumpMap={bumpTex}
          bumpScale={0.025}
          transparent
          opacity={shellOpacity}
        />
      </mesh>
      {!xray && !doorsOpen && (
        <mesh position={[0, 0, width / 2]}>
          <boxGeometry args={[length, height, 0.04]} />
          <meshStandardMaterial
            color={shellColor}
            bumpMap={bumpTex}
            bumpScale={0.025}
            transparent
            opacity={0.28}
          />
        </mesh>
      )}

      {/* Hinged Rear Doors */}
      <group position={[length / 2, 0, -width / 2]} ref={leftDoorRef}>
        <mesh position={[0, 0, width / 4]}>
          <boxGeometry args={[0.05, height - 0.04, width / 2 - 0.02]} />
          <meshStandardMaterial color="#4A3728" metalness={0.3} roughness={0.5} />
        </mesh>
      </group>
      <group position={[length / 2, 0, width / 2]} ref={rightDoorRef}>
        <mesh position={[0, 0, -width / 4]}>
          <boxGeometry args={[0.05, height - 0.04, width / 2 - 0.02]} />
          <meshStandardMaterial color="#4A3728" metalness={0.3} roughness={0.5} />
        </mesh>
      </group>

      {/* Loaded Cargo Blocks */}
      {blocksToRender.map((b) => {
        const isRisky = highlightRisky && riskyCargoIds.includes(b.cargo_id);
        return (
          <mesh key={b.cargo_id + b.idx} position={[b.posX, -height / 2 + 0.42, 0]}>
            <boxGeometry args={[b.bx, 0.76, width * 0.76]} />
            <meshStandardMaterial
              color={isRisky ? "#A63D2F" : b.color}
              emissive={isRisky ? "#A63D2F" : "#000000"}
              emissiveIntensity={isRisky ? 0.65 : 0}
              roughness={0.45}
            />
          </mesh>
        );
      })}

      {/* Glowing Amber Free Space Volume */}
      {availableSpaceM3 > 0.2 && (
        <mesh position={[freePosX, -height / 2 + 0.45, 0]}>
          <boxGeometry args={[freeLen, 0.82, width * 0.78]} />
          <meshStandardMaterial
            color="#F4D9A0"
            emissive="#C8792C"
            emissiveIntensity={0.45}
            transparent
            opacity={0.26}
          />
        </mesh>
      )}

      {/* Damage Hotspot Markers */}
      {damageHotspots.map((spot) => (
        <group key={spot.id} position={spot.position || [0.5, 0.3, 0.55]}>
          <Html center distanceFactor={6}>
            <button
              type="button"
              onClick={() => onSelectHotspot && onSelectHotspot(spot)}
              className="px-2 py-0.5 rounded-full bg-crimson text-cream text-[10px] font-bold border border-champagne shadow-lg animate-pulse whitespace-nowrap"
              title={spot.note}
            >
              ! {spot.type}
            </button>
          </Html>
        </group>
      ))}
    </group>
  );
}

export default function Container3D({
  containerId = "CTR0001",
  containerType = "40ft Standard",
  capacityM3 = 67,
  availableSpaceM3 = 30,
  utilizationPct = 55,
  healthScore = 88,
  lastInspection = null,
  cargoBlocks = [],
  damageHotspots = [],
  riskyCargoIds = [],
  heightClass = "h-80",
}) {
  const [doorsOpen, setDoorsOpen] = useState(true);
  const [xray, setXray] = useState(true);
  const [insideView, setInsideView] = useState(false);
  const [highlightRisky, setHighlightRisky] = useState(riskyCargoIds.length > 0);
  const [selectedHotspot, setSelectedHotspot] = useState(null);

  const webglOk = typeof window !== "undefined" && isWebGLAvailable();
  const radius = 18;
  const circ = 2 * Math.PI * radius;
  const dash = circ - (Math.min(100, Math.max(0, healthScore)) / 100) * circ;

  const fallbackView = (
    <div className={`${heightClass} rounded-xl bg-espresso-deep border border-champagne/25 p-4 flex flex-col justify-between`}>
      <div className="flex justify-between items-center text-xs text-champagne">
        <span>3D Preview Fallback ({containerId} — {containerType})</span>
        <span>Util: {utilizationPct}%</span>
      </div>
      <div className="w-full h-10 rounded-lg bg-mocha/50 border border-champagne/30 flex overflow-hidden">
        <div
          style={{ width: `${Math.min(100, utilizationPct)}%` }}
          className="bg-sage/80 h-full flex items-center justify-center text-[11px] font-semibold text-espresso-deep"
        >
          Loaded ({Math.max(0, (capacityM3 - availableSpaceM3).toFixed(1))} m3)
        </div>
        <div className="flex-1 bg-amber-burnt/30 h-full flex items-center justify-center text-[11px] text-champagne">
          Free ({availableSpaceM3} m3)
        </div>
      </div>
      <div className="text-[11px] text-cream/70">
        Health: {healthScore}/100 | Hotspots: {damageHotspots.length}
      </div>
    </div>
  );

  return (
    <div className="rounded-2xl border border-champagne/25 bg-espresso-deep/90 overflow-hidden">
      {/* Top Controls Bar */}
      <div className="px-3 py-2 border-b border-champagne/15 flex flex-wrap items-center justify-between gap-2 bg-mocha/25">
        <div className="flex items-center gap-2 text-xs">
          <span className="font-semibold text-champagne">{containerId}</span>
          <span className="text-cream/70">{containerType}</span>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => setDoorsOpen((v) => !v)}
            className={`px-2.5 py-1 rounded-lg text-[11px] inline-flex items-center gap-1 border ${
              doorsOpen ? "bg-amber-burnt text-espresso-deep border-champagne" : "bg-espresso text-champagne border-champagne/25"
            }`}
          >
            <DoorOpen className="w-3.5 h-3.5" /> {doorsOpen ? "Doors Open" : "Open Doors"}
          </button>
          <button
            type="button"
            onClick={() => setXray((v) => !v)}
            className={`px-2.5 py-1 rounded-lg text-[11px] inline-flex items-center gap-1 border ${
              xray ? "bg-champagne text-espresso-deep border-champagne" : "bg-espresso text-champagne border-champagne/25"
            }`}
          >
            <Box className="w-3.5 h-3.5" /> X-Ray
          </button>
          <button
            type="button"
            onClick={() => setInsideView((v) => !v)}
            className={`px-2.5 py-1 rounded-lg text-[11px] inline-flex items-center gap-1 border ${
              insideView ? "bg-champagne text-espresso-deep border-champagne" : "bg-espresso text-champagne border-champagne/25"
            }`}
          >
            <Eye className="w-3.5 h-3.5" /> {insideView ? "Exterior" : "Inside View"}
          </button>
          <button
            type="button"
            onClick={() => setHighlightRisky((v) => !v)}
            className={`px-2.5 py-1 rounded-lg text-[11px] inline-flex items-center gap-1 border ${
              highlightRisky ? "bg-crimson text-cream border-red-300/40" : "bg-espresso text-champagne border-champagne/25"
            }`}
          >
            <ShieldAlert className="w-3.5 h-3.5" /> Risky Pairs ({riskyCargoIds.length})
          </button>
        </div>
      </div>

      {/* 3D Canvas + HUD */}
      <div className={`relative ${heightClass}`}>
        {webglOk ? (
          <WebGLErrorBoundary fallback={fallbackView}>
            <Canvas
              camera={{
                position: insideView ? [2.2, 0.35, 0.4] : [3.8, 2.2, 4.0],
                fov: insideView ? 62 : 42,
              }}
              dpr={[1, 1.5]}
            >
              <ambientLight intensity={0.65} color="#FBF3E2" />
              <directionalLight position={[5, 8, 5]} intensity={1.35} color="#F4D9A0" />
              <pointLight position={[-3, 2, -2]} intensity={0.8} color="#C8792C" />
              <ContainerModel
                containerType={containerType}
                capacityM3={capacityM3}
                availableSpaceM3={availableSpaceM3}
                cargoBlocks={cargoBlocks}
                damageHotspots={damageHotspots}
                doorsOpen={doorsOpen}
                xray={xray}
                highlightRisky={highlightRisky}
                riskyCargoIds={riskyCargoIds}
                onSelectHotspot={setSelectedHotspot}
              />
              <OrbitControls enableDamping dampingFactor={0.08} />
            </Canvas>
          </WebGLErrorBoundary>
        ) : (
          fallbackView
        )}

        {/* Health Ring & Utilization HUD */}
        <div className="absolute top-3 left-3 pointer-events-none flex items-center gap-3 bg-espresso-deep/85 border border-champagne/25 rounded-xl px-3 py-2 backdrop-blur">
          <svg width="44" height="44" className="-rotate-90">
            <circle cx="22" cy="22" r={radius} stroke="#5B4632" strokeWidth="4" fill="none" />
            <circle
              cx="22"
              cy="22"
              r={radius}
              stroke={healthScore >= 75 ? "#7A9A6B" : healthScore >= 60 ? "#C8792C" : "#A63D2F"}
              strokeWidth="4"
              fill="none"
              strokeDasharray={circ}
              strokeDashoffset={dash}
              strokeLinecap="round"
            />
          </svg>
          <div className="text-[11px] leading-tight">
            <div className="text-champagne font-semibold">Health {healthScore}/100</div>
            <div className="text-cream/80">Util: {utilizationPct}% ({availableSpaceM3} m3 free)</div>
            <div className="text-cream/60">
              {lastInspection
                ? `Inspected ${lastInspection.inspection_date || ""} (${lastInspection.inspection_mode || "N/A"})`
                : "No inspection logged"}
            </div>
          </div>
        </div>

        {/* Legend */}
        <div className="absolute bottom-3 left-3 pointer-events-none flex flex-wrap gap-2 text-[10px] bg-espresso-deep/80 px-2.5 py-1.5 rounded-lg border border-champagne/20">
          <span className="inline-flex items-center gap-1 text-champagne">
            <span className="w-2.5 h-2.5 rounded-sm bg-amber-burnt/70 border border-champagne" /> Free Space
          </span>
          <span className="inline-flex items-center gap-1 text-cream/85">
            <span className="w-2.5 h-2.5 rounded-sm bg-sage" /> Loaded Cargo
          </span>
          {riskyCargoIds.length > 0 && (
            <span className="inline-flex items-center gap-1 text-[#F7B2A8]">
              <span className="w-2.5 h-2.5 rounded-sm bg-crimson" /> Risky Mix
            </span>
          )}
        </div>

        {/* Hotspot Detail Popover */}
        {selectedHotspot && (
          <div className="absolute top-3 right-3 max-w-xs bg-espresso-deep/95 border border-crimson rounded-xl p-3 text-xs space-y-1 shadow-xl">
            <div className="flex justify-between items-center font-semibold text-[#F7B2A8]">
              <span>Damage Marker: {selectedHotspot.type}</span>
              <button type="button" onClick={() => setSelectedHotspot(null)} className="text-champagne ml-2">✕</button>
            </div>
            <div className="text-cream/85">{selectedHotspot.note}</div>
            <div className="text-[10px] text-cream/60">Severity: {selectedHotspot.severity} (Decision support only)</div>
          </div>
        )}
      </div>
    </div>
  );
}
