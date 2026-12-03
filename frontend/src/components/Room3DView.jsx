import React, { useMemo, useRef, useState, Suspense } from 'react';
import { Canvas } from '@react-three/fiber';
import { OrbitControls, Text, Environment, ContactShadows } from '@react-three/drei';
import { Box, RotateCw, ZoomIn, Eye } from 'lucide-react';

const ROOM_WIDTH = 10;
const ROOM_DEPTH = 8;
const ROOM_HEIGHT = 3.2;

/**
 * Concept-specific aesthetic materials palette.
 * Wall colour is derived from the concept style so 3D matches the rendered image.
 */
function getConceptPalette(styleText = '') {
  const s = (styleText || '').toLowerCase();
  const has = (...words) => words.some(w => s.includes(w));

  // Check for explicit colour words in style text first
  if (has('navy', 'dark blue', 'deep blue')) {
    return { wood: '#2c1a0e', fabric: '#1e3a5f', accent: '#d4af37', metal: '#c9a84c', wall: '#1a2e4a', floor: '#c8b99a', leather: '#8b4513', rug: '#2c3e6b' };
  }
  if (has('charcoal', 'dark grey', 'dark gray', 'industrial')) {
    return { wood: '#5c3d2e', fabric: '#3f3f46', accent: '#b45309', metal: '#27272a', wall: '#3a3a3a', floor: '#6b5a4e', leather: '#9a3412', rug: '#4a4a4a' };
  }
  if (has('white', 'minimalist all-white', 'pure white')) {
    return { wood: '#e8dcc8', fabric: '#f8f8f8', accent: '#94a3b8', metal: '#cbd5e1', wall: '#fafafa', floor: '#e8e0d4', leather: '#d4c5b0', rug: '#f0ece6' };
  }
  if (has('sage', 'green', 'sage green')) {
    return { wood: '#d4c4a8', fabric: '#e8f0e4', accent: '#6b7c5a', metal: '#8a9e7c', wall: '#9caf88', floor: '#d4c4a8', leather: '#8b7355', rug: '#c8d8bc' };
  }
  if (has('walnut', 'dark walnut', 'luxury dark')) {
    return { wood: '#4a2c0a', fabric: '#2d1b0e', accent: '#c9872f', metal: '#b8841e', wall: '#1e1410', floor: '#3d2510', leather: '#7a3b1e', rug: '#2d1e10' };
  }
  if (has('scandi', 'scandinavian', 'oak', 'warm white')) {
    return { wood: '#d4b896', fabric: '#f5f0e8', accent: '#8b7355', metal: '#9b9b9b', wall: '#faf6f0', floor: '#e0d0b8', leather: '#c4a882', rug: '#e8dfd0' };
  }
  if (has('japandi', 'zen', 'natural oak', 'taupe')) {
    return { wood: '#c8a878', fabric: '#e8dec8', accent: '#4a4a4a', metal: '#2a2a2a', wall: '#ece5d8', floor: '#c4a878', leather: '#8a6545', rug: '#d8cebc' };
  }
  if (has('luxury', 'penthouse', 'hotel', 'opulent', 'gold', 'brass')) {
    return { wood: '#2a1a0a', fabric: '#1a3a5a', accent: '#c9a84c', metal: '#d4af37', wall: '#f0ece4', floor: '#e8e0d0', leather: '#1a1a2a', rug: '#2a2845' };
  }
  if (has('cobalt', 'bold cobalt')) {
    return { wood: '#1a1a2e', fabric: '#003399', accent: '#ffd700', metal: '#e8d5a3', wall: '#002080', floor: '#3a3a5a', leather: '#1a0a00', rug: '#001a66' };
  }
  if (has('boho', 'bohemian', 'terracotta')) {
    return { wood: '#8b4513', fabric: '#f4e4c1', accent: '#c45c2a', metal: '#8b6914', wall: '#f0e0c8', floor: '#c49a6c', leather: '#a0522d', rug: '#c45c2a' };
  }
  // Default Modern Minimal
  return { wood: '#c8a878', fabric: '#f4f4f5', accent: '#3b82f6', metal: '#64748b', wall: '#f8f8f6', floor: '#d8c8b0', leather: '#a07850', rug: '#e0d8cc' };
}

/** Convert a spatial_map item's 0-100% floor-plan box into 3D world position + size.
 *  Enforces minimum real-world sizes per furniture type so nothing renders invisibly small. */
