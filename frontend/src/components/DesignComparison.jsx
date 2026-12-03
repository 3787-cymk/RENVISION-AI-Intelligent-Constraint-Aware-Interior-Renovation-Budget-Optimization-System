import React from 'react';
import { X, ArrowRight, TrendingUp, DollarSign, BarChart3, Package, Lightbulb, Image } from 'lucide-react';

export default function DesignComparison({
  comparisonData,
  onClose
}) {
  if (!comparisonData) return null;

  const { version_a, version_b, comparison } = comparisonData;

  return (
    <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div className="bg-white dark:bg-zinc-900 border border-gray-200 dark:border-zinc-800 rounded-3xl w-full max-w-5xl max-h-[90vh] overflow-y-auto shadow-2xl flex flex-col p-6 animate-in fade-in zoom-in-95 duration-200">
        
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-gray-100 dark:border-zinc-800 mb-6">
          <div>
            <h2 className="text-lg sm:text-xl font-black text-gray-900 dark:text-zinc-50 flex items-center gap-2">
              <BarChart3 className="w-5 h-5 text-blue-600" />
              Design Version Comparison
            </h2>
            <p className="text-xs text-gray-400">
              Analysing trade-offs between Version {version_a.number} and Version {version_b.number}
            </p>
          </div>
          <button 
            onClick={onClose}
            className="p-1.5 rounded-lg hover:bg-gray-100 dark:hover:bg-zinc-800 text-gray-400 hover:text-gray-600 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content Body */}
        <div className="space-y-6 flex-1">
          {/* Side by Side Images */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="relative rounded-2xl overflow-hidden border border-gray-100 dark:border-zinc-800 aspect-video bg-gray-50 dark:bg-zinc-950">
              <img 
                src={version_a.image_url}
                alt={`Version ${version_a.number}`}
                className="w-full h-full object-contain"
              />
              <div className="absolute top-3 left-3 bg-black/70 backdrop-blur-md text-white text-[10px] sm:text-xs px-2.5 py-1 rounded-full font-bold uppercase">
                Version {version_a.number}
              </div>
            </div>
            <div className="relative rounded-2xl overflow-hidden border border-gray-100 dark:border-zinc-800 aspect-video bg-gray-50 dark:bg-zinc-950">
              <img 
                src={version_b.image_url}
                alt={`Version ${version_b.number}`}
                className="w-full h-full object-contain"
              />
              <div className="absolute top-3 left-3 bg-blue-600/90 backdrop-blur-md text-white text-[10px] sm:text-xs px-2.5 py-1 rounded-full font-bold uppercase">
                Version {version_b.number}
              </div>
            </div>
          </div>

          {/* Metrics Grid */}
          <div className="overflow-x-auto border border-gray-100 dark:border-zinc-800 rounded-2xl">
            <table className="w-full text-left border-collapse text-xs sm:text-sm">
              <thead>
                <tr className="bg-gray-50 dark:bg-zinc-950 text-[10px] font-bold uppercase tracking-wider text-gray-500 border-b border-gray-100 dark:border-zinc-800">
                  <th className="p-4">Key Metrics</th>
                  <th className="p-4 text-center">Version {version_a.number}</th>
                  <th className="p-4 text-center">Version {version_b.number}</th>
                  <th className="p-4 text-center">Change Difference</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50 dark:divide-zinc-800 font-semibold text-gray-800 dark:text-zinc-200">
                {/* Cost */}
                <tr>
                  <td className="p-4 font-bold text-gray-700 dark:text-zinc-400">Total Renovation Cost</td>
                  <td className="p-4 text-center font-mono">₹{(version_a.cost ?? 0).toLocaleString()}</td>
                  <td className="p-4 text-center font-mono">₹{(version_b.cost ?? 0).toLocaleString()}</td>
                  <td className={`p-4 text-center font-mono font-bold ${
                    comparison.cost_difference > 0 ? 'text-red-500' : 'text-emerald-500'
                  }`}>
                    {comparison.cost_difference > 0 ? '+' : ''}₹{comparison.cost_difference.toLocaleString()}
                  </td>
                </tr>
                {/* Overall Score */}
                <tr>
                  <td className="p-4 font-bold text-gray-700 dark:text-zinc-400">Overall Renovation Score</td>
                  <td className="p-4 text-center font-mono">{version_a?.scores?.overall ?? 0}/10</td>
                  <td className="p-4 text-center font-mono">{version_b?.scores?.overall ?? 0}/10</td>
                  <td className={`p-4 text-center font-mono font-bold ${
                    ((version_b?.scores?.overall ?? 0) - (version_a?.scores?.overall ?? 0)) >= 0 ? 'text-emerald-500' : 'text-red-500'
                  }`}>
                    {((version_b?.scores?.overall ?? 0) - (version_a?.scores?.overall ?? 0)) >= 0 ? '+' : ''}
                    {((version_b?.scores?.overall ?? 0) - (version_a?.scores?.overall ?? 0)).toFixed(1)}
                  </td>
                </tr>
                {/* Aesthetics */}
                <tr>
                  <td className="p-4 font-bold text-gray-700 dark:text-zinc-400">Aesthetics Rating</td>
                  <td className="p-4 text-center font-mono">{version_a?.scores?.aesthetics ?? 0}/10</td>
                  <td className="p-4 text-center font-mono">{version_b?.scores?.aesthetics ?? 0}/10</td>
                  <td className={`p-4 text-center font-mono font-bold ${
                    ((version_b?.scores?.aesthetics ?? 0) - (version_a?.scores?.aesthetics ?? 0)) >= 0 ? 'text-emerald-500' : 'text-red-500'
                  }`}>
                    {((version_b?.scores?.aesthetics ?? 0) - (version_a?.scores?.aesthetics ?? 0)) >= 0 ? '+' : ''}
                    {((version_b?.scores?.aesthetics ?? 0) - (version_a?.scores?.aesthetics ?? 0)).toFixed(1)}
                  </td>
                </tr>
                {/* Functionality */}
                <tr>
                  <td className="p-4 font-bold text-gray-700 dark:text-zinc-400">Functionality Rating</td>
                  <td className="p-4 text-center font-mono">{version_a?.scores?.functionality ?? 0}/10</td>
                  <td className="p-4 text-center font-mono">{version_b?.scores?.functionality ?? 0}/10</td>
                  <td className={`p-4 text-center font-mono font-bold ${
                    ((version_b?.scores?.functionality ?? 0) - (version_a?.scores?.functionality ?? 0)) >= 0 ? 'text-emerald-500' : 'text-red-500'
                  }`}>
                    {((version_b?.scores?.functionality ?? 0) - (version_a?.scores?.functionality ?? 0)) >= 0 ? '+' : ''}
                    {((version_b?.scores?.functionality ?? 0) - (version_a?.scores?.functionality ?? 0)).toFixed(1)}
                  </td>
                </tr>
                {/* Storage */}
                <tr>
                  <td className="p-4 font-bold text-gray-700 dark:text-zinc-400">Storage Improvement</td>
                  <td className="p-4 text-center font-mono">{version_a?.scores?.storage_improvement ?? '0%'}</td>
                  <td className="p-4 text-center font-mono">{version_b?.scores?.storage_improvement ?? '0%'}</td>
                  <td className="p-4 text-center font-mono text-blue-500 font-bold">
                    {version_a?.scores?.storage_improvement ?? '0%'} → {version_b?.scores?.storage_improvement ?? '0%'}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          {/* Trade-off Explanations */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 bg-gray-50 dark:bg-zinc-950 p-5 rounded-2xl border border-gray-100 dark:border-zinc-800">
            {/* Left side: Cost Savings or investment details */}
            <div className="space-y-4">
              <h3 className="text-xs font-bold text-gray-500 uppercase tracking-wider">
                Renovation Decision Trade-offs
              </h3>
              <p className="text-xs sm:text-sm text-gray-600 dark:text-zinc-400 leading-relaxed font-semibold">
                {comparison.cost_difference < 0 ? (
                  <span className="text-emerald-600 dark:text-emerald-400">
                    By switching to Version {version_b.number}, you save ₹{Math.abs(comparison.cost_difference).toLocaleString()}.
                  </span>
                ) : (
                  <span className="text-blue-600 dark:text-blue-400">
                    Version {version_b.number} increases the investment by ₹{Math.abs(comparison.cost_difference).toLocaleString()} to unlock higher quality improvements.
                  </span>
                )}
                {" "}The overall score went from {version_a?.scores?.overall ?? 0}/10 to {version_b?.scores?.overall ?? 0}/10.
              </p>
              
              <div className="space-y-2 text-xs">
                {(comparison.downgraded_items || []).length > 0 && (
                  <div>
                    <span className="font-bold text-amber-500 uppercase tracking-wider text-[10px] block">Downgraded Quality</span>
                    <ul className="list-disc pl-4 text-gray-500 space-y-1">
                      {(comparison.downgraded_items || []).map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {(comparison.upgraded_items || []).length > 0 && (
                  <div>
                    <span className="font-bold text-blue-500 uppercase tracking-wider text-[10px] block">Upgraded Quality</span>
                    <ul className="list-disc pl-4 text-gray-500 space-y-1">
                      {(comparison.upgraded_items || []).map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>

            {/* Right side: Item breakdown changes */}
            <div className="space-y-4">
              <h3 className="text-xs font-bold text-gray-500 uppercase tracking-wider">
                Item Inventory Changes
              </h3>
              <div className="grid grid-cols-2 gap-4 text-xs">
                {/* Added */}
                <div>
                  <span className="font-bold text-green-500 uppercase tracking-wider text-[10px] block mb-1">Added Items</span>
                  {(comparison.added_items || []).length > 0 ? (
                    <ul className="space-y-1 font-medium text-gray-800 dark:text-zinc-200">
                      {(comparison.added_items || []).map(item => (
                        <li key={item} className="flex items-center gap-1">
                          <span className="w-1.5 h-1.5 rounded-full bg-green-500 flex-shrink-0" />
                          {item}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <span className="text-gray-400 italic">None</span>
                  )}
                </div>

                {/* Removed */}
                <div>
                  <span className="font-bold text-red-500 uppercase tracking-wider text-[10px] block mb-1">Removed Items</span>
                  {(comparison.removed_items || []).length > 0 ? (
                    <ul className="space-y-1 font-medium text-gray-500 line-through">
                      {(comparison.removed_items || []).map(item => (
                        <li key={item} className="flex items-center gap-1">
                          <span className="w-1.5 h-1.5 rounded-full bg-red-400 flex-shrink-0" />
                          {item}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <span className="text-gray-400 italic">None</span>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Footer Actions */}
        <div className="mt-6 pt-4 border-t border-gray-100 dark:border-zinc-800 flex justify-end">
          <button
            onClick={onClose}
            className="px-5 py-2.5 bg-zinc-900 hover:bg-zinc-800 dark:bg-zinc-100 dark:hover:bg-zinc-200 text-white dark:text-black font-bold rounded-xl text-xs sm:text-sm active:scale-95 transition-all shadow-md"
          >
            Close Comparison
          </button>
        </div>
      </div>
    </div>
  );
}
