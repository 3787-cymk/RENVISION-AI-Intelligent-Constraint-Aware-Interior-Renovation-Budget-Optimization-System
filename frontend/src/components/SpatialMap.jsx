import React from 'react';
import { Bed, Armchair, Layout, Lightbulb, Grid, CheckCircle, Smartphone } from 'lucide-react';

export default function SpatialMap({ spatialMap = [], roomType = "Bedroom", roomDimensions = '' }) {
  // Parse room dimensions like "10ft x 12ft" so 2D and 3D views
  // use the same real room dimensions.
  const { roomWidthFt, roomDepthFt } = (() => {
    const raw = String(roomDimensions || '');
    const match = raw.match(/(\d+(?:\.\d+)?)\s*(?:ft|feet|')?\s*[x×]\s*(\d+(?:\.\d+)?)\s*(?:ft|feet|')?/i);
    if (match) {
      const a = parseFloat(match[1]);
      const b = parseFloat(match[2]);
      if (a > 2 && a < 60 && b > 2 && b < 60) {
        return { roomWidthFt: a, roomDepthFt: b };
      }
    }
    return { roomWidthFt: 12, roomDepthFt: 10 };  // sensible default, never 0
  })();
  // Styles based on object type
  const getObjectStyle = (type) => {
    const cleanType = (type || "").toLowerCase();
    switch (cleanType) {
      case 'bed':
        return 'bg-blue-500/10 border-blue-500 text-blue-700 dark:text-blue-300';
      case 'wardrobe':
      case 'cabinets':
        return 'bg-amber-500/10 border-amber-500 text-amber-700 dark:text-amber-300';
      case 'window':
        return 'bg-sky-400/10 border-sky-400 border-dashed text-sky-700 dark:text-sky-300';
      case 'light':
        return 'bg-yellow-500/10 border-yellow-500 text-yellow-700 dark:text-yellow-300';
      case 'table':
      case 'tv_console':
      case 'desk':
      case 'countertop':
        return 'bg-emerald-500/10 border-emerald-500 text-emerald-700 dark:text-emerald-300';
      case 'chair':
      case 'sofa':
        return 'bg-purple-500/10 border-purple-500 text-purple-700 dark:text-purple-300';
      default:
        return 'bg-zinc-500/10 border-zinc-400 text-zinc-700 dark:text-zinc-300';
    }
  };

  const getObjectIcon = (type) => {
    const cleanType = (type || "").toLowerCase();
    switch (cleanType) {
      case 'bed':
        return <Bed className="w-4 h-4" />;
      case 'chair':
      case 'sofa':
        return <Armchair className="w-4 h-4" />;
      case 'light':
        return <Lightbulb className="w-4 h-4" />;
      default:
        return <Layout className="w-4 h-4" />;
    }
  };

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="font-semibold text-gray-800 dark:text-zinc-100 flex items-center gap-2 text-sm sm:text-base">
            <Grid className="w-4 h-4 text-blue-500" />
            2D Spatial Room Map
          </h3>
          <p className="text-xs text-gray-500 dark:text-zinc-400">
            Detected furniture boundaries & layout positions
          </p>
        </div>
        <span className="text-[10px] sm:text-xs font-medium px-2 py-0.5 rounded bg-blue-50 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300">
          Rough Orthographic Plan
        </span>
      </div>

      <div className="relative flex-1 aspect-square sm:aspect-auto w-full bg-gray-50 dark:bg-zinc-950 border border-gray-100 dark:border-zinc-800 rounded-2xl overflow-hidden p-4 min-h-[300px]">
        {/* Grid pattern overlay */}
        <div className="absolute inset-0 bg-[linear-gradient(to_right,#80808012_1px,transparent_1px),linear-gradient(to_bottom,#80808012_1px,transparent_1px)] bg-[size:20px_20px]" />
        
        {/* Render Map boundary marker */}
        <div className="absolute bottom-2 right-2 text-[10px] text-gray-400 select-none">
          Scale Proportional
        </div>

        {spatialMap && spatialMap.length > 0 ? (
          spatialMap
            .filter(item => {
              const t = (item.type || item.name || '').toLowerCase().replace(/[^a-z0-9]+/g, '_');
              // Skip surfaces and architectural shells — only render furniture/fixtures
              if (t.includes('wall') && !t.includes('wardrobe') && !t.includes('shelf') && !t.includes('unit')) return false;
              if (t.includes('floor') && !t.includes('floor_lamp') && !t.includes('flooring_tile')) return false;
              if (t.includes('ceiling')) return false;
              if (t.includes('paint') || t.includes('finish') || t.includes('tile') || t.includes('wallpaper')) return false;
              // Skip oversized items that are room shells (w or h > 60% of room)
              if ((item.w || 0) > 65 && (item.h || 0) > 65) return false;
              return true;
            })
            .map((item, index) => {
            const styleClass = getObjectStyle(item.type);
            return (
              <div
                key={index}
                className={`absolute border rounded-lg flex flex-col items-center justify-center text-center p-1 transition-all hover:ring-2 hover:ring-offset-2 dark:hover:ring-offset-zinc-950 hover:ring-blue-400 select-none cursor-default shadow-sm ${styleClass}`}
                style={{
                  left: `${item.x}%`,
                  top: `${item.y}%`,
                  width: `${item.w}%`,
                  height: `${item.h}%`,
                }}
              >
                <div className="flex items-center gap-1">
                  {getObjectIcon(item.type)}
                </div>
                <span className="text-[9px] font-bold leading-tight mt-0.5 truncate max-w-full">
                  {item.name}
                </span>
               <span className="text-[8px] opacity-60 font-mono">
              {Math.round((item.w / 100) * roomWidthFt) || 1}'×{Math.round((item.h / 100) * roomDepthFt) || 1}'
              </span>
              </div>
            );
          })
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center text-gray-400">
            <Layout className="w-12 h-12 stroke-[1.5] mb-2 text-gray-300" />
            <p className="text-sm">No spatial data analyzed yet</p>
          </div>
        )}
      </div>
    </div>
  );
}