function toWorld(item, roomWidth, roomDepth) {
  const xPct = Number(item.x) || 0;
  const yPct = Number(item.y) || 0;
  const wPct = Math.max(Number(item.w) || 8, 5);
  const hPct = Math.max(Number(item.h) || 8, 5);
  const rawWidth = (wPct / 100) * roomWidth;
  const rawDepth = (hPct / 100) * roomDepth;

  // Minimum real-world sizes in metres so every piece is actually visible
  const t = (item.type || item.name || '').toLowerCase().replace(/[^a-z0-9]+/g, '_');
  let minW = 0.6, minD = 0.5;
  if (t.includes('bed')) { minW = 1.4; minD = 1.8; }
  else if (t.includes('sofa') || t.includes('couch')) { minW = 1.8; minD = 0.8; }
  else if (t.includes('wardrobe') || t.includes('almira')) { minW = 1.0; minD = 0.5; }
  else if (t.includes('desk') || t.includes('table')) { minW = 1.0; minD = 0.6; }
  else if (t.includes('chair')) { minW = 0.5; minD = 0.5; }
  else if (t.includes('shelf') || t.includes('cabinet') || t.includes('bookcase')) { minW = 0.9; minD = 0.35; }
  else if (t.includes('rug') || t.includes('carpet')) { minW = 1.5; minD = 1.2; }
  else if (t.includes('nightstand') || t.includes('side_table')) { minW = 0.45; minD = 0.4; }

  const width = Math.max(rawWidth, minW);
  const depth = Math.max(rawDepth, minD);
  const centerXPct = xPct + wPct / 2;
  const centerYPct = yPct + hPct / 2;
  const worldX = (centerXPct / 100) * roomWidth - roomWidth / 2;
  const worldZ = (centerYPct / 100) * roomDepth - roomDepth / 2;
  return { worldX, worldZ, width, depth };
}

/* =========================================================================
   PROCEDURAL 3D FURNITURE PIECES
   ========================================================================= */

