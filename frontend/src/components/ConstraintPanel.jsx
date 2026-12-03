import React from 'react';
import { Sliders, HelpCircle } from 'lucide-react';

const DESIGN_STYLES = [
  "Modern Minimal",
  "Scandinavian",
  "Luxury",
  "Contemporary",
  "Industrial",
  "Warm Minimal",
  "Traditional"
];

export default function ConstraintPanel({
  constraints,
  detectedObjects = [],
  actionableObjects = [],
  lockedObjects = [],
  onUpdateConstraints
}) {
  if (!constraints) return null;
  const { budget, style, priorities, keeps, changes, removes } = constraints;
  const adds = constraints.adds || [];
  // Items can be plain strings (typed into the manual "Add to this room" box) or
  // {name, estimated_cost} objects (proposed via AI chat) -- normalize once here so
  // every other place in this component can just use plain strings safely. Rendering
  // a raw object directly as JSX text is what caused the white-screen crash: React
  // throws "Objects are not valid as a React child" with no error boundary to catch it.
  const addNames = adds.map((a) => (typeof a === 'string' ? a : a?.name || '')).filter(Boolean);

  const handleBudgetChange = (value) => {
    onUpdateConstraints({
      ...constraints,
      budget: parseFloat(value) || 0
    });
  };

  const handleStyleChange = (e) => {
    onUpdateConstraints({
      ...constraints,
      style: e.target.value
    });
  };

  const handlePriorityChange = (key, value) => {
    onUpdateConstraints({
      ...constraints,
      priorities: {
        ...priorities,
        [key]: parseFloat(value)
      }
    });
  };

  const handleActionChange = (objectName, action) => {
    const objLower = objectName.toLowerCase();
    
    // Create new lists
    let newKeeps = [...keeps];
    let newChanges = [...changes];
    let newRemoves = [...removes];

    // Remove from all first
    newKeeps = newKeeps.filter(x => x !== objLower);
    newChanges = newChanges.filter(x => x !== objLower);
    newRemoves = newRemoves.filter(x => x !== objLower);

    // Add to correct one
    if (action === 'keep') newKeeps.push(objLower);
    if (action === 'change') newChanges.push(objLower);
    if (action === 'remove') newRemoves.push(objLower);

    onUpdateConstraints({
      ...constraints,
      keeps: newKeeps,
      changes: newChanges,
      removes: newRemoves
    });
  };

  const handleAddItem = (rawName) => {
    const name = (rawName || "").trim();
    if (!name) return;
    if (addNames.some((x) => x.toLowerCase() === name.toLowerCase())) return;
    onUpdateConstraints({
      ...constraints,
      adds: [...adds, name]
    });
  };

  const handleRemoveAdd = (name) => {
    onUpdateConstraints({
      ...constraints,
      adds: adds.filter((x) => (typeof x === 'string' ? x : x?.name) !== name)
    });
  };

  // Helper to find what action is set for an object
  const getObjectAction = (objectName) => {
    const objLower = objectName.toLowerCase();
    if (keeps.includes(objLower)) return 'keep';
    if (changes.includes(objLower)) return 'change';
    if (removes.includes(objLower)) return 'remove';
    return 'change'; // Default to change if not specified
  };

  return (
    <div className="bg-white dark:bg-zinc-900 border border-gray-100 dark:border-zinc-800 rounded-2xl p-5 shadow-sm space-y-6">
      <div className="flex items-center gap-2 pb-3 border-b border-gray-100 dark:border-zinc-800">
        <Sliders className="w-5 h-5 text-blue-600 dark:text-blue-400" />
        <h3 className="font-semibold text-gray-800 dark:text-zinc-100 text-sm sm:text-base">
          Renovation Constraints
        </h3>
      </div>

      {/* Budget Slider & Input */}
      <div>
        <div className="flex justify-between items-center mb-2">
          <label className="text-xs font-semibold text-gray-600 dark:text-zinc-400 uppercase tracking-wider">
            Total Budget (₹)
          </label>
          <input
            type="number"
            value={budget}
            onChange={(e) => handleBudgetChange(e.target.value)}
            className="w-24 text-right px-2 py-1 border border-gray-200 dark:border-zinc-700 rounded-md bg-gray-50 dark:bg-zinc-950 font-mono text-xs sm:text-sm text-gray-800 dark:text-zinc-100 font-bold focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
        </div>
        <div className="flex items-center gap-3">
          <input
            type="range"
            min="10000"
            max="150000"
            step="2500"
            value={budget}
            onChange={(e) => handleBudgetChange(e.target.value)}
            className="flex-1 accent-blue-600 h-1.5 bg-gray-200 dark:bg-zinc-800 rounded-lg cursor-pointer"
          />
          <span className="text-[10px] text-gray-400 font-medium">₹1.5L max</span>
        </div>
      </div>

      {/* Style Dropdown */}
      <div>
        <label className="block text-xs font-semibold text-gray-600 dark:text-zinc-400 uppercase tracking-wider mb-2">
          Design Aesthetic
        </label>
        <select
          value={style}
          onChange={handleStyleChange}
          className="w-full px-3 py-2 border border-gray-200 dark:border-zinc-700 rounded-lg bg-gray-50 dark:bg-zinc-950 text-gray-800 dark:text-zinc-100 text-xs sm:text-sm focus:outline-none focus:ring-1 focus:ring-blue-500 font-semibold"
        >
          {DESIGN_STYLES.map((styleName) => (
            <option key={styleName} value={styleName}>
              {styleName}
            </option>
          ))}
        </select>
      </div>

      {/* Priorities Slider */}
      <div>
        <label className="block text-xs font-semibold text-gray-600 dark:text-zinc-400 uppercase tracking-wider mb-3">
          Priorities Optimization
        </label>
        <div className="space-y-3">
          {Object.keys(priorities).map((pKey) => {
            // Capitalize key name for display
            const displayName = pKey.charAt(0).toUpperCase() + pKey.slice(1).replace('_', ' ');
            return (
              <div key={pKey} className="space-y-1">
                <div className="flex justify-between text-[11px] font-medium text-gray-500 dark:text-zinc-400">
                  <span>{displayName}</span>
                  <span className="font-mono text-blue-600 dark:text-blue-400">
                    {Math.round(priorities[pKey] * 100)}%
                  </span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="1.0"
                  step="0.05"
                  value={priorities[pKey]}
                  onChange={(e) => handlePriorityChange(pKey, e.target.value)}
                  className="w-full accent-gray-700 h-1 bg-gray-200 dark:bg-zinc-800 rounded-lg cursor-pointer"
                />
              </div>
            );
          })}
        </div>
      </div>

      {/* Kept/Changed/Removed objects */}
      <div>
        <label className="block text-xs font-semibold text-gray-600 dark:text-zinc-400 uppercase tracking-wider mb-2">
          Element Actions
        </label>
        <p className="text-[10px] text-gray-400 mb-3">
          KEEP leaves that object. CHANGE redesigns it in place. REMOVE deletes only that object. Architecture stays locked.
        </p>

        {/* Only show TRUE locked architecture — items where the vision model confirmed fixed=true
            AND the item is unmistakably a structural element (door, main window opening).
            Exclude anything with low confidence, or ambiguous items like "side window" / "opening". */}
        {(() => {
          const DEFINITE_ARCH = ['door', 'main window', 'entrance', 'arch', 'column'];
          const trulyLocked = (lockedObjects || []).filter(obj => {
            const name = (obj.name || obj.type || '').toLowerCase();
            // Must be definitively architectural — not just "window" (could be a panel/feature)
            return DEFINITE_ARCH.some(k => name.includes(k));
          });
          if (trulyLocked.length === 0) return null;
          return (
            <div className="mb-3 p-2.5 rounded-xl bg-gray-50 dark:bg-zinc-950 border border-gray-100 dark:border-zinc-800">
              <p className="text-[10px] font-bold uppercase tracking-wider text-gray-400 mb-1.5">Locked structure (architecture only)</p>
              <div className="flex flex-wrap gap-1.5">
                {trulyLocked.map((obj) => (
                  <span key={obj.id || obj.name} className="text-[10px] px-2 py-0.5 rounded-full bg-white dark:bg-zinc-800 border border-gray-200 dark:border-zinc-700">
                    {obj.name || obj.type}
                  </span>
                ))}
              </div>
            </div>
          );
        })()}

        <div className="max-h-[220px] overflow-y-auto border border-gray-100 dark:border-zinc-800 rounded-xl divide-y divide-gray-50 dark:divide-zinc-800">
          {(actionableObjects.length > 0 ? actionableObjects.map((o) => o.name) : detectedObjects).length > 0 ? (
            (actionableObjects.length > 0 ? actionableObjects : detectedObjects.map((name) => ({ name, slug: name.toLowerCase() }))).map((obj) => {
              const displayName = obj.name || obj;
              const actionKey = (obj.slug || displayName).toLowerCase();
              const currentAction = getObjectAction(actionKey) !== 'change'
                ? getObjectAction(actionKey)
                : getObjectAction(String(displayName).toLowerCase());
              
              return (
                <div key={obj.id || actionKey} className="p-3 flex items-center justify-between hover:bg-gray-50 dark:hover:bg-zinc-950 transition-colors">
                  <span className="text-xs font-semibold text-gray-700 dark:text-zinc-300">
                    {displayName}
                  </span>
                  
                  <div className="flex items-center gap-1.5 text-[10px] font-semibold">
                    <label className="flex items-center gap-1 cursor-pointer">
                      <input
                        type="radio"
                        name={`action-${actionKey}`}
                        value="keep"
                        checked={currentAction === 'keep'}
                        onChange={() => handleActionChange(actionKey, 'keep')}
                        className="accent-blue-600 w-3 h-3"
                      />
                      <span className={currentAction === 'keep' ? 'text-blue-600' : 'text-gray-400'}>Keep</span>
                    </label>

                    <label className="flex items-center gap-1 cursor-pointer">
                      <input
                        type="radio"
                        name={`action-${actionKey}`}
                        value="change"
                        checked={currentAction === 'change'}
                        onChange={() => handleActionChange(actionKey, 'change')}
                        className="accent-blue-600 w-3 h-3"
                      />
                      <span className={currentAction === 'change' ? 'text-green-600' : 'text-gray-400'}>Change</span>
                    </label>

                    <label className="flex items-center gap-1 cursor-pointer">
                      <input
                        type="radio"
                        name={`action-${actionKey}`}
                        value="remove"
                        checked={currentAction === 'remove'}
                        onChange={() => handleActionChange(actionKey, 'remove')}
                        className="accent-blue-600 w-3 h-3"
                      />
                      <span className={currentAction === 'remove' ? 'text-red-500' : 'text-gray-400'}>Remove</span>
                    </label>
                  </div>
                </div>
              );
            })
          ) : (
            <div className="p-3 text-center text-xs text-gray-400">
              No objects scanned. Run scanner first!
            </div>
          )}
        </div>

        <div className="mt-3 space-y-2">
          <p className="text-[10px] font-bold uppercase tracking-wider text-gray-400">Add to this room</p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const input = e.currentTarget.elements.namedItem("addItem");
              handleAddItem(input.value);
              input.value = "";
            }}
            className="flex gap-2"
          >
            <input
              name="addItem"
              placeholder="e.g. plant, floor lamp, rug"
              className="flex-1 px-3 py-2 border border-gray-200 dark:border-zinc-700 rounded-lg bg-gray-50 dark:bg-zinc-950 text-xs focus:outline-none focus:ring-1 focus:ring-blue-500"
            />
            <button type="submit" className="px-3 py-2 rounded-lg bg-blue-600 text-white text-xs font-bold">
              Add
            </button>
          </form>
          {addNames.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {addNames.map((item) => (
                <button
                  key={item}
                  type="button"
                  onClick={() => handleRemoveAdd(item)}
                  className="text-[10px] px-2 py-0.5 rounded-full bg-blue-50 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300"
                >
                  {item} ×
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
