import React from 'react';
import { HelpCircle, TrendingDown, TrendingUp, HelpCircle as HelpIcon, ArrowRight, Paintbrush } from 'lucide-react';

export default function WhatIfPanel({
  onSimulate,
  onRenderNewDesign,
  tradeoffs,
  newCost,
  newScores,
  isSimulating,
  isRendering,
  originalBudget
}) {
  return (
    <div className="bg-white dark:bg-zinc-900 border border-gray-100 dark:border-zinc-800 rounded-2xl p-5 shadow-sm space-y-5">
      <div className="flex items-center gap-2 pb-3 border-b border-gray-100 dark:border-zinc-800">
        <HelpIcon className="w-5 h-5 text-blue-600 dark:text-blue-400" />
        <h3 className="font-semibold text-gray-800 dark:text-zinc-100 text-sm sm:text-base">
          What-If Renovation Simulator
        </h3>
      </div>

      <div className="space-y-4">
        <p className="text-xs text-gray-500 dark:text-zinc-400 leading-relaxed">
          Tweak constraints in the control panel on the left (e.g. drop budget, toggle KEEP list) and click <strong>Simulate Change</strong> to run the decision engine and analyze budget trade-offs before generating a new image.
        </p>

        <button
          onClick={onSimulate}
          disabled={isSimulating}
          className="w-full bg-zinc-900 hover:bg-zinc-800 dark:bg-zinc-100 dark:hover:bg-zinc-200 text-white dark:text-black py-2.5 rounded-xl text-xs sm:text-sm font-bold shadow-md hover:shadow-lg active:scale-95 transition-all disabled:opacity-50"
        >
          {isSimulating ? "Recalculating Decision..." : "Simulate Change"}
        </button>
      </div>

      {/* Trade-off Cards */}
      {tradeoffs && (
        <div className="mt-4 border-t border-gray-100 dark:border-zinc-800 pt-4 space-y-4">
          <h4 className="text-xs font-bold text-gray-800 dark:text-zinc-300 uppercase tracking-wider">
            Simulation Results & Trade-Offs
          </h4>

          {/* Budget Saving / Cost Diff */}
          <div className={`p-4 rounded-xl flex items-center justify-between ${
            tradeoffs.saved_amount >= 0 
              ? 'bg-emerald-50 dark:bg-emerald-950/20 border border-emerald-100 dark:border-emerald-900/30' 
              : 'bg-rose-50 dark:bg-rose-950/20 border border-rose-100 dark:border-rose-900/30'
          }`}>
            <div className="flex items-center gap-2.5">
              {tradeoffs.saved_amount >= 0 ? (
                <div className="p-1.5 rounded-lg bg-emerald-100 dark:bg-emerald-900/40 text-emerald-600 dark:text-emerald-400">
                  <TrendingDown className="w-5 h-5" />
                </div>
              ) : (
                <div className="p-1.5 rounded-lg bg-rose-100 dark:bg-rose-900/40 text-rose-600 dark:text-rose-400">
                  <TrendingUp className="w-5 h-5" />
                </div>
              )}
              <div>
                <span className="text-[10px] text-gray-500 dark:text-zinc-400 block font-semibold">
                  {tradeoffs.saved_amount >= 0 ? 'Money saved' : 'Additional investment'}
                </span>
                <span className={`text-sm sm:text-base font-bold font-mono ${
                  tradeoffs.saved_amount >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-rose-700 dark:text-rose-400'
                }`}>
                  ₹{Math.abs(tradeoffs.saved_amount).toLocaleString()}
                </span>
              </div>
            </div>
            <div className="text-right text-xs text-gray-400 font-mono">
              <div>Previous: ₹{(tradeoffs.previous_cost || 0).toLocaleString()}</div>
              <div>New: ₹{newCost.toLocaleString()}</div>
            </div>
          </div>

          {tradeoffs.what_changed && tradeoffs.what_changed.length > 0 && (
            <div className="space-y-1">
              <span className="text-[10px] font-bold text-gray-500 uppercase tracking-wider block">What changed & why</span>
              <ul className="space-y-1.5">
                {tradeoffs.what_changed.map((change, idx) => (
                  <li key={idx} className="text-[11px] text-gray-600 dark:text-zinc-300">
                    <span className="font-bold uppercase text-[9px] text-blue-500 mr-1">{change.change}</span>
                    {change.old_name ? `${change.old_name} → ${change.new_name}` : change.item}
                    {change.reason ? ` — ${change.reason}` : ""}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Impact Score Changes */}
          {newScores && (
            <div className="grid grid-cols-2 gap-2 text-center">
              <div className="p-2 border border-gray-100 dark:border-zinc-800 rounded-lg bg-gray-50 dark:bg-zinc-950">
                <span className="text-[10px] text-gray-500 dark:text-zinc-400 block font-semibold uppercase">Impact Rating</span>
                <span className="text-sm sm:text-base font-extrabold text-gray-800 dark:text-zinc-200 font-mono">{newScores.overall}/10</span>
              </div>
              <div className="p-2 border border-gray-100 dark:border-zinc-800 rounded-lg bg-gray-50 dark:bg-zinc-950">
                <span className="text-[10px] text-gray-500 dark:text-zinc-400 block font-semibold uppercase">Storage Boost</span>
                <span className="text-sm sm:text-base font-extrabold text-blue-600 dark:text-blue-400 font-mono">{newScores.storage_improvement}</span>
              </div>
            </div>
          )}

          {/* Itemized Lists */}
          <div className="space-y-3.5 text-xs text-gray-600 dark:text-zinc-300">
            {/* Removed */}
            {tradeoffs.removed && tradeoffs.removed.length > 0 && (
              <div className="space-y-1">
                <span className="text-[10px] font-bold text-red-500 uppercase tracking-wider block">Removed Items</span>
                <ul className="list-disc pl-4 space-y-0.5 text-gray-500">
                  {tradeoffs.removed.map(item => (
                    <li key={item} className="line-through">{item}</li>
                  ))}
                </ul>
              </div>
            )}

            {/* Downgraded */}
            {tradeoffs.downgraded && tradeoffs.downgraded.length > 0 && (
              <div className="space-y-1">
                <span className="text-[10px] font-bold text-amber-500 uppercase tracking-wider block font-semibold">Downgraded Quality</span>
                <div className="space-y-1 pl-1">
                  {tradeoffs.downgraded.map((item, idx) => (
                    <div key={idx} className="flex items-center gap-1.5 text-gray-500">
                      <span className="line-through text-[10px]">{item.old_name}</span>
                      <ArrowRight className="w-3 h-3 text-gray-400" />
                      <span className="text-gray-800 dark:text-zinc-200 font-medium">{item.new_name}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Added */}
            {tradeoffs.added && tradeoffs.added.length > 0 && (
              <div className="space-y-1">
                <span className="text-[10px] font-bold text-green-500 uppercase tracking-wider block">Added Upgrade Items</span>
                <ul className="list-none pl-1 space-y-0.5 text-gray-800 dark:text-zinc-200">
                  {tradeoffs.added.map(item => (
                    <li key={item} className="flex items-center gap-1.5">
                      <span className="w-1.5 h-1.5 rounded-full bg-green-500" />
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Preserved */}
            {tradeoffs.preserved && tradeoffs.preserved.length > 0 && (
              <div className="space-y-1">
                <span className="text-[10px] font-bold text-gray-500 uppercase tracking-wider block">Preserved Elements</span>
                <div className="flex flex-wrap gap-1.5">
                  {tradeoffs.preserved.map(item => (
                    <span key={item} className="px-2 py-0.5 rounded bg-gray-100 dark:bg-zinc-800 text-[10px] font-medium text-gray-600 dark:text-zinc-400">
                      ✓ {item}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="border-t border-gray-100 dark:border-zinc-800 pt-4 mt-2">
            <button
              onClick={onRenderNewDesign}
              disabled={isRendering}
              className="w-full bg-blue-600 hover:bg-blue-700 text-white py-3 rounded-xl text-xs sm:text-sm font-bold flex items-center justify-center gap-2 shadow-md hover:shadow-lg active:scale-95 transition-all disabled:opacity-50"
            >
              <Paintbrush className="w-4 h-4" />
              {isRendering ? "Rendering Dream Design..." : "Render New Design"}
            </button>
            <p className="text-[9px] text-gray-400 text-center mt-2 leading-tight">
              Calls Hugging Face generative API to transform the space based on new decisions.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
