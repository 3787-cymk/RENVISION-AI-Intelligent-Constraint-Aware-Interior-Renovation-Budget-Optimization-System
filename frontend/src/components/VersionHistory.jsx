import React from 'react';
import { History, Eye, CheckSquare, Square } from 'lucide-react';

export default function VersionHistory({
  versions = [],
  activeVersionNumber,
  selectedCompareVersions = [],
  onSelectVersion,
  onToggleCompareSelect,
  onTriggerCompare
}) {
  const uniqueVersions = React.useMemo(() => {
    const seen = new Set();
    return versions.filter(v => {
      const key = `${v.version_number}-${v.cost}`;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  }, [versions]);

  return (
    <div className="bg-white dark:bg-zinc-900 border border-gray-100 dark:border-zinc-800 rounded-2xl p-5 shadow-sm space-y-4">
      <div className="flex items-center justify-between pb-3 border-b border-gray-100 dark:border-zinc-800">
        <div className="flex items-center gap-2">
          <History className="w-5 h-5 text-blue-600 dark:text-blue-400" />
          <h3 className="font-semibold text-gray-800 dark:text-zinc-100 text-sm sm:text-base">
            Saved Designs
          </h3>
        </div>
        <span className="text-[10px] text-gray-400 font-mono">
          {uniqueVersions.length} {uniqueVersions.length === 1 ? 'design' : 'designs'}
        </span>
      </div>

      {uniqueVersions.length === 0 ? (
        <div className="text-center py-6 text-xs text-gray-400">
          No saved design versions yet. Render your room or select a concept to save it.
        </div>
      ) : (
        <div className="space-y-2">
          <div className="divide-y divide-gray-50 dark:divide-zinc-800 max-h-[220px] overflow-y-auto pr-1">
            {uniqueVersions.map((ver) => {
              const isActive = ver.version_number === activeVersionNumber;
              const isCompareSelected = selectedCompareVersions.includes(ver.version_number);
              
              return (
                <div 
                  key={ver.id}
                  className={`py-3 flex items-center justify-between hover:bg-gray-50 dark:hover:bg-zinc-950 transition-colors rounded-xl px-2.5 ${
                    isActive ? 'bg-blue-50/40 dark:bg-blue-900/10' : ''
                  }`}
                >
                  <div className="flex items-center gap-3">
                    {/* Compare Select Checkbox */}
                    <button
                      type="button"
                      onClick={() => onToggleCompareSelect(ver.version_number)}
                      className="text-gray-400 hover:text-blue-600 focus:outline-none"
                    >
                      {isCompareSelected ? (
                        <CheckSquare className="w-4 h-4 text-blue-600" />
                      ) : (
                        <Square className="w-4 h-4" />
                      )}
                    </button>

                    <div className="text-left">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-gray-800 dark:text-zinc-200">
                          Version {ver.version_number}
                        </span>
                        {isActive && (
                          <span className="px-1.5 py-0.2 text-[8px] bg-blue-100 text-blue-800 dark:bg-blue-900/50 dark:text-blue-300 font-bold rounded uppercase">
                            Active
                          </span>
                        )}
                      </div>
                      <div className="text-[10px] text-gray-400 font-mono mt-0.5">
                        ₹{ver.cost.toLocaleString()} • Score: {ver.scores?.overall}/10 • {ver.constraints?.style}
                      </div>
                    </div>
                  </div>

                  <button
                    onClick={() => onSelectVersion(ver)}
                    className="p-1 text-gray-400 hover:text-blue-600 hover:bg-gray-100 dark:hover:bg-zinc-800 rounded transition-colors"
                    title="View Design"
                  >
                    <Eye className="w-4 h-4" />
                  </button>
                </div>
              );
            })}
          </div>

          {/* Compare trigger button */}
          <div className="pt-2 border-t border-gray-100 dark:border-zinc-800">
            <button
              onClick={onTriggerCompare}
              disabled={selectedCompareVersions.length !== 2}
              className="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-gray-200 disabled:dark:bg-zinc-800 text-white disabled:text-gray-400 dark:disabled:text-zinc-500 py-2 rounded-xl text-xs font-bold transition-all shadow-sm"
            >
              Compare Selected (Choose 2)
            </button>
            <p className="text-[9px] text-gray-400 text-center mt-1">
              Select any two checkboxes above to check itemized trade-offs and side-by-side comparisons.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
