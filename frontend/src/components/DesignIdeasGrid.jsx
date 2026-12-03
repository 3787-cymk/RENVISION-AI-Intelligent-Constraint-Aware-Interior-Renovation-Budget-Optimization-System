import React, { useState } from 'react';

export default function DesignIdeasGrid({
  originalImage,
  ideas = [],
  selectedIndex = 0,
  onSelect,
  generationError,
  onRetry,
  isRendering,
}) {
  // Tracks ideas whose image_url looked present but actually failed to load (empty/
  // corrupted data URL, deleted file, 404, etc.) -- without this, a broken-but-truthy
  // image_url just renders nothing, which against a dark background looks exactly like
  // a solid black box instead of a clear "this failed" message.
  const [failedLoads, setFailedLoads] = useState({});
  return (
    <div className="bg-white dark:bg-zinc-900 border border-gray-100 dark:border-zinc-800 rounded-3xl p-5 shadow-sm space-y-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="font-semibold text-gray-800 dark:text-zinc-100 text-sm">Renovation ideas</h3>
          <p className="text-[11px] text-gray-400 mt-0.5">
            All ideas are edits of the uploaded photo — same room, different interior design.
          </p>
        </div>
        <span className="shrink-0 text-[10px] font-bold uppercase tracking-wider px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300">
          Same room — renovated
        </span>
      </div>

      {generationError && (
        <div className="rounded-xl border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-950/30 p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <p className="text-xs text-rose-800 dark:text-rose-300">
            Renovation rendering failed. Your original room photo is still shown. {generationError}
          </p>
          <button
            onClick={onRetry}
            disabled={isRendering}
            className="shrink-0 px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 disabled:opacity-60 text-white text-xs font-bold"
          >
            {isRendering ? "Retrying..." : "Retry rendering"}
          </button>
        </div>
      )}

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <button
          type="button"
          onClick={() => onSelect(-1)}
          className={`text-left rounded-2xl overflow-hidden border transition-all ${
            selectedIndex === -1
              ? "border-blue-500 ring-2 ring-blue-500/30"
              : "border-gray-100 dark:border-zinc-800"
          }`}
        >
          <div className="aspect-[4/3] bg-gray-100 dark:bg-zinc-950">
            {originalImage && <img src={originalImage} alt="Original room" className="w-full h-full object-contain" />}
          </div>
          <div className="p-2">
            <p className="text-[10px] font-bold uppercase tracking-wider text-gray-400">Original room</p>
            <p className="text-xs font-semibold">Uploaded photo</p>
          </div>
        </button>

        {ideas.map((idea, idx) => (
          <button
            type="button"
            key={idea.id || idx}
            onClick={() => idea.image_url && onSelect(idx)}
            className={`text-left rounded-2xl overflow-hidden border transition-all ${
              selectedIndex === idx
                ? "border-blue-500 ring-2 ring-blue-500/30"
                : "border-gray-100 dark:border-zinc-800"
            }`}
          >
            <div className="aspect-[4/3] bg-gray-100 dark:bg-zinc-950 relative">
              {idea.image_url && !failedLoads[idea.id || idx] ? (
                <img
                  src={idea.image_url}
                  alt={idea.title || `Idea ${idx + 1}`}
                  className="w-full h-full object-contain"
                  onError={() => setFailedLoads(prev => ({ ...prev, [idea.id || idx]: true }))}
                />
              ) : (
                <div className="w-full h-full flex items-center justify-center text-[10px] text-rose-500 p-2 text-center">
                  Rendering failed
                </div>
              )}
            </div>
            <div className="p-2.5">
              <div className="flex items-center justify-between mb-1">
                <span className="text-[9px] font-extrabold uppercase tracking-wider px-1.5 py-0.5 rounded bg-emerald-100 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300">
                  Concept {idx + 1}
                </span>
                {idea.cost > 0 && (
                  <span className="text-[10px] font-mono font-bold text-gray-500">
                    ₹{idea.cost.toLocaleString()}
                  </span>
                )}
              </div>
              <p className="text-xs font-bold text-gray-900 dark:text-zinc-100 line-clamp-1">{idea.title || `Concept ${idx + 1}`}</p>
              <p className="text-[10px] text-gray-500 dark:text-zinc-400 line-clamp-1 mt-0.5">{idea.style_keywords || idea.direction}</p>
            </div>
          </button>
        ))}
      </div>
    </div>
  );
}