// 1. Bed with frame, mattress, headboard, and dual pillows
function BedModel({ width, depth, palette, hovered }) {
  const frameH = 0.25;
  const mattressH = 0.22;
  const headboardH = 0.85;
  const headboardD = 0.08;

  return (
    <group>
      {/* Base frame */}
      <mesh position={[0, frameH / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[width, frameH, depth]} />
        <meshStandardMaterial color={hovered ? '#ffffff' : palette.wood} roughness={0.6} />
      </mesh>
      {/* Mattress */}
      <mesh position={[0, frameH + mattressH / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[width * 0.94, mattressH, depth * 0.94]} />
        <meshStandardMaterial color={palette.fabric} roughness={0.8} />
      </mesh>
      {/* Headboard */}
      <mesh position={[0, headboardH / 2, -depth / 2 + headboardD / 2]} castShadow receiveShadow>
        <boxGeometry args={[width * 1.02, headboardH, headboardD]} />
        <meshStandardMaterial color={hovered ? '#ffffff' : palette.accent} roughness={0.5} />
      </mesh>
      {/* Left Pillow */}
      <mesh position={[-width * 0.22, frameH + mattressH + 0.05, -depth * 0.32]} rotation={[0.15, 0, 0]} castShadow>
        <boxGeometry args={[width * 0.35, 0.1, depth * 0.2]} />
        <meshStandardMaterial color="#ffffff" roughness={0.9} />
      </mesh>
      {/* Right Pillow */}
      <mesh position={[width * 0.22, frameH + mattressH + 0.05, -depth * 0.32]} rotation={[0.15, 0, 0]} castShadow>
        <boxGeometry args={[width * 0.35, 0.1, depth * 0.2]} />
        <meshStandardMaterial color="#ffffff" roughness={0.9} />
      </mesh>
      {/* Bed runner blanket */}
      <mesh position={[0, frameH + mattressH + 0.01, depth * 0.28]} castShadow>
        <boxGeometry args={[width * 0.95, 0.02, depth * 0.35]} />
        <meshStandardMaterial color={palette.accent} roughness={0.7} />
      </mesh>
    </group>
  );
}

// 2. Sofa / Sectional with frame, seat cushions, backrest, and armrests
function SofaModel({ width, depth, palette, hovered }) {
  const baseH = 0.18;
  const seatH = 0.24;
  const backH = 0.55;
  const armW = Math.min(width * 0.12, 0.22);

  return (
    <group>
      {/* Base frame & feet */}
      <mesh position={[0, baseH / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[width, baseH, depth]} />
        <meshStandardMaterial color={hovered ? '#ffffff' : palette.wood} roughness={0.6} />
      </mesh>
      {/* Main seat cushion */}
      <mesh position={[0, baseH + seatH / 2, depth * 0.06]} castShadow receiveShadow>
        <boxGeometry args={[width - armW * 2, seatH, depth * 0.82]} />
        <meshStandardMaterial color={palette.fabric} roughness={0.8} />
      </mesh>
      {/* Backrest */}
      <mesh position={[0, baseH + backH / 2, -depth / 2 + depth * 0.12]} castShadow receiveShadow>
        <boxGeometry args={[width, backH, depth * 0.24]} />
        <meshStandardMaterial color={palette.fabric} roughness={0.8} />
      </mesh>
      {/* Left armrest */}
      <mesh position={[-width / 2 + armW / 2, baseH + backH * 0.45, 0]} castShadow receiveShadow>
        <boxGeometry args={[armW, backH * 0.7, depth * 0.94]} />
        <meshStandardMaterial color={palette.fabric} roughness={0.8} />
      </mesh>
      {/* Right armrest */}
      <mesh position={[width / 2 - armW / 2, baseH + backH * 0.45, 0]} castShadow receiveShadow>
        <boxGeometry args={[armW, backH * 0.7, depth * 0.94]} />
        <meshStandardMaterial color={palette.fabric} roughness={0.8} />
      </mesh>
      {/* Accent Throw Pillow */}
      <mesh position={[-width * 0.25, baseH + seatH + 0.12, -depth * 0.15]} rotation={[0.2, 0.2, 0]} castShadow>
        <boxGeometry args={[0.25, 0.25, 0.1]} />
        <meshStandardMaterial color={palette.accent} roughness={0.7} />
      </mesh>
    </group>
  );
}

// 3. Desk / Table with polished top and 4 legs
function TableModel({ width, depth, palette, hovered, isDesk = false }) {
  const topH = 0.06;
  const legH = 0.68;
  const legThick = 0.06;
  const legOffsetX = width / 2 - legThick;
  const legOffsetZ = depth / 2 - legThick;

  return (
    <group>
      {/* Tabletop */}
      <mesh position={[0, legH + topH / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[width, topH, depth]} />
        <meshStandardMaterial color={hovered ? '#ffffff' : palette.wood} roughness={0.4} />
      </mesh>
      {/* 4 Legs */}
      {[
        [-legOffsetX, legH / 2, -legOffsetZ],
        [legOffsetX, legH / 2, -legOffsetZ],
        [-legOffsetX, legH / 2, legOffsetZ],
        [legOffsetX, legH / 2, legOffsetZ],
      ].map(([x, y, z], i) => (
        <mesh key={i} position={[x, y, z]} castShadow receiveShadow>
          <boxGeometry args={[legThick, legH, legThick]} />
          <meshStandardMaterial color={palette.metal} roughness={0.3} metalness={0.7} />
        </mesh>
      ))}
      {/* Desk drawers if study desk */}
      {isDesk && (
        <mesh position={[width * 0.28, legH - 0.18, 0]} castShadow receiveShadow>
          <boxGeometry args={[width * 0.32, 0.32, depth * 0.85]} />
          <meshStandardMaterial color={palette.wood} roughness={0.5} />
        </mesh>
      )}
    </group>
  );
}

// 4. Chair / Armchair / Bistro Chair with seat, 4 legs, and backrest
function ChairModel({ width, depth, palette, hovered }) {
  const seatH = 0.44;
  const seatThick = 0.05;
  const backH = 0.45;
  const legThick = 0.04;

  return (
    <group>
      {/* Seat */}
      <mesh position={[0, seatH, 0]} castShadow receiveShadow>
        <boxGeometry args={[width * 0.85, seatThick, depth * 0.85]} />
        <meshStandardMaterial color={hovered ? '#ffffff' : palette.fabric} roughness={0.7} />
      </mesh>
      {/* Backrest */}
      <mesh position={[0, seatH + backH / 2, -depth * 0.36]} castShadow receiveShadow>
        <boxGeometry args={[width * 0.85, backH, 0.04]} />
        <meshStandardMaterial color={palette.fabric} roughness={0.7} />
      </mesh>
      {/* 4 legs */}
      {[
        [-width * 0.36, seatH / 2, -depth * 0.36],
        [width * 0.36, seatH / 2, -depth * 0.36],
        [-width * 0.36, seatH / 2, depth * 0.36],
        [width * 0.36, seatH / 2, depth * 0.36],
      ].map(([x, y, z], i) => (
        <mesh key={i} position={[x, y, z]} castShadow>
          <boxGeometry args={[legThick, seatH, legThick]} />
          <meshStandardMaterial color={palette.metal} metalness={0.6} />
        </mesh>
      ))}
    </group>
  );
}

// 5. Wardrobe / Tall Storage Cabinet with divided doors and handles
function WardrobeModel({ width, depth, palette, hovered }) {
  const height = 2.1;
  return (
    <group>
      {/* Main body */}
      <mesh position={[0, height / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[width, height, depth]} />
        <meshStandardMaterial color={hovered ? '#ffffff' : palette.wood} roughness={0.5} />
      </mesh>
      {/* Door vertical divider line */}
      <mesh position={[0, height / 2, depth / 2 + 0.005]}>
        <boxGeometry args={[0.015, height * 0.94, 0.01]} />
        <meshStandardMaterial color="#1f2937" />
      </mesh>
      {/* Left handle */}
      <mesh position={[-0.04, height * 0.5, depth / 2 + 0.02]} castShadow>
        <boxGeometry args={[0.015, 0.18, 0.02]} />
        <meshStandardMaterial color={palette.metal} metalness={0.8} />
      </mesh>
      {/* Right handle */}
      <mesh position={[0.04, height * 0.5, depth / 2 + 0.02]} castShadow>
        <boxGeometry args={[0.015, 0.18, 0.02]} />
        <meshStandardMaterial color={palette.metal} metalness={0.8} />
      </mesh>
    </group>
  );
}

// 6. Planter / Indoor Plant / Balcony Greenery
function PlantModel({ width, depth, palette, hovered }) {
  const potR = Math.min(width, depth) * 0.35;
  const potH = 0.45;
  return (
    <group>
      {/* Ceramic pot */}
      <mesh position={[0, potH / 2, 0]} castShadow receiveShadow>
        <cylinderGeometry args={[potR * 0.95, potR * 0.75, potH, 16]} />
        <meshStandardMaterial color={hovered ? '#ffffff' : palette.accent} roughness={0.3} />
      </mesh>
      {/* Soil */}
      <mesh position={[0, potH * 0.95, 0]}>
        <cylinderGeometry args={[potR * 0.9, potR * 0.9, 0.04, 16]} />
        <meshStandardMaterial color="#3e2723" roughness={0.9} />
      </mesh>
      {/* Foliage cluster */}
      <mesh position={[0, potH + 0.3, 0]} castShadow>
        <sphereGeometry args={[potR * 1.1, 12, 12]} />
        <meshStandardMaterial color="#16a34a" roughness={0.7} />
      </mesh>
      <mesh position={[0.08, potH + 0.48, -0.05]} castShadow>
        <sphereGeometry args={[potR * 0.85, 10, 10]} />
        <meshStandardMaterial color="#22c55e" roughness={0.7} />
      </mesh>
      <mesh position={[-0.08, potH + 0.42, 0.06]} castShadow>
        <sphereGeometry args={[potR * 0.8, 10, 10]} />
        <meshStandardMaterial color="#15803d" roughness={0.7} />
      </mesh>
    </group>
  );
}

// 7. Lamp / Lighting with glowing shade and ambient pointLight
function LampModel({ width, depth, palette, hovered }) {
  const baseR = 0.16;
  const stemH = 1.35;
  const shadeH = 0.28;

  return (
    <group>
      {/* Base */}
      <mesh position={[0, 0.02, 0]} castShadow>
        <cylinderGeometry args={[baseR, baseR, 0.04, 16]} />
        <meshStandardMaterial color={palette.metal} metalness={0.8} />
      </mesh>
      {/* Stem */}
      <mesh position={[0, stemH / 2, 0]} castShadow>
        <cylinderGeometry args={[0.02, 0.02, stemH, 12]} />
        <meshStandardMaterial color={palette.metal} metalness={0.8} />
      </mesh>
      {/* Shade */}
      <mesh position={[0, stemH + shadeH / 2, 0]} castShadow>
        <cylinderGeometry args={[0.16, 0.24, shadeH, 16]} />
        <meshStandardMaterial color={hovered ? '#ffffff' : '#fef3c7'} emissive="#fef08a" emissiveIntensity={0.5} roughness={0.4} />
      </mesh>
      {/* Light glow */}
      <pointLight position={[0, stemH + shadeH / 2, 0]} color="#fef08a" intensity={0.4} distance={4} />
    </group>
  );
}

// 8. Rug / Floor textile
function RugModel({ width, depth, palette, hovered }) {
  return (
    <group>
      <mesh position={[0, 0.015, 0]} receiveShadow>
        <boxGeometry args={[width, 0.02, depth]} />
        <meshStandardMaterial color={hovered ? '#ffffff' : palette.rug} roughness={0.9} />
      </mesh>
    </group>
  );
}

// 9. Window
function WindowModel({ width, depth, palette }) {
  const frameH = 1.3;
  return (
    <group position={[0, 1.7, 0]}>
      {/* Outer frame */}
      <mesh castShadow receiveShadow>
        <boxGeometry args={[width, frameH, Math.max(depth, 0.15)]} />
        <meshStandardMaterial color="#ffffff" roughness={0.4} />
      </mesh>
      {/* Glass pane */}
      <mesh>
        <boxGeometry args={[width * 0.92, frameH * 0.88, 0.04]} />
        <meshStandardMaterial color="#bae6fd" transparent opacity={0.5} roughness={0.1} />
      </mesh>
      {/* Mullion cross */}
      <mesh>
        <boxGeometry args={[0.03, frameH * 0.88, 0.06]} />
        <meshStandardMaterial color="#ffffff" />
      </mesh>
      <mesh>
        <boxGeometry args={[width * 0.92, 0.03, 0.06]} />
        <meshStandardMaterial color="#ffffff" />
      </mesh>
    </group>
  );
}

// 10. Door
function DoorModel({ width, depth, palette }) {
  const doorH = 2.15;
  return (
    <group position={[0, doorH / 2, 0]}>
      {/* Door frame */}
      <mesh castShadow receiveShadow>
        <boxGeometry args={[width, doorH, Math.max(depth, 0.18)]} />
        <meshStandardMaterial color="#475569" roughness={0.5} />
      </mesh>
      {/* Door leaf */}
      <mesh position={[0, 0, 0.01]} castShadow receiveShadow>
        <boxGeometry args={[width * 0.88, doorH * 0.96, 0.05]} />
        <meshStandardMaterial color={palette.wood} roughness={0.6} />
      </mesh>
      {/* Handle */}
      <mesh position={[width * 0.32, 0, 0.05]} castShadow>
        <sphereGeometry args={[0.035, 12, 12]} />
        <meshStandardMaterial color="#eab308" metalness={0.9} />
      </mesh>
    </group>
  );
}

// 11. Balcony Swing Chair (specialized for outdoor living)
function SwingChairModel({ width, depth, palette, hovered }) {
  return (
    <group>
      {/* Stand base ring */}
      <mesh position={[0, 0.04, 0]} castShadow>
        <cylinderGeometry args={[0.42, 0.42, 0.04, 20]} />
        <meshStandardMaterial color={palette.metal} metalness={0.8} />
      </mesh>
      {/* Curved pole */}
      <mesh position={[0, 0.9, -0.28]} castShadow>
        <cylinderGeometry args={[0.03, 0.03, 1.8, 12]} />
        <meshStandardMaterial color={palette.metal} metalness={0.8} />
      </mesh>
      {/* Hanging basket / egg */}
      <mesh position={[0, 0.75, 0.05]} castShadow receiveShadow>
        <sphereGeometry args={[0.38, 16, 16, 0, Math.PI * 2, 0, Math.PI * 0.75]} />
        <meshStandardMaterial color={hovered ? '#ffffff' : palette.wood} roughness={0.7} side={2} />
      </mesh>
      {/* Cushion inside basket */}
      <mesh position={[0, 0.55, 0.05]} castShadow>
        <sphereGeometry args={[0.26, 12, 12]} />
        <meshStandardMaterial color={palette.fabric} roughness={0.8} />
      </mesh>
    </group>
  );
}

// 12. Shelving / Bookcase / Cabinet — open shelving unit, lower profile than wardrobe
function ShelvingModel({ width, depth, palette, hovered }) {
  const height = 1.4;
  const shelfCount = 3;
  return (
    <group>
      {/* Main body */}
      <mesh position={[0, height / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[width, height, depth]} />
        <meshStandardMaterial color={hovered ? '#ffffff' : palette.wood} roughness={0.5} />
      </mesh>
      {/* Shelf dividers */}
      {Array.from({ length: shelfCount }).map((_, i) => (
        <mesh key={i} position={[0, (i + 1) * (height / (shelfCount + 1)), depth / 2 + 0.005]} castShadow>
          <boxGeometry args={[width * 0.96, 0.025, 0.015]} />
          <meshStandardMaterial color={palette.metal} roughness={0.4} />
        </mesh>
      ))}
      {/* Handle bar */}
      <mesh position={[0, height * 0.5, depth / 2 + 0.02]} castShadow>
        <boxGeometry args={[width * 0.6, 0.018, 0.02]} />
        <meshStandardMaterial color={palette.metal} metalness={0.7} />
      </mesh>
    </group>
  );
}

/**
 * Procedural piece dispatcher based on item type slug
 */
function FurniturePiece({ item, roomWidth, roomDepth, palette }) {
  const [hovered, setHovered] = useState(false);
  const { worldX, worldZ, width, depth } = useMemo(
    () => toWorld(item, roomWidth, roomDepth),
    [item, roomWidth, roomDepth]
  );

  const t = (item.type || item.name || '').toLowerCase().replace(/[^a-z0-9]+/g, '_');

  const renderModel = () => {
    if (t.includes('swing') || t.includes('hanging')) {
      return <SwingChairModel width={width} depth={depth} palette={palette} hovered={hovered} />;
    }
    if (t.includes('bed')) {
      return <BedModel width={width} depth={depth} palette={palette} hovered={hovered} />;
    }
    if (t.includes('sofa') || t.includes('couch') || t.includes('sectional') || t.includes('loveseat') || t.includes('bench')) {
      return <SofaModel width={width} depth={depth} palette={palette} hovered={hovered} />;
    }
    if (t.includes('desk')) {
      return <TableModel width={width} depth={depth} palette={palette} hovered={hovered} isDesk={true} />;
    }
    if (t.includes('table') || t.includes('console') || t.includes('counter')) {
      return <TableModel width={width} depth={depth} palette={palette} hovered={hovered} isDesk={false} />;
    }
    if (t.includes('chair') || t.includes('armchair') || t.includes('stool')) {
      return <ChairModel width={width} depth={depth} palette={palette} hovered={hovered} />;
    }
    if (t.includes('wardrobe') || t.includes('almira') || t.includes('almirah')) {
      return <WardrobeModel width={width} depth={depth} palette={palette} hovered={hovered} />;
    }
    if (t.includes('cabinet') || t.includes('bookcase') || t.includes('bookshelf') || t.includes('shelf') || t.includes('shelving') || t.includes('dresser') || t.includes('sideboard') || t.includes('tv_console')) {
      // Render storage/shelving as a lower, wider unit — not a tall wardrobe
      return <ShelvingModel width={width} depth={depth} palette={palette} hovered={hovered} />;
    }
    if (t.includes('nightstand') || t.includes('side_table') || t.includes('bedside') || t.includes('end_table')) {
      // Small bedside table — render as a compact table
      return <TableModel width={Math.min(width, 0.7)} depth={Math.min(depth, 0.7)} palette={palette} hovered={hovered} isDesk={false} />;
    }
    if (t.includes('plant') || t.includes('planter') || t.includes('greenery')) {
      return <PlantModel width={width} depth={depth} palette={palette} hovered={hovered} />;
    }
    if (t.includes('light') || t.includes('lamp')) {
      return <LampModel width={width} depth={depth} palette={palette} hovered={hovered} />;
    }
    if (t.includes('rug') || t.includes('carpet')) {
      return <RugModel width={width} depth={depth} palette={palette} hovered={hovered} />;
    }
    if (t.includes('window')) {
      return <WindowModel width={width} depth={depth} palette={palette} />;
    }
    if (t.includes('door') || t.includes('opening')) {
      return <DoorModel width={width} depth={depth} palette={palette} />;
    }

    // Default stylish box fallback with bevel-like appearance
    return (
      <mesh position={[0, 0.35, 0]} castShadow receiveShadow>
        <boxGeometry args={[width, 0.7, depth]} />
        <meshStandardMaterial color={hovered ? '#ffffff' : palette.wood} roughness={0.6} />
      </mesh>
    );
  };

  return (
    <group
      position={[worldX, 0, worldZ]}
      onPointerOver={(e) => {
        e.stopPropagation();
        setHovered(true);
      }}
      onPointerOut={() => setHovered(false)}
    >
      {renderModel()}
      {hovered && (
        <Text
          position={[0, 1.4, 0]}
          fontSize={0.24}
          color="#1e293b"
          anchorX="center"
          anchorY="bottom"
          outlineWidth={0.015}
          outlineColor="#ffffff"
        >
          {item.name || item.type}
        </Text>
      )}
    </group>
  );
}

/**
 * Architectural room shell: floor + 3 walls + ceiling + skirting boards.
 * This is what makes the 3D view look like an actual room.
 */
function RoomShell({ palette, roomWidth, roomDepth }) {
  const halfW = roomWidth / 2;
  const halfD = roomDepth / 2;
  const wallCol = palette.wall;
  const floorCol = palette.floor;

  return (
    <group>
      {/* Floor */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow>
        <planeGeometry args={[roomWidth, roomDepth]} />
        <meshStandardMaterial color={floorCol} roughness={0.65} />
      </mesh>

      {/* Ceiling */}
      <mesh rotation={[Math.PI / 2, 0, 0]} position={[0, ROOM_HEIGHT, 0]}>
        <planeGeometry args={[roomWidth, roomDepth]} />
        <meshStandardMaterial color="#f8f8f6" roughness={0.9} side={2} />
      </mesh>

      {/* Back wall (far wall — viewer looks toward it) */}
      <mesh position={[0, ROOM_HEIGHT / 2, -halfD]} receiveShadow>
        <planeGeometry args={[roomWidth, ROOM_HEIGHT]} />
        <meshStandardMaterial color={wallCol} roughness={0.85} side={2} />
      </mesh>

      {/* Left wall */}
      <mesh position={[-halfW, ROOM_HEIGHT / 2, 0]} rotation={[0, Math.PI / 2, 0]} receiveShadow>
        <planeGeometry args={[roomDepth, ROOM_HEIGHT]} />
        <meshStandardMaterial color={wallCol} roughness={0.85} side={2} />
      </mesh>

      {/* Right wall — semi-transparent so you can see inside */}
      <mesh position={[halfW, ROOM_HEIGHT / 2, 0]} rotation={[0, -Math.PI / 2, 0]}>
        <planeGeometry args={[roomDepth, ROOM_HEIGHT]} />
        <meshStandardMaterial color={wallCol} roughness={0.85} side={2} transparent opacity={0.18} />
      </mesh>

      {/* Floor skirting boards for realism */}
      <mesh position={[0, 0.04, -halfD + 0.02]} castShadow>
        <boxGeometry args={[roomWidth, 0.08, 0.02]} />
        <meshStandardMaterial color="#e8e0d5" roughness={0.5} />
      </mesh>
      <mesh position={[-halfW + 0.01, 0.04, 0]} castShadow>
        <boxGeometry args={[0.02, 0.08, roomDepth]} />
        <meshStandardMaterial color="#e8e0d5" roughness={0.5} />
      </mesh>
    </group>
  );
}

// Surface/architecture slugs that should NEVER appear as 3D furniture pieces
const SKIP_3D_TYPES = new Set([
  'wall','wall_paint','wall_finish','wall_color','wall_colour','accent_wall','yellow_wall',
  'flooring','floor','tile_floor','floor_finish','ceiling','ceiling_paint','tray_ceiling',
  'coffered_ceiling','surface','paint','finish','wallpaper','curtain','blind','window_treatment',
]);

function _shouldSkip3D(item) {
  const t = (item.type || item.name || '').toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/_+/g, '_');
  if (SKIP_3D_TYPES.has(t)) return true;
  // Skip anything whose name contains "wall" unless it's a feature wall with furniture
  if (t.includes('wall') && !t.includes('wardrobe') && !t.includes('shelf') && !t.includes('unit')) return true;
  if (t.includes('floor') && !t.includes('floor_lamp')) return true;
  if (t.includes('ceiling')) return true;
  if (t.includes('paint') || t.includes('finish') || t.includes('tile')) return true;
  return false;
}

function Scene({ spatialMap, palette, roomWidth, roomDepth }) {
  // Filter out surfaces, wall paint, flooring — only render actual furniture/objects
  const furnitureOnly = (spatialMap || []).filter(item => !_shouldSkip3D(item));

  return (
    <>
      {/* Ambient base light */}
      <ambientLight intensity={0.55} color="#fff8f0" />

      {/* Main overhead light — mimics ceiling fixture */}
      <pointLight position={[0, ROOM_HEIGHT - 0.3, 0]} intensity={1.2} color="#fff5e0" castShadow
        shadow-mapSize={[1024, 1024]} />

      {/* Fill light from window side (left wall) */}
      <directionalLight position={[-roomWidth / 2, ROOM_HEIGHT * 0.7, 0]} intensity={0.6} color="#d6eaff" />

      {/* Key light — front-right, simulates natural light entering */}
      <directionalLight
        position={[roomWidth * 0.4, ROOM_HEIGHT * 0.8, roomDepth * 0.6]}
        intensity={0.9}
        castShadow
        shadow-mapSize={[1024, 1024]}
        shadow-camera-left={-8}
        shadow-camera-right={8}
        shadow-camera-top={8}
        shadow-camera-bottom={-8}
      />

      <RoomShell palette={palette} roomWidth={roomWidth} roomDepth={roomDepth} />

      {furnitureOnly.map((item, i) => (
        <FurniturePiece
          key={item.id || `${item.name}-${i}`}
          item={item}
          roomWidth={roomWidth}
          roomDepth={roomDepth}
          palette={palette}
        />
      ))}

      <ContactShadows position={[0, 0.005, 0]} opacity={0.35} scale={Math.max(roomWidth, roomDepth) * 1.5} blur={2.5} far={4} />
    </>
  );
}

export default function Room3DView({
  spatialMap = [],
  roomType = 'Room',
  currentStyle = '',
  roomDimensions = '',
}) {
  const controlsRef = useRef();

  // Parse room dimensions
  const { roomWidth, roomDepth } = useMemo(() => {
    const raw = String(roomDimensions || '');
    const match = raw.match(/(\d+(?:\.\d+)?)\s*(?:ft|feet|')?\s*[x×]\s*(\d+(?:\.\d+)?)\s*(?:ft|feet|')?/i);
    if (match) {
      const a = parseFloat(match[1]);
      const b = parseFloat(match[2]);
      if (a > 3 && a < 50 && b > 3 && b < 50) return { roomWidth: a, roomDepth: b };
    }
    return { roomWidth: ROOM_WIDTH, roomDepth: ROOM_DEPTH };
  }, [roomDimensions]);

  const palette = useMemo(() => getConceptPalette(currentStyle), [currentStyle]);

  const resetView = () => {
    if (controlsRef.current) {
      controlsRef.current.reset();
    }
  };

  const hasData = spatialMap && spatialMap.length > 0;

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="font-semibold text-gray-800 dark:text-zinc-100 flex items-center gap-2 text-sm sm:text-base">
            <Box className="w-4 h-4 text-blue-500" />
            3D {roomType || 'Room'} Spatial Visualization
          </h3>
          <p className="text-xs text-gray-500 dark:text-zinc-400">
            Concept-styled procedural 3D model: {currentStyle || 'Modern'} · Drag to rotate · Scroll to zoom
          </p>
        </div>
        <button
          onClick={resetView}
          className="flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-xl bg-blue-50 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300 hover:bg-blue-100 dark:hover:bg-blue-900/50 transition active:scale-95 shadow-sm"
          type="button"
        >
          <RotateCw className="w-3.5 h-3.5" /> Reset View
        </button>
      </div>

      <div className="relative flex-1 w-full bg-slate-900 dark:bg-zinc-950 border border-gray-100 dark:border-zinc-800 rounded-2xl overflow-hidden min-h-[380px] shadow-inner">
        {hasData ? (
          <Canvas shadows camera={{ position: [0, 1.6, 7], fov: 58 }}>
            <Suspense fallback={null}>
              <Scene
                spatialMap={spatialMap}
                palette={palette}
                roomWidth={roomWidth}
                roomDepth={roomDepth}
              />
              <Environment preset="apartment" />
            </Suspense>
            <OrbitControls
              ref={controlsRef}
              makeDefault
              enableDamping
              dampingFactor={0.08}
              minDistance={2}
              maxDistance={14}
              maxPolarAngle={Math.PI / 1.9}
              minPolarAngle={0.1}
              target={[0, 1.0, 0]}
              touches={{ ONE: 0, TWO: 2 }}
            />
          </Canvas>
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center text-gray-400">
            <Box className="w-12 h-12 stroke-[1.5] mb-2 text-gray-400" />
            <p className="text-sm font-semibold">No spatial data analyzed yet</p>
          </div>
        )}
      </div>
    </div>
  );
}
