import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { 
  Sparkles, 
  Layout, 
  Layers, 
  Image as ImageIcon, 
  Sliders, 
  HelpCircle, 
  History, 
  ArrowRight, 
  Maximize2, 
  Check, 
  Plus, 
  Minus, 
  Upload, 
  Grid as GridIcon, 
  Flame, 
  Bot, 
  DollarSign, 
  TrendingUp, 
  ShieldAlert,
  Moon,
  Sun,
  Laptop,
  ChevronLeft
} from 'lucide-react';

import BeforeAfterSlider from './components/BeforeAfterSlider';
import SpatialMap from './components/SpatialMap';
import Room3DView from './components/Room3DView';
import ConstraintPanel from './components/ConstraintPanel';
import WhatIfPanel from './components/WhatIfPanel';
import RenovationChat from './components/RenovationChat';
import VersionHistory from './components/VersionHistory';
import DesignComparison from './components/DesignComparison';
import ImageUpload from './components/ImageUpload';
import DesignIdeasGrid from './components/DesignIdeasGrid';

const BACKEND_URL = "http://127.0.0.1:8000";

// --- CLIENT-SIDE LOCAL FALLBACK DATA (For Standalone Offline Mode) ---
const LOCAL_CATALOG = {
  bedroom: {
    bed: [
      { id: "bed_budget", name: "Basic Wooden Bed Frame", tier: "budget", cost: 8000, aesthetics: 4, storage: 3, functionality: 5, description: "Minimalist wooden bed frame, simple but sturdy." },
      { id: "bed_recommended", name: "Modular Queen Bed with Hydraulic Storage", tier: "recommended", cost: 18000, aesthetics: 7, storage: 8, functionality: 8, description: "Elegant Queen bed with under-bed hydraulic storage space." },
      { id: "bed_dream", name: "Premium Tufted King Bed with Smart USB & Drawers", tier: "dream", cost: 35000, aesthetics: 10, storage: 5, functionality: 9, description: "Luxury King bed with high upholstered headboard, built-in charging ports and storage drawers." }
    ],
    wardrobe: [
      { id: "ward_budget", name: "Standard 2-Door Metal Almirah", tier: "budget", cost: 7500, aesthetics: 3, storage: 5, functionality: 5, description: "Durable steel wardrobe with hanging rail and shelves." },
      { id: "ward_recommended", name: "3-Door Modular Wardrobe with Loft Storage", tier: "recommended", cost: 18000, aesthetics: 8, storage: 10, functionality: 9, description: "Custom modular sliding door wardrobe maximizing ceiling height storage." },
      { id: "ward_dream", name: "Luxury Walk-In Glass Wardrobe with LED Lighting", tier: "dream", cost: 45000, aesthetics: 10, storage: 9, functionality: 9, description: "Sophisticated walk-in layout with tinted glass doors and integrated motion-activated LEDs." }
    ],
    flooring: [
      { id: "floor_budget", name: "Self-Adhesive Vinyl Planks", tier: "budget", cost: 7000, aesthetics: 5, storage: 0, functionality: 6, description: "Waterproof vinyl tiles with a clean wood-grain texture." },
      { id: "floor_recommended", name: "German Laminated Wooden Flooring", tier: "recommended", cost: 16000, aesthetics: 8, storage: 0, functionality: 8, description: "Scratch-resistant layered wooden planks for warmth and comfort." },
      { id: "floor_dream", name: "Polished Italian Marble Tiles", tier: "dream", cost: 50000, aesthetics: 10, storage: 0, functionality: 7, description: "High-end natural marble slabs with seamless installation." }
    ],
    lighting: [
      { id: "light_budget", name: "Standard LED Ceiling Downlights", tier: "budget", cost: 2000, aesthetics: 4, storage: 0, functionality: 6, description: "Pack of 4 energy-efficient recessed ceiling LED lights." },
      { id: "light_recommended", name: "Layered Ambient LED Strips & Task Spotlights", tier: "recommended", cost: 5000, aesthetics: 8, storage: 0, functionality: 8, description: "Dimmable warm cove lighting paired with targeted reading spots." },
      { id: "light_dream", "name": "Smart RGB Track Lighting & Nordic Chandelier", "tier": "dream", "cost": 15000, "aesthetics": 10, "storage": 0, "functionality": 10, "description": "App-controlled track system with customizable scenes and a minimalist design chandelier." }
    ],
    paint: [
      { id: "paint_budget", name: "Standard Acrylic Emulsion Paint", tier: "budget", cost: 3000, aesthetics: 4, storage: 0, functionality: 5, description: "Eco-friendly, easy-to-clean wall paint in standard colors." },
      { id: "paint_recommended", name: "Premium Washable Paint + Textured Accent Wall", tier: "recommended", cost: 6000, aesthetics: 8, storage: 0, functionality: 6, description: "Premium matte paint with one accent wall featuring custom stencil/texture." },
      { id: "paint_dream", name: "Luxury Fluted Wooden Panel & Wallpaper Backdrop", tier: "dream", cost: 18000, aesthetics: 10, storage: 0, functionality: 5, description: "Full bed backdrop with charcoal fluted panels and high-end wallpaper." }
    ],
    chair: [
      { id: "chair_budget", name: "Simple Cushion Folding Chair", tier: "budget", cost: 1500, aesthetics: 3, storage: 0, functionality: 4, description: "Lightweight, space-saving folding chair." },
      { id: "chair_recommended", name: "Modern Bouclé Accent Vanity Chair", tier: "recommended", cost: 4500, aesthetics: 8, storage: 0, functionality: 6, description: "Trendy textured vanity chair, perfect for styling impact." },
      { id: "chair_dream", name: "Premium Ergonomic Recliner & Footrest", tier: "dream", cost: 14000, aesthetics: 7, storage: 0, functionality: 10, description: "Orthopedic mesh recliner with adjustable lumbar support." }
    ],
    desk: [
      { id: "desk_budget", name: "Compact Study Writing Table", tier: "budget", cost: 3000, aesthetics: 4, storage: 3, functionality: 5, description: "Sleek writing desk with a metal frame and laminated top." },
      { id: "desk_recommended", name: "Floating Desk with Built-in Drawer Unit", tier: "recommended", cost: 7500, aesthetics: 8, storage: 6, functionality: 8, description: "Space-saving wall-mounted floating desk." },
      { id: "desk_dream", name: "Smart Height-Adjustable Ergonomic Standing Desk", tier: "dream", cost: 19000, aesthetics: 8, storage: 4, functionality: 10, description: "Electric sit-to-stand desk with presets." }
    ],
    decor: [
      { id: "decor_budget", name: "Minimalist Round Wall Mirror", tier: "budget", cost: 1800, aesthetics: 5, storage: 0, functionality: 4, description: "Classic black-framed round mirror." },
      { id: "decor_recommended", name: "Full-Length Backlit LED Vanity Mirror", tier: "recommended", cost: 3500, aesthetics: 8, storage: 0, functionality: 7, description: "Smart sensor touch screen backlit mirror." },
      { id: "decor_dream", name: "Gallery Frame Set, Indoor Plants & Wool Rug", tier: "dream", cost: 8500, aesthetics: 10, storage: 0, functionality: 6, description: "Gallery set with wool rug." }
    ]
  },
  living: {
    sofa: [
      { id: "sofa_budget", name: "Standard Fabric 3-Seater Sofa", tier: "budget", cost: 12000, aesthetics: 5, storage: 2, functionality: 6 },
      { id: "sofa_recommended", name: "L-Shape Sectional Sofa with Storage Ottoman", tier: "recommended", cost: 28000, aesthetics: 8, storage: 6, functionality: 8 },
      { id: "sofa_dream", name: "Luxury Italian Leather Recliner Sofa (3+2)", tier: "dream", cost: 65000, aesthetics: 10, storage: 2, functionality: 10 }
    ],
    tv_console: [
      { id: "tv_budget", name: "Basic TV Stand Panel", tier: "budget", cost: 4000, aesthetics: 4, storage: 4, functionality: 5 },
      { id: "tv_recommended", name: "Floating TV Console with Louvered Doors", tier: "recommended", cost: 10000, aesthetics: 8, storage: 7, functionality: 8 },
      { id: "tv_dream", name: "Complete Wall Media Unit with Marble Backing & Storage", tier: "dream", cost: 28000, aesthetics: 10, storage: 9, functionality: 9 }
    ],
    flooring: [
      { id: "floor_budget", name: "Vitrified Tiles Overlay", tier: "budget", cost: 9000, aesthetics: 5, storage: 0, functionality: 7 },
      { id: "floor_recommended", name: "German Laminated Wooden Flooring", tier: "recommended", cost: 18000, aesthetics: 8, storage: 0, functionality: 8 },
      { id: "floor_dream", name: "Polished Italian Statuario Marble Flooring", tier: "dream", cost: 60000, aesthetics: 10, storage: 0, functionality: 8 }
    ],
    lighting: [
      { id: "light_budget", name: "Ceiling LED Fixtures", tier: "budget", cost: 3000, aesthetics: 4, storage: 0, functionality: 6 },
      { id: "light_recommended", name: "Warm Recessed Cove Lights & Accent Pendant", tier: "recommended", cost: 7550, aesthetics: 8, storage: 0, functionality: 8 },
      { id: "light_dream", name: "Modern Brass Chandelier & Smart Track System", tier: "dream", cost: 22000, aesthetics: 10, storage: 0, functionality: 10 }
    ],
    paint: [
      { id: "paint_budget", name: "Standard Emulsion Painting", tier: "budget", cost: 5000, aesthetics: 4, storage: 0, functionality: 5 },
      { id: "paint_recommended", name: "Premium Paint with Textured Feature Wall", tier: "recommended", cost: 11000, aesthetics: 8, storage: 0, functionality: 6 },
      { id: "paint_dream", name: "Luxury Fluted Panels, Veneer & Marble Wall Accents", tier: "dream", cost: 32000, aesthetics: 10, storage: 0, functionality: 6 }
    ],
    decor: [
      { id: "decor_budget", name: "Center Table & Basic Rug", tier: "budget", cost: 4500, aesthetics: 5, storage: 2, functionality: 5 },
      { id: "decor_recommended", name: "Marble Nested Coffee Tables, Wool Rug & Plants", tier: "recommended", cost: 12000, aesthetics: 8, storage: 2, functionality: 7 },
      { id: "decor_dream", name: "Designer Coffee Tables, Persian Silk Rug & Custom Wall Art", tier: "dream", cost: 30000, aesthetics: 10, storage: 3, functionality: 8 }
    ]
  }
};

const MOCK_BEDROOM_IMAGE = "https://images.unsplash.com/photo-1540518614846-7eded433c457?q=80&w=800&auto=format&fit=crop";
// The renovated "after" shown in the home-page preview slider so it visibly slides from the
// original room to a redesigned one (instead of old-vs-old). To use your own picture, drop it
// in frontend/public/ (e.g. demo-after.jpg) and set this to "/demo-after.jpg".
const MOCK_BEDROOM_AFTER = "/after-demo.jpeg";

const MOCK_BEDROOM_ANALYSIS = {
  room_type: "Bedroom",
  dimensions: "11 ft × 13 ft",
  current_style: "Traditional",
  storage_rating: "Low",
  lighting_rating: "Moderate",
  detected_objects: ["Bed", "Wardrobe", "Side Table", "Window", "Ceiling Light", "Chair", "Flooring"],
  confidence_scores: { room_type: 96, furniture: 93, style: 87, dimensions: 61 },
  spatial_map: [
    { name: "Window", x: 10, y: 8, w: 40, h: 6, type: "window" },
    { name: "Bed", x: 30, y: 30, w: 40, h: 45, type: "bed" },
    { name: "Wardrobe", x: 80, y: 20, w: 15, h: 50, type: "wardrobe" },
    { name: "Side Table", x: 18, y: 30, w: 10, h: 10, type: "table" },
    { name: "Chair", x: 12, y: 65, w: 12, h: 12, type: "chair" },
    { name: "Ceiling Light", x: 50, y: 50, w: 6, h: 6, type: "light" }
  ]
};

const MOCK_LIVING_ROOM_ANALYSIS = {
  room_type: "Living Room",
  dimensions: "14 ft × 16 ft",
  current_style: "Traditional",
  storage_rating: "Moderate",
  lighting_rating: "Moderate",
  detected_objects: ["Sofa", "TV Console", "Coffee Table", "Window", "Ceiling Light", "Flooring"],
  confidence_scores: { room_type: 95, furniture: 91, style: 85, dimensions: 58 },
  spatial_map: [
    { name: "Window", x: 40, y: 8, w: 30, h: 6, type: "window" },
    { name: "Sofa", x: 25, y: 60, w: 50, h: 20, type: "sofa" },
    { name: "Coffee Table", x: 35, y: 38, w: 30, h: 15, type: "table" },
    { name: "TV Console", x: 25, y: 10, w: 50, h: 10, type: "tv_console" },
    { name: "Ceiling Light", x: 50, y: 50, w: 6, h: 6, type: "light" }
  ]
};

// Demo Mode has no real AI behind it -- it never actually transforms your photo. Using
// genuinely unrelated stock photos for "before" vs "after" (as this used to) meant Demo
// Mode looked like it randomly swapped in a different room, which is exactly the "room
// identity" bug users kept reporting. Since Demo Mode is honestly just a UI walkthrough,
// reuse the SAME photo for every tier instead of pretending an unrelated stock photo is
// "the same room, renovated" -- budget/recommended/dream differ by cost and item list
// text only, not by a fake image swap.
const DEMO_RENDER_IMAGES = {
  bedroom: {
    "modern minimal": {
      recommended: MOCK_BEDROOM_AFTER,
      budget: MOCK_BEDROOM_AFTER,
      dream: MOCK_BEDROOM_AFTER,
    }
  },
  living: {
    "modern minimal": {
      recommended: MOCK_BEDROOM_AFTER,
      budget: MOCK_BEDROOM_AFTER,
      dream: MOCK_BEDROOM_AFTER,
    }
  }
};

const BASELINE_KEEPS = {
  bed: { name: "Existing Bed", cost: 0, aesthetics: 4, storage: 4, functionality: 5 },
  wardrobe: { name: "Existing Wardrobe", cost: 0, aesthetics: 4, storage: 5, functionality: 4 },
  flooring: { name: "Existing Flooring", cost: 0, aesthetics: 5, storage: 0, functionality: 6 },
  lighting: { name: "Existing Lighting", cost: 0, aesthetics: 4, storage: 0, functionality: 5 },
  paint: { name: "Existing Walls", cost: 0, aesthetics: 4, storage: 0, functionality: 5 },
  chair: { name: "Existing Chair", cost: 0, aesthetics: 3, storage: 0, functionality: 4 },
  desk: { name: "Existing Desk", cost: 0, aesthetics: 4, storage: 4, functionality: 5 },
  decor: { name: "Existing Decor", cost: 0, aesthetics: 3, storage: 0, functionality: 3 },
  sofa: { name: "Existing Sofa", cost: 0, aesthetics: 4, storage: 2, functionality: 5 },
  tv_console: { name: "Existing TV Stand", cost: 0, aesthetics: 4, storage: 4, functionality: 4 }
};

// JS implementation of weighted knapsack optimization
const ADD_ON_COST_KEYWORDS = [
  [["lamp", "light"], 2500],
  [["plant", "planter", "greenery"], 1200],
  [["rug", "carpet"], 4000],
  [["mirror"], 2200],
  [["art", "painting", "poster", "frame"], 1800],
  [["curtain", "blind", "drape"], 3500],
  [["shelf", "shelving", "bookcase"], 5500],
  [["cushion", "pillow", "throw"], 1000],
  [["clock"], 900],
  [["vase"], 700],
];
function estimateAddOnCost(name) {
  const nameL = name.toLowerCase();
  for (const [keywords, cost] of ADD_ON_COST_KEYWORDS) {
    if (keywords.some(k => nameL.includes(k))) return cost;
  }
  return 3000;
}

function localOptimize(roomType, budget, priorities, keeps, changes, removes, adds = []) {
  const cleanType = roomType.toLowerCase() === "living room" ? "living" : "bedroom";
  const catalog = LOCAL_CATALOG[cleanType] || LOCAL_CATALOG["bedroom"];
  const categories = Object.keys(catalog);

  // Reserve budget for freeform ADD items before optimizing the fixed categories,
  // same as the backend, so ADD is a real cost constraint in Demo Mode too.
  const addOnItems = [];
  let addOnTotal = 0;
  for (const addName of adds) {
    const trimmed = (addName || "").trim();
    if (!trimmed) continue;
    const cost = estimateAddOnCost(trimmed);
    addOnTotal += cost;
    addOnItems.push({
      id: `addon_${trimmed.replace(/\s+/g, "_")}`,
      name: trimmed.charAt(0).toUpperCase() + trimmed.slice(1),
      category: "add_on",
      tier: "add_on",
      cost,
      aesthetics: 6,
      storage: 0,
      functionality: 3,
      description: "Custom item you added.",
      priority_group: "YOUR ADDITIONS"
    });
  }
  const remainingBudget = Math.max(budget - addOnTotal, 0);

  // Weights
  const wAes = priorities.aesthetics || 0.5;
  const wStor = priorities.storage || 0.5;
  const wFunc = priorities.functionality || 0.5;
  const totalW = wAes + wStor + wFunc;
  const nwAes = totalW > 0 ? wAes / totalW : 0.33;
  const nwStor = totalW > 0 ? wStor / totalW : 0.33;
  const nwFunc = totalW > 0 ? wFunc / totalW : 0.33;

  const optionsPerCategory = {};
  for (const cat of categories) {
    if (removes.includes(cat)) {
      optionsPerCategory[cat] = [{
        id: `${cat}_removed`,
        name: "Removed / Empty",
        category: cat,
        tier: "none",
        cost: 0,
        aesthetics: 0,
        storage: 0,
        functionality: 0,
        description: "Removed from space."
      }];
    } else if (keeps.includes(cat)) {
      const base = BASELINE_KEEPS[cat] || { name: `Existing ${cat}`, cost: 0, aesthetics: 4, storage: 3, functionality: 4 };
      optionsPerCategory[cat] = [{
        id: `${cat}_kept`,
        name: base.name,
        category: cat,
        tier: "kept",
        cost: 0,
        aesthetics: base.aesthetics,
        storage: base.storage,
        functionality: base.functionality,
        description: "Kept original."
      }];
    } else {
      const catItems = catalog[cat] || [];
      const options = [];

      if (!changes.includes(cat)) {
        const base = BASELINE_KEEPS[cat] || { name: `Existing ${cat}`, cost: 0, aesthetics: 4, storage: 3, functionality: 4 };
        options.push({
          id: `${cat}_kept`,
          name: base.name,
          category: cat,
          tier: "kept",
          cost: 0,
          aesthetics: base.aesthetics,
          storage: base.storage,
          functionality: base.functionality,
          description: "Kept original."
        });
      }

      for (const item of catItems) {
        options.push({
          id: item.id,
          name: item.name,
          category: cat,
          tier: item.tier,
          cost: item.cost,
          aesthetics: item.aesthetics,
          storage: item.storage,
          functionality: item.functionality,
          description: item.description || ""
        });
      }
      optionsPerCategory[cat] = options;
    }
  }

  // Brute force check combinations
  let bestSelection = null;
  let bestScore = -1.0;
  let bestCost = 0;

  function search(idx, currentSelection, currentCost) {
    if (currentCost > remainingBudget) return;
    if (idx === categories.length) {
      const sumAes = currentSelection.reduce((s, i) => s + i.aesthetics, 0);
      const sumStor = currentSelection.reduce((s, i) => s + i.storage, 0);
      const sumFunc = currentSelection.reduce((s, i) => s + i.functionality, 0);

      const score = (nwAes * sumAes) + (nwStor * sumStor) + (nwFunc * sumFunc);
      if (score > bestScore) {
        bestScore = score;
        bestSelection = [...currentSelection];
        bestCost = currentCost;
      } else if (score === bestScore && currentCost < bestCost) {
        bestSelection = [...currentSelection];
        bestCost = currentCost;
      }
      return;
    }

    const cat = categories[idx];
    const opts = optionsPerCategory[cat] || [];
    for (const opt of opts) {
      currentSelection.push(opt);
      search(idx + 1, currentSelection, currentCost + opt.cost);
      currentSelection.pop();
    }
  }

  search(0, [], 0);

  // If budget too tight
  if (!bestSelection) {
    bestSelection = categories.map(cat => {
      const base = BASELINE_KEEPS[cat] || { name: `Existing ${cat}`, cost: 0, aesthetics: 4, storage: 3, functionality: 4 };
      return {
        id: `${cat}_kept`,
        name: base.name,
        category: cat,
        tier: "kept",
        cost: 0,
        aesthetics: base.aesthetics,
        storage: base.storage,
        functionality: base.functionality
      };
    });
    bestCost = 0;
    const sumAes = bestSelection.reduce((s, i) => s + i.aesthetics, 0);
    const sumStor = bestSelection.reduce((s, i) => s + i.storage, 0);
    const sumFunc = bestSelection.reduce((s, i) => s + i.functionality, 0);
    bestScore = (nwAes * sumAes) + (nwStor * sumStor) + (nwFunc * sumFunc);
  }

  // Round ratings out of 10
  const aesScore = parseFloat((bestSelection.reduce((s, i) => s + i.aesthetics, 0) / categories.length).toFixed(1));
  const funcScore = parseFloat((bestSelection.reduce((s, i) => s + i.functionality, 0) / categories.length).toFixed(1));
  
  const initialStorage = 4.0;
  const finalStorageRating = bestSelection.reduce((s, i) => s + i.storage, 0) / categories.length;
  let storagePct = Math.round(((finalStorageRating - initialStorage) / Math.max(initialStorage, 1)) * 100);
  if (storagePct < 0) storagePct = 0;
  if (storagePct > 100) storagePct = 100;

  const spentRatio = (bestCost + addOnTotal) / Math.max(budget, 1);
  const budgetEfficiency = parseFloat((10.0 - (spentRatio * 4.0)).toFixed(1));

  const overallScore = parseFloat(((aesScore * 0.4) + (funcScore * 0.4) + (budgetEfficiency * 0.2)).toFixed(1));

  const scores = {
    overall: overallScore,
    aesthetics: aesScore,
    functionality: funcScore,
    budget_efficiency: budgetEfficiency,
    storage_improvement: storagePct > 0 ? `+${storagePct}%` : "0%"
  };

  const planItems = bestSelection.map(item => {
    if (item.tier === "kept" || item.tier === "none") {
      return { ...item, priority_group: "PRESERVED" };
    }
    const scoreCostRatio = (item.aesthetics + item.functionality) / (item.cost / 1000);
    let group = "MUST HAVE";
    if (scoreCostRatio > 1.5 || item.tier === "budget") group = "MUST HAVE";
    else if (scoreCostRatio > 0.8 || item.tier === "recommended") group = "GOOD TO HAVE";
    else group = "OPTIONAL";

    return { ...item, priority_group: group };
  });

  planItems.push(...addOnItems);
  const totalCost = bestCost + addOnTotal;

  return { planItems, cost: totalCost, scores };
}

function localGenerateThreePlans(roomType, budget, priorities, keeps, changes, removes, adds = []) {
  const safePriorities = priorities || {};
  const safeKeeps = keeps || [];
  const safeChanges = changes || [];
  const safeRemoves = removes || [];
  const rec = localOptimize(roomType, budget, safePriorities, safeKeeps, safeChanges, safeRemoves, adds);
  const budgetLimit = Math.max(budget * 0.6, 15000.0);
  const bud = localOptimize(roomType, budgetLimit, safePriorities, safeKeeps, safeChanges, safeRemoves, adds);
  const dreamLimit = Math.max(budget * 3.0, 250000.0);
  const dreamPriorities = { ...safePriorities };
  Object.keys(dreamPriorities).forEach(k => {
    dreamPriorities[k] = Math.max(dreamPriorities[k], 0.8);
  });
  const drm = localOptimize(roomType, dreamLimit, dreamPriorities, safeKeeps, safeChanges, safeRemoves, adds);

  return {
    budget: { name: "Budget Plan", cost: bud.cost, scores: bud.scores, items: bud.planItems },
    recommended: { name: "Recommended Plan", cost: rec.cost, scores: rec.scores, items: rec.planItems },
    dream: { name: "Dream Plan", cost: drm.cost, scores: drm.scores, items: drm.planItems }
  };
}

export default function App() {
  const [themeMode, setThemeMode] = useState('dark');
  const [step, setStep] = useState('landing');
  // Real back/forward navigation between app screens (landing, create_project,
  // scanning, workspace). We deliberately do NOT restore step from history on
  // initial mount — a hard refresh always starts clean at 'landing', per request.
  // Only in-session browser back/forward (no reload) moves between steps, and
  // since React state stays intact during that, the previous screen's data is
  // still there when you go forward again.
  const isFirstRenderRef = useRef(true);
  useEffect(() => {
    if (isFirstRenderRef.current) {
      isFirstRenderRef.current = false;
      return;
    }
    window.history.pushState({ step }, '', `#${step}`);
  }, [step]);
  useEffect(() => {
    const onPopState = (e) => {
      setStep(e.state?.step || 'landing');
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  // A dedicated in-app Back button, separate from browser back/forward above --
  // not every environment shows browser navigation chrome (embedded previews,
  // minimal browser windows, etc.), so this guarantees "go to the previous
  // screen" always works from inside the product itself. We track our own stack
  // instead of calling window.history.back(), since that risks navigating away
  // from the app entirely if there's no prior entry to return to.
  const stepHistoryStackRef = useRef([]);
  const prevStepRef = useRef('landing');
  const [canGoBack, setCanGoBack] = useState(false);
  useEffect(() => {
    if (prevStepRef.current !== step) {
      stepHistoryStackRef.current.push(prevStepRef.current);
      prevStepRef.current = step;
      setCanGoBack(stepHistoryStackRef.current.length > 0);
    }
  }, [step]);
  const goBackOneStep = () => {
    const prev = stepHistoryStackRef.current.pop();
    if (prev) {
      prevStepRef.current = prev;
      setStep(prev);
      setCanGoBack(stepHistoryStackRef.current.length > 0);
    }
  };
  const [liveMode, setLiveMode] = useState(false); // Controls whether it hits FastAPI or runs entirely locally

  // Form inputs
  const [projectName, setProjectName] = useState("");
  const [roomType, setRoomType] = useState("Auto-detect");
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploadedImageSrc, setUploadedImageSrc] = useState(null);
  const [refBedWidth, setRefBedWidth] = useState("");

  // Loading logs
  const [scanningLogs, setScanningLogs] = useState([]);

  // Project state
  const [project, setProject] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [spatialViewMode, setSpatialViewMode] = useState('2d');
  const [constraints, setConstraints] = useState(null);
  const [activePlan, setActivePlan] = useState('recommended');
  const [plans, setPlans] = useState(null);
  
  // Versions
  const [versions, setVersions] = useState([]);
  const [activeVersionNumber, setActiveVersionNumber] = useState(0);

  // Simulation
  const [tradeoffs, setTradeoffs] = useState(null);
  const [simulatedPlan, setSimulatedPlan] = useState(null);
  const [simulatedCost, setSimulatedCost] = useState(0);
  const [simulatedScores, setSimulatedScores] = useState(null);

  // Chat
  const [chatMessages, setChatMessages] = useState([]);

  // Compare modal
  const [selectedCompareVersions, setSelectedCompareVersions] = useState([]);
  const [comparisonData, setComparisonData] = useState(null);

  // State loading
  const [isScanning, setIsScanning] = useState(false);
  const [isSimulating, setIsSimulating] = useState(false);
  const [isRendering, setIsRendering] = useState(false);
  const [isSendingChat, setIsSendingChat] = useState(false);
  const [designIdeas, setDesignIdeas] = useState([]);
  const [selectedIdeaIndex, setSelectedIdeaIndex] = useState(0);
  const [generationError, setGenerationError] = useState(null);

  // Check backend status on load
  const checkBackend = async () => {
    try {
      // 1.5s was too short -- a backend that's still warming up (first import of
      // torch/diffusers etc. can take a few seconds) would get incorrectly marked
      // "offline" and silently drop into fake-data Demo Mode with no clear signal
      // to the user about why.
      await axios.get(`${BACKEND_URL}/docs`, { timeout: 5000 });
      setLiveMode(true);
      console.log("Connected to FastAPI Backend! Running in LIVE MODE.");
    } catch (err) {
      setLiveMode(false);
      console.log("Backend offline or inaccessible. Running in Local Standalone Demo Mode.");
    }
  };
  useEffect(() => {
    checkBackend();
    // Previously this only ever checked ONCE, on initial page load. If the backend
    // came up slow, hiccuped, or restarted (uvicorn --reload restarts on every file
    // save) at any point afterward, the Live/Demo badge would silently keep showing
    // whatever it saw at page-load time, mismatched from reality -- exactly the "Live
    // Mode on landing page, Demo Mode once inside" symptom. Re-check periodically so
    // the badge (and the liveMode flag every API call branches on) stays accurate.
    const interval = setInterval(checkBackend, 8000);
    return () => clearInterval(interval);
  }, []);

  // Update theme class on HTML element
  useEffect(() => {
    const root = window.document.documentElement;
    if (themeMode === 'dark') {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
  }, [themeMode]);

  // Demo Trigger
  const handleTryDemo = async () => {
    setLiveMode(false); // Standalone offline mode for quick demo
    setProjectName("Demo Master Bedroom");
    setRoomType("Bedroom");
    setUploadedImageSrc(MOCK_BEDROOM_IMAGE);
    
    // Simulate scan
    setStep('scanning');
    setScanningLogs([]);
    const logs = [
      "Initialising neural network weights...",
      "Reading bedroom image dimensions and colors...",
      "Detecting foreground furniture objects...",
      "Identifying boundary contours (walls, ceiling, floor)...",
      "Computing depth maps and bounding proportions...",
      "Spatial reconstruction complete!"
    ];

    for (let i = 0; i < logs.length; i++) {
      await new Promise(resolve => setTimeout(resolve, 400));
      setScanningLogs(prev => [...prev, logs[i]]);
    }
    
    const demoProj = {
      id: "demo-project-123",
      name: "Demo Master Bedroom",
      room_type: "Bedroom",
      original_image_url: MOCK_BEDROOM_IMAGE
    };
    
    const demoConstraints = {
      budget: 50000.0,
      style: "Modern Minimal",
      priorities: { storage: 0.8, lighting: 0.5, aesthetics: 0.8, open_space: 0.5, luxury: 0.3, functionality: 0.7 },
      keeps: ["bed", "flooring"],
      changes: ["wardrobe", "lighting"],
      removes: [],
      adds: []
    };

    setProject(demoProj);
    setAnalysis(MOCK_BEDROOM_ANALYSIS);
    setConstraints(demoConstraints);

    // Initial plans
    const generatedPlans = localGenerateThreePlans(
      "Bedroom", 50000.0, demoConstraints.priorities, demoConstraints.keeps, demoConstraints.changes, demoConstraints.removes, demoConstraints.adds
    );
    setPlans(generatedPlans);

    // Initialize versions with Recommended Plan V1
    const v1 = {
      id: "v1-id",
      project_id: "demo-project-123",
      version_number: 1,
      cost: generatedPlans.recommended.cost,
      plan: generatedPlans.recommended.items,
      constraints: demoConstraints,
      scores: generatedPlans.recommended.scores,
      image_url: DEMO_RENDER_IMAGES.bedroom["modern minimal"].recommended,
      title: "Recommended demo look",
      created_at: new Date().toISOString()
    };
    
    setVersions([v1]);
    setDesignIdeas([
      { id: "d1", title: "Recommended demo look", image_url: DEMO_RENDER_IMAGES.bedroom["modern minimal"].recommended, version_number: 1 },
      { id: "d2", title: "Budget demo look", image_url: DEMO_RENDER_IMAGES.bedroom["modern minimal"].budget, version_number: 2 },
      { id: "d3", title: "Dream demo look", image_url: DEMO_RENDER_IMAGES.bedroom["modern minimal"].dream, version_number: 3 }
    ]);
    setSelectedIdeaIndex(0);
    setGenerationError(null);
    setActiveVersionNumber(1);
    setActivePlan('recommended');
    setStep('workspace');
  };

  // Run Real Scanner / Analyze
  const handleAnalyzeRoom = async (e) => {
    e.preventDefault();
    if (!uploadedImageSrc) {
      alert("Please upload a photo of your space!");
      return;
    }

    setStep('scanning');
    setScanningLogs(["Initialising connection to backend...", "Uploading room photo..."]);

    let projId = "";
    let analyzedData = null;
    let initialConstraints = null;

    try {
      if (liveMode) {
        // 1. Create project on backend
        const formData = new FormData();
        formData.append("name", projectName || "My Renovation");
        formData.append("room_type", roomType);
        formData.append("place_image", selectedFile);
        if (refBedWidth) {
          formData.append("reference_bed_width", refBedWidth);
        }

        setScanningLogs(prev => [...prev, "Uploading image to server database..."]);
        const projRes = await axios.post(`${BACKEND_URL}/api/projects`, formData, {
          headers: { 'Content-Type': 'multipart/form-data' }
        });
        projId = projRes.data.id;
        setProject(projRes.data);
        initialConstraints = projRes.data.default_constraints;

        // 2. Call analyze
        setScanningLogs(prev => [...prev, "Running AI vision analysis on your room..."]);
        const analyzeRes = await axios.post(`${BACKEND_URL}/api/projects/${projId}/analyze`);
        analyzedData = analyzeRes.data;
        setAnalysis(analyzedData);
        if (analyzedData.default_constraints) {
          initialConstraints = { ...initialConstraints, ...analyzedData.default_constraints, adds: analyzedData.default_constraints.adds || [] };
        }

        // 3. Get plans
        setScanningLogs(prev => [...prev, "Solving knapsack constraints for initial recommended design..."]);
        const plansRes = await axios.post(`${BACKEND_URL}/api/projects/${projId}/plan`, initialConstraints);
        setPlans(plansRes.data);
        // Sync 2D/3D layout from the plan response if available
        if (plansRes.data?.layout?.length > 0) {
          setAnalysis(prev => prev ? { ...prev, floor_map: plansRes.data.layout } : prev);
        }
        setConstraints({ ...initialConstraints, adds: initialConstraints.adds || [] });
        if (analyzedData?.room_type) {
          setRoomType(analyzedData.room_type);
        }

        setScanningLogs(prev => [...prev, "Editing your uploaded photo into 6–7 same-room renovation ideas..."]);
        try {
          const ideasRes = await axios.post(
            `${BACKEND_URL}/api/projects/${projId}/generate-ideas`,
            new URLSearchParams({
              plan_tier: 'recommended',
              constraints: JSON.stringify({
                budget: initialConstraints.budget,
                style: initialConstraints.style,
                priorities: initialConstraints.priorities || {},
                keeps: initialConstraints.keeps || [],
                changes: initialConstraints.changes || [],
                removes: initialConstraints.removes || [],
                adds: initialConstraints.adds || [],
                design_notes: initialConstraints.design_notes || '',
              })
            }),
            { timeout: 720000 }
          );
          const ideas = (ideasRes.data.ideas || []).filter(Boolean);
          setDesignIdeas(ideas);
          setGenerationError(ideasRes.data.generation_error || null);
          const withImages = ideas.filter(i => i.image_url);
          if (withImages.length > 0) {
            setVersions(withImages);
            setActiveVersionNumber(withImages[0].version_number || 1);
            setSelectedIdeaIndex(ideas.findIndex(i => i.image_url));
          } else {
            setVersions([]);
            setGenerationError(ideasRes.data.generation_error || "Renovation rendering failed.");
          }
        } catch (genErr) {
          setDesignIdeas([]);
          setVersions([]);
          setGenerationError(genErr.response?.data?.detail || genErr.message || "Renovation rendering failed.");
        }
        setActivePlan('recommended');
        setStep('workspace');

      } else {
        alert("Live backend is required to renovate your uploaded photo. Start the FastAPI server and confirm the header says Live Mode.");
        setStep('create_project');
        return;
      }
    } catch (err) {
      console.error(err);
      alert("AI Scan/Redesign failed: " + (err.response?.data?.detail || err.message));
      setStep('create_project');
    }
  };

  // Re-optimize constraints
   const constraintsDebounceRef = useRef(null);

  const handleUpdateConstraints = (newConstraints) => {
    if (!newConstraints || typeof newConstraints !== 'object') return;
    const base = constraints || {};
    // Build safe merged object — never spread duplicates, always explicit
    const safe = {
      budget: newConstraints.budget ?? base.budget ?? 50000,
      style: newConstraints.style ?? base.style ?? 'Modern Minimal',
      priorities: Object.assign({}, base.priorities || {}, newConstraints.priorities || {}),
      keeps: Array.isArray(newConstraints.keeps) ? newConstraints.keeps : (base.keeps || []),
      changes: Array.isArray(newConstraints.changes) ? newConstraints.changes : (base.changes || []),
      removes: Array.isArray(newConstraints.removes) ? newConstraints.removes : (base.removes || []),
      adds: Array.isArray(newConstraints.adds) ? newConstraints.adds : (base.adds || []),
      design_notes: newConstraints.design_notes ?? base.design_notes ?? '',
    };
    setConstraints(safe);

    // The actual network call is debounced. A slider's onChange fires on EVERY
    // intermediate value during a drag, not just on release -- without this, a
    // single one-second drag fired 20-30 individual POST /plan calls. That was
    // the real cause of Version History showing many near-identical entries,
    // and of general slowness whenever a constraint was adjusted.
    if (constraintsDebounceRef.current) {
      clearTimeout(constraintsDebounceRef.current);
    }
    constraintsDebounceRef.current = setTimeout(async () => {      try {
        if (liveMode && project?.id) {
          const plansRes = await axios.post(`${BACKEND_URL}/api/projects/${project.id}/plan`, safe);
          setPlans(plansRes.data);
          // If the plan response includes a layout (updated spatial map after removes/adds),
          // update the analysis floor map so 2D/3D stay in sync with the plan.
          if (plansRes.data?.layout?.length > 0) {
            setAnalysis(prev => prev ? { ...prev, floor_map: plansRes.data.layout } : prev);
          }
        } else {
          const generatedPlans = localGenerateThreePlans(
            project?.room_type || 'Bedroom',
            safe.budget,
            safe.priorities,
            safe.keeps,
            safe.changes,
            safe.removes,
            safe.adds
          );
          setPlans(generatedPlans);
        }
      } catch (err) {
        console.error("Error updating constraints:", err);
      }
    }, 1200);
  };

  // Handle Plan selection (Budget, Recommended, Dream)
  const handleSelectPlan = async (tierName) => {
    setActivePlan(tierName);
    const selectedPlanData = plans[tierName];
    if (!selectedPlanData) return;

    // Check if we already have a saved version matching this cost/plan to avoid duplicating
    // Otherwise, we let them view it, and they can click "Render New Design" if they want an actual visualization!
  };

  // What-If Simulation
  const handleSimulateWhatIf = async () => {
    setIsSimulating(true);
    try {
      if (liveMode && project?.id) {
        const res = await axios.post(`${BACKEND_URL}/api/projects/${project.id}/what-if`, constraints);
        // Previously this explicitly overwrote the correct previous_cost (already present
        // inside res.data.tradeoffs after the backend fix) with res.data.previous_cost,
        // which doesn't exist at that top level -- so it was always undefined, silently
        // reverting to "Previous: ₹0" regardless of the real baseline cost.
        setTradeoffs(res.data.tradeoffs);
        setSimulatedPlan(res.data.new_plan);
        setSimulatedCost(res.data.new_cost);
        setSimulatedScores(res.data.new_scores);
      } else {
        // Local What-If solver
        await new Promise(resolve => setTimeout(resolve, 800));
        
        // Find baseline
        const baseline = versions[versions.length - 1];
        const oldCost = baseline.cost;
        const oldPlan = baseline.plan || [];

        const newOpt = localOptimize(
          project.room_type,
          constraints.budget || 50000,
          constraints.priorities || {},
          constraints.keeps || [],
          constraints.changes || [],
          constraints.removes || []
        );

        const oldItemIds = new Set((oldPlan).filter(i => i.tier !== "kept" && i.tier !== "none").map(i => i.id));
        const newItemIds = new Set(newOpt.planItems.filter(i => i.tier !== "kept" && i.tier !== "none").map(i => i.id));

        const added = newOpt.planItems.filter(i => newItemIds.has(i.id) && !oldItemIds.has(i.id));
        const removed = oldPlan.filter(i => oldItemIds.has(i.id) && !newItemIds.has(i.id));

        const downgraded = [];
        const preserved = [];

        const oldItemsByCat = {};
        oldPlan.forEach(i => { oldItemsByCat[i.category] = i; });
        const tierValues = { none: 0, kept: 1, budget: 2, recommended: 3, dream: 4 };

        newOpt.planItems.forEach(newItem => {
          const cat = newItem.category;
          if (oldItemsByCat[cat]) {
            const oldItem = oldItemsByCat[cat];
            if (newItem.id === oldItem.id) {
              preserved.push(newItem);
            } else {
              const valNew = tierValues[newItem.tier] || 0;
              const valOld = tierValues[oldItem.tier] || 0;
              if (valNew < valOld && valOld > 1) {
                downgraded.push({
                  category: cat,
                  old_name: oldItem.name,
                  new_name: newItem.name,
                  old_cost: oldItem.cost,
                  new_cost: newItem.cost
                });
              }
            }
          }
        });

        const tradeoffsData = {
          saved_amount: oldCost - newOpt.cost,
          removed: removed.map(i => i.name),
          added: added.map(i => i.name),
          downgraded: downgraded,
          preserved: preserved.map(i => i.name)
        };

        setTradeoffs(tradeoffsData);
        setSimulatedPlan(newOpt.planItems);
        setSimulatedCost(newOpt.cost);
        setSimulatedScores(newOpt.scores);
      }
    } catch (err) {
      console.error(err);
      // A blind "Simulation failed." with no detail made every real backend error
      // (a 500 from a genuine bug, a network drop, anything) look identical and
      // undiagnosable. Show the actual reason so this is fixable next time.
      alert("Simulation failed: " + (err.response?.data?.detail || err.message || "unknown error"));
    } finally {
      setIsSimulating(false);
    }
  };

  // Generate / Render New Design Version
  const handleRenderNewDesign = async (overrideConstraints = null) => {
    setIsRendering(true);
    const base = constraints || { budget: 50000, style: 'Modern Minimal', priorities: {}, keeps: [], changes: [], removes: [], adds: [] };
    const ov = (overrideConstraints && typeof overrideConstraints === 'object' && !overrideConstraints.nativeEvent) ? overrideConstraints : null;
    const activeConstraintsToUse = ov ? {
      budget: ov.budget ?? base.budget,
      style: ov.style ?? base.style,
      priorities: Object.assign({}, base.priorities || {}, ov.priorities || {}),
      keeps: Array.isArray(ov.keeps) ? ov.keeps : base.keeps,
      changes: Array.isArray(ov.changes) ? ov.changes : base.changes,
      removes: Array.isArray(ov.removes) ? ov.removes : base.removes,
      adds: Array.isArray(ov.adds) ? ov.adds : base.adds,
      design_notes: ov.design_notes ?? base.design_notes ?? '',
    } : base;
    if (ov) setConstraints(activeConstraintsToUse);
    
    try {
      if (liveMode && project?.id) {
        const res = await axios.post(
          `${BACKEND_URL}/api/projects/${project.id}/generate-ideas`,
          new URLSearchParams({
            plan_tier: activePlan,
            force_ai: 'true',
            constraints: JSON.stringify({
              budget: activeConstraintsToUse.budget,
              style: activeConstraintsToUse.style,
              priorities: activeConstraintsToUse.priorities || {},
              keeps: activeConstraintsToUse.keeps || [],
              changes: activeConstraintsToUse.changes || [],
              removes: activeConstraintsToUse.removes || [],
              adds: activeConstraintsToUse.adds || [],
              design_notes: activeConstraintsToUse.design_notes || '',
            })
          }),
          { timeout: 720000 }
        );
        const ideas = (res.data.ideas || []).filter(Boolean);
        setDesignIdeas(ideas);
        setGenerationError(res.data.generation_error || null);
        const withImages = ideas.filter(i => i.image_url);
        if (withImages.length === 0) {
          setGenerationError(res.data.generation_error || "Renovation rendering failed. Original room kept.");
        } else {
          setVersions(prev => {
            const existing = prev.filter(v => !ideas.some(i => i.version_number === v.version_number));
            return [...existing, ...withImages];
          });
          setActiveVersionNumber(withImages[0].version_number || versions.length + 1);
          setSelectedIdeaIndex(ideas.findIndex(i => i.image_url));
        }
        setTradeoffs(null);
        setSimulatedPlan(null);
      } else if (project?.id === "demo-project-123") {
        await new Promise(resolve => setTimeout(resolve, 800));
        const planCost = simulatedPlan ? simulatedCost : plans[activePlan].cost;
        const planItems = simulatedPlan ? simulatedPlan : plans[activePlan].items;
        const planScores = simulatedPlan ? simulatedScores : plans[activePlan].scores;
        const selectedUrl = DEMO_RENDER_IMAGES.bedroom["modern minimal"][activePlan] || MOCK_BEDROOM_IMAGE;
        const newVer = {
          id: "local-version-id-" + (versions.length + 1),
          project_id: project.id,
          version_number: versions.length + 1,
          cost: planCost,
          plan: planItems,
          constraints: { ...constraints },
          scores: planScores,
          image_url: selectedUrl,
          created_at: new Date().toISOString()
        };
        setVersions(prev => [...prev, newVer]);
        setActiveVersionNumber(newVer.version_number);
        setTradeoffs(null);
        setSimulatedPlan(null);
      } else {
        setGenerationError("Live backend is required to edit your uploaded room photo.");
      }
    } catch (err) {
      console.error(err);
      setGenerationError(err.response?.data?.detail || err.message || "Rendering failed.");
      // Don't alert() — just show the error in the UI, never crash the page
    } finally {
      setIsRendering(false);
    }
  };

  // AI Renovation Chat
  const handleSendMessage = async (msgText) => {
    if (!msgText.trim()) return;

    const userMsg = { sender: 'user', text: msgText };
    setChatMessages(prev => [...prev, userMsg]);
    setIsSendingChat(true);

    try {
      if (liveMode && project?.id) {
        const formData = new FormData();
        formData.append("message", msgText);
        formData.append("current_constraints", JSON.stringify(constraints));
        // Give the copilot the concept the user is currently looking at, so answers are
        // specific to this room + selected design rather than generic.
        const currentIdea = Array.isArray(designIdeas) ? designIdeas[selectedIdeaIndex] : null;
        if (currentIdea) {
          formData.append("selected_idea", JSON.stringify({
            title: currentIdea.title,
            direction: currentIdea.direction,
            style_keywords: currentIdea.style_keywords,
          }));
        }

        const res = await axios.post(`${BACKEND_URL}/api/projects/${project.id}/chat`, formData);
        
        const copilotMsg = {
          sender: 'assistant',
          text: res.data.response_text,
          proposal: res.data.updated_constraints
        };
        setChatMessages(prev => [...prev, copilotMsg]);
      } else {
        // Rule based local chat response
        await new Promise(resolve => setTimeout(resolve, 1000));
        
        // Match cheap request
        if (msgText.toLowerCase().includes("cheap") || msgText.toLowerCase().includes("less") || msgText.toLowerCase().includes("reduce")) {
          const cheaperConstraints = {
            ...constraints,
            budget: 35000.0,
            priorities: { ...constraints.priorities, storage: 1.0, aesthetics: 0.6 }
          };
          
          const copilotMsg = {
            sender: 'assistant',
            text: "I've resolved your intent. I will reduce the renovation budget to ₹35,000. To achieve this cost drop, I propose removing the textured Accent Wall paint and downgrading to Standard LED spot lights, while keeping your sliding wardrobe storage fully optimized.",
            proposal: cheaperConstraints
          };
          setChatMessages(prev => [...prev, copilotMsg]);
        } 
        // Match luxury request
        else if (msgText.toLowerCase().includes("luxury") || msgText.toLowerCase().includes("premium")) {
          const luxuryConstraints = {
            ...constraints,
            style: "Luxury",
            budget: 90000.0,
            priorities: { ...constraints.priorities, luxury: 1.0, aesthetics: 0.9 }
          };
          const copilotMsg = {
            sender: 'assistant',
            text: "Resolved intent: Upgrade style to Luxury and raise aesthetic weight. I've adjusted your target budget to ₹90,000 to unlock high-end marble tiles, customized fluted walnut wall backdrops, and dimmable track lighting structures.",
            proposal: luxuryConstraints
          };
          setChatMessages(prev => [...prev, copilotMsg]);
        } else {
          const copilotMsg = {
            sender: 'assistant',
            text: "I understood your request. To apply custom parameters, please use the manual slider controls in the constraints configuration board.",
            proposal: null
          };
          setChatMessages(prev => [...prev, copilotMsg]);
        }
      }
    } catch (err) {
      console.error(err);
      const errorMsg = { sender: 'assistant', text: "Sorry, I had trouble parsing that instruction. Please try again." };
      setChatMessages(prev => [...prev, errorMsg]);
    } finally {
      setIsSendingChat(false);
    }
  };

  const handleApplyChatChanges = (proposedConstraints) => {
    if (!proposedConstraints || typeof proposedConstraints !== 'object') return;
    handleUpdateConstraints(proposedConstraints);
  };

  // Toggle versions comparison checkbox selection
  const handleToggleCompareSelect = (verNo) => {
    setSelectedCompareVersions(prev => {
      if (prev.includes(verNo)) {
        return prev.filter(x => x !== verNo);
      }
      if (prev.length >= 2) {
        // Cap at 2
        return [prev[1], verNo];
      }
      return [...prev, verNo];
    });
  };

  // Compare versions
  const handleTriggerCompare = async () => {
    if (selectedCompareVersions.length !== 2) return;
    
    const [vA, vB] = selectedCompareVersions;
    
    try {
      if (liveMode && project?.id) {
        const formData = new FormData();
        formData.append("version_a", vA.toString());
        formData.append("version_b", vB.toString());
        const res = await axios.post(`${BACKEND_URL}/api/projects/${project.id}/compare`, formData);
        setComparisonData(res.data);
      } else {
        // Compute local comparison report
        const verObjA = versions.find(v => v.version_number === vA);
        const verObjB = versions.find(v => v.version_number === vB);
        if (!verObjA || !verObjB) return;

        const costDiff = verObjB.cost - verObjA.cost;
        
        const planAIds = new Set((verObjA.plan || []).filter(i => i.tier !== "kept" && i.tier !== "none").map(i => i.id));
        const planBIds = new Set((verObjB.plan || []).filter(i => i.tier !== "kept" && i.tier !== "none").map(i => i.id));
        
        const added = (verObjB.plan || []).filter(i => planBIds.has(i.id) && !planAIds.has(i.id)).map(i => i.name);
        const removed = (verObjA.plan || []).filter(i => planAIds.has(i.id) && !planBIds.has(i.id)).map(i => i.name);

        const downgraded = [];
        const upgraded = [];
        
        const itemAByCat = {};
        (verObjA.plan || []).forEach(i => { itemAByCat[i.category] = i; });
        const tierValues = { none: 0, kept: 1, budget: 2, recommended: 3, dream: 4 };

        (verObjB.plan || []).forEach(itemB => {
          const cat = itemB.category;
          if (itemAByCat[cat]) {
            const itemA = itemAByCat[cat];
            const valA = tierValues[itemA.tier] || 0;
            const valB = tierValues[itemB.tier] || 0;
            if (valB < valA && valA > 1) {
              downgraded.push(`${cat.toUpperCase()}: ${itemA.name} → ${itemB.name}`);
            } else if (valB > valA && valB > 1) {
              upgraded.push(`${cat.toUpperCase()}: ${itemA.name} → ${itemB.name}`);
            }
          }
        });

        const comparisonReport = {
          version_a: {
            number: vA,
            cost: verObjA.cost,
            scores: verObjA.scores,
            image_url: verObjA.image_url
          },
          version_b: {
            number: vB,
            cost: verObjB.cost,
            scores: verObjB.scores,
            image_url: verObjB.image_url
          },
          comparison: {
            cost_difference: costDiff,
            added_items: added,
            removed_items: removed,
            downgraded_items: downgraded,
            upgraded_items: upgraded
          }
        };

        setComparisonData(comparisonReport);
      }
    } catch (err) {
      console.error(err);
      alert("Comparison failed.");
    }
  };

  // active image to display on right side of visual slider
  const getActiveRenderImage = () => {
    if (selectedIdeaIndex >= 0 && designIdeas[selectedIdeaIndex]?.image_url) {
      return designIdeas[selectedIdeaIndex].image_url;
    }
    const activeVerObj = versions.find(v => v.version_number === activeVersionNumber);
    return activeVerObj?.image_url || project?.original_image_url || uploadedImageSrc;
  };

  // Whether the currently-shown picture still matches the current sliders / Element
  // Actions, or whether the user has changed something since the last render and the
  // "Renovated Space" image on screen is now stale (this is what made changes feel like
  // they "weren't doing anything" -- the picture never updated until Render was pressed).
  const isRenderStale = () => {
  const activeVerObj = versions.find(v => v.version_number === activeVersionNumber);
  if (!activeVerObj) return versions.length === 0; // nothing rendered yet at all
  // Only compare the fields the user actually controls. The backend attaches
  // extra per-idea bookkeeping (idea_specific_changes, idea_direction) onto
  // each saved version's constraints, so a full-object comparison never
  // matched even right after a fresh render -- the banner was stuck "stale"
  // permanently, not actually detecting real changes.
  const relevantKeys = ["budget", "style", "priorities", "keeps", "changes", "removes", "adds"];
  const pick = (obj) => {
    const out = {};
    relevantKeys.forEach(k => { out[k] = obj?.[k]; });
    return out;
  };
  return JSON.stringify(pick(activeVerObj.constraints)) !== JSON.stringify(pick(constraints));
};

  return (
    <div className="min-h-screen flex flex-col font-sans transition-colors duration-250 bg-gray-50 dark:bg-zinc-950 text-gray-900 dark:text-zinc-100">
      
      {/* --- NAVBAR --- */}
      <header className="border-b border-gray-200 dark:border-zinc-800 bg-white/70 dark:bg-zinc-900/60 backdrop-blur-md sticky top-0 z-40 transition-colors">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            {canGoBack && (
              <button
                type="button"
                onClick={goBackOneStep}
                title="Back"
                className="flex items-center justify-center w-9 h-9 rounded-xl border border-gray-200 dark:border-zinc-800 text-gray-500 dark:text-zinc-400 hover:bg-gray-100 dark:hover:bg-zinc-800 transition"
              >
                <ChevronLeft className="w-5 h-5" />
              </button>
            )}
            <div className="flex items-center gap-2.5 cursor-pointer" onClick={() => setStep('landing')}>
            <div className="w-9 h-9 rounded-xl bg-blue-600 flex items-center justify-center text-white shadow-md shadow-blue-500/20">
              <Sparkles className="w-5 h-5 fill-current" />
            </div>
            <div>
              <span className="font-black text-base sm:text-lg tracking-tight uppercase bg-clip-text text-transparent bg-gradient-to-r from-blue-600 to-indigo-500 dark:from-blue-400 dark:to-indigo-300">
                Renvision AI
              </span>
              <span className="text-[9px] block text-gray-400 font-bold uppercase tracking-wider -mt-1">Renovation Copilot</span>
            </div>
          </div>
          </div>

          <div className="flex items-center gap-3">
            {/* Mode Indicator Button */}
            <button
              type="button"
              onClick={liveMode ? undefined : checkBackend}
              title={liveMode ? "Connected to the real AI backend" : "Sample/offline data only -- click to retry connecting to your backend"}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-gray-200 dark:border-zinc-800 text-[10px] font-bold uppercase tracking-wider bg-gray-55 dark:bg-zinc-950 ${!liveMode ? 'cursor-pointer hover:bg-gray-100 dark:hover:bg-zinc-900' : ''}`}
            >
              <div className={`w-2 h-2 rounded-full ${liveMode ? 'bg-green-500 animate-pulse' : 'bg-amber-500'}`} />
              <span className="text-gray-500 dark:text-zinc-400">{liveMode ? 'Live Mode' : 'Demo Mode -- click to retry'}</span>
            </button>

            {/* Dark mode switcher */}
            <button
              onClick={() => setThemeMode(themeMode === 'dark' ? 'light' : 'dark')}
              className="p-2 rounded-xl bg-gray-100 dark:bg-zinc-800 hover:bg-gray-200 dark:hover:bg-zinc-800 text-gray-600 dark:text-zinc-300 transition-colors"
            >
              {themeMode === 'dark' ? <Sun className="w-5 h-5" /> : <Moon className="w-5 h-5" />}
            </button>
          </div>
        </div>
      </header>

      {/* --- MAIN PAGE ROUTING --- */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8">
        
        {/* --- LANDING VIEW --- */}
        {step === 'landing' && (
          <div className="space-y-16 py-8">
            {/* Hero */}
            <div className="text-center max-w-3xl mx-auto space-y-6">
              <h1 className="text-4xl sm:text-6xl font-black tracking-tight leading-tight bg-gradient-to-b from-gray-900 via-gray-900 to-gray-600 dark:from-zinc-50 dark:via-zinc-50 dark:to-zinc-400 bg-clip-text text-transparent">
                See your space.<br />Plan your renovation.<br />Optimize every rupee.
              </h1>
              <p className="text-sm sm:text-lg text-gray-500 dark:text-zinc-400 leading-relaxed font-semibold max-w-xl mx-auto">
                An AI renovation copilot that understands your existing room, respects your constraints, optimizes your budget and visualizes the result.
              </p>
              
              <div className="flex flex-col sm:flex-row items-center justify-center gap-4 pt-4">
                <button
                  onClick={() => setStep('create_project')}
                  className="w-full sm:w-auto px-8 py-3.5 bg-blue-600 hover:bg-blue-700 text-white font-extrabold text-sm sm:text-base rounded-xl shadow-lg hover:shadow-blue-500/20 active:scale-95 transition-all"
                >
                  Start Renovation (Real AI)
                </button>
                <button
                  onClick={handleTryDemo}
                  className="w-full sm:w-auto px-8 py-3.5 bg-white dark:bg-zinc-900 hover:bg-gray-50 dark:hover:bg-zinc-800 text-gray-700 dark:text-zinc-200 border border-gray-200 dark:border-zinc-800 font-extrabold text-sm sm:text-base rounded-xl active:scale-95 transition-all"
                >
                  Try Offline UI Preview
                </button>
              </div>
              <p className="text-[11px] text-gray-400 dark:text-zinc-500 pt-2">
                "Try Offline UI Preview" uses sample data only -- it does not analyze a real
                photo or call any AI. Use "Start Renovation" for the real pipeline.
              </p>
            </div>

            {/* Visual Slider Preview */}
            <div className="max-w-4xl mx-auto space-y-6">
              <BeforeAfterSlider
                beforeImage={MOCK_BEDROOM_IMAGE}
                afterImage={MOCK_BEDROOM_AFTER}
              />
              
              {/* Statistic Cards */}
              <div className="grid grid-cols-3 gap-4 max-w-2xl mx-auto text-center pt-2">
                <div className="p-4 bg-white dark:bg-zinc-900 rounded-2xl border border-gray-100 dark:border-zinc-800 shadow-sm">
                  <span className="text-[10px] text-gray-400 block font-bold uppercase tracking-wider">Estimated Cost</span>
                  <span className="text-sm sm:text-lg font-black font-mono text-gray-800 dark:text-zinc-100">₹48,200</span>
                </div>
                <div className="p-4 bg-white dark:bg-zinc-900 rounded-2xl border border-gray-100 dark:border-zinc-800 shadow-sm">
                  <span className="text-[10px] text-gray-400 block font-bold uppercase tracking-wider">Storage Yield</span>
                  <span className="text-sm sm:text-lg font-black font-mono text-blue-600 dark:text-blue-400">+31% Boost</span>
                </div>
                <div className="p-4 bg-white dark:bg-zinc-900 rounded-2xl border border-gray-100 dark:border-zinc-800 shadow-sm">
                  <span className="text-[10px] text-gray-400 block font-bold uppercase tracking-wider">Design Impact</span>
                  <span className="text-sm sm:text-lg font-black font-mono text-emerald-600 dark:text-emerald-400">8.8 / 10</span>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* --- CREATE PROJECT VIEW --- */}
        {step === 'create_project' && (
          <div className="max-w-2xl mx-auto bg-white dark:bg-zinc-900 border border-gray-200 dark:border-zinc-800 rounded-3xl p-6 sm:p-8 shadow-sm space-y-6">
            <div className="text-center space-y-2">
              <h2 className="text-xl sm:text-2xl font-black text-gray-900 dark:text-zinc-50">
                Create Renovation Project
              </h2>
              <p className="text-xs sm:text-sm text-gray-400">
                Upload a photo of your existing room to let Renvision scan objects and geometry.
              </p>
            </div>

            <form onSubmit={handleAnalyzeRoom} className="space-y-5">
              {/* Project Name */}
              <div>
                <label className="block text-xs font-bold text-gray-600 dark:text-zinc-400 uppercase tracking-wider mb-2">
                  Project Name
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Master Bedroom, Compact Living Room"
                  value={projectName}
                  onChange={(e) => setProjectName(e.target.value)}
                  className="w-full px-4 py-2.5 border border-gray-200 dark:border-zinc-800 bg-gray-50 dark:bg-zinc-950 rounded-xl text-xs sm:text-sm focus:outline-none focus:ring-1 focus:ring-blue-500"
                />
              </div>

              {/* Room Type */}
              <div>
                <label className="block text-xs font-bold text-gray-600 dark:text-zinc-400 uppercase tracking-wider mb-2">
                  Room Type
                </label>
                <select
                  value={roomType}
                  onChange={(e) => setRoomType(e.target.value)}
                  className="w-full px-4 py-2.5 border border-gray-200 dark:border-zinc-800 bg-gray-50 dark:bg-zinc-950 rounded-xl text-xs sm:text-sm focus:outline-none focus:ring-1 focus:ring-blue-500"
                >
                  <option value="Auto-detect">Auto-detect from photo</option>
                  <option value="Bedroom">Bedroom</option>
                  <option value="Living Room">Living Room</option>
                  <option value="Kitchen">Kitchen</option>
                  <option value="Dining Room">Dining Room</option>
                  <option value="Office">Office / Study</option>
                  <option value="Kids Room">Kids Room</option>
                  <option value="Guest Room">Guest Room</option>
                  <option value="Hallway">Hallway</option>
                  <option value="Entryway">Entryway</option>
                  <option value="Bathroom">Bathroom</option>
                  <option value="Balcony">Balcony</option>
                  <option value="Other">Other indoor space</option>
                </select>
              </div>

              {/* Drag & Drop Upload */}
              <div>
                <label className="block text-xs font-bold text-gray-600 dark:text-zinc-400 uppercase tracking-wider mb-2">
                  Upload Room Photo
                </label>
                <ImageUpload 
                  onImageChange={(file, src) => {
                    setSelectedFile(file);
                    setUploadedImageSrc(src);
                  }}
                  selectedImage={uploadedImageSrc}
                />
              </div>

              {/* Style Preset — removed: AI generates 7 diverse concepts automatically */}

              <div className="pt-4 flex items-center justify-between gap-4">
                <button
                  type="button"
                  onClick={() => setStep('landing')}
                  className="w-1/3 bg-gray-100 hover:bg-gray-200 dark:bg-zinc-800 dark:hover:bg-zinc-700 text-gray-700 dark:text-zinc-200 py-3 rounded-xl text-xs font-bold transition-all"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="flex-1 bg-blue-600 hover:bg-blue-700 text-white py-3 rounded-xl text-xs font-bold shadow-md hover:shadow-lg transition-all"
                >
                  Analyze My Room
                </button>
              </div>
            </form>
          </div>
        )}

        {/* --- SCANNED SCANNING EFFECT VIEW --- */}
        {step === 'scanning' && (
          <div className="max-w-2xl mx-auto text-center space-y-8 py-12">
            <div className="relative w-full aspect-video rounded-3xl overflow-hidden border border-gray-200 dark:border-zinc-800 shadow-xl bg-gray-100 dark:bg-zinc-900">
              {uploadedImageSrc && (
                <>
                  <img src={uploadedImageSrc} alt="Scanning" className="w-full h-full object-cover opacity-70" />
                  {/* Neon scan beam animation */}
                  <div className="absolute inset-0 bg-gradient-to-b from-blue-500/0 via-blue-500/40 to-blue-500/0 h-10 w-full animate-[pulse_1.5s_infinite] top-[30%]" />
                  <div className="absolute inset-0 bg-blue-500/10 backdrop-blur-[2px]" />
                </>
              )}
              <div className="absolute inset-0 flex flex-col items-center justify-center p-6 bg-black/40 text-white">
                <div className="p-3 bg-blue-600 rounded-full animate-bounce mb-3">
                  <Sparkles className="w-6 h-6 animate-pulse" />
                </div>
                <h3 className="font-extrabold text-base sm:text-lg">AI Spatial Scanner Active</h3>
                <p className="text-xs text-gray-200 mt-1">Processing layout vectors...</p>
              </div>
            </div>

            {/* Scan Logs console */}
            <div className="bg-black/90 dark:bg-black/60 text-emerald-400 font-mono text-[10px] sm:text-xs text-left p-5 rounded-2xl border border-zinc-800 shadow-2xl h-48 overflow-y-auto space-y-1">
              {scanningLogs.map((log, index) => (
                <div key={index} className="flex items-start gap-1.5">
                  <span className="text-zinc-600">{`>`}</span>
                  <span>{log}</span>
                </div>
              ))}
              <div className="animate-pulse inline-block w-2 h-4 bg-emerald-400 ml-1" />
            </div>
          </div>
        )}

        {/* --- WORKSPACE VIEW --- */}
        {step === 'workspace' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {!liveMode && (
              <div className="lg:col-span-12 flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-4 py-3 rounded-xl bg-amber-50 dark:bg-amber-900/20 border border-amber-300 dark:border-amber-800">
                <span className="text-xs font-bold text-amber-800 dark:text-amber-300">
                  ⚠ You're in Demo Mode -- everything below is sample/offline data, not your real photo or real AI. Start your backend server, then click the "Demo Mode" badge (top right) to reconnect.
                </span>
                <button
                  onClick={checkBackend}
                  className="shrink-0 px-4 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-700 text-white text-xs font-bold transition-colors"
                >
                  Retry Live Connection
                </button>
              </div>
            )}
            
            {/* LEFT COLUMN: Visual Panel (7 spans) */}
            <div className="lg:col-span-8 space-y-6">
              {/* Image Preview & Slider */}
              <div className="bg-white dark:bg-zinc-900 border border-gray-100 dark:border-zinc-800 rounded-3xl p-4 shadow-sm">
                <BeforeAfterSlider 
                  beforeImage={project?.original_image_url || uploadedImageSrc}
                  afterImage={
                    selectedIdeaIndex === -1
                      ? (project?.original_image_url || uploadedImageSrc)
                      : (getActiveRenderImage() || project?.original_image_url || uploadedImageSrc)
                  }
                  afterLabel={
                    selectedIdeaIndex === -1
                      ? "Original Room (Before)"
                      : selectedIdeaIndex >= 0 && designIdeas[selectedIdeaIndex]
                      ? `After: ${designIdeas[selectedIdeaIndex].title}`
                      : getActiveRenderImage() && getActiveRenderImage() !== (project?.original_image_url || uploadedImageSrc)
                      ? "Renovated Space (After)"
                      : "Awaiting Renovation Render"
                  }
                />
                {isRenderStale() && (
                  <div className="mt-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 px-3 py-2.5 rounded-xl bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800">
                    <span className="text-xs font-semibold text-amber-800 dark:text-amber-300">
                      ⚠ Picture shown does not reflect your latest budget / style / Element Action changes yet.
                    </span>
                    <button
                      onClick={handleRenderNewDesign}
                      disabled={isRendering}
                      className="shrink-0 px-4 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-700 disabled:opacity-60 text-white text-xs font-bold transition-colors"
                    >
                      {isRendering ? "Rendering..." : "Render Updated Design"}
                    </button>
                  </div>
                )}
              </div>

              <DesignIdeasGrid
                originalImage={project?.original_image_url || uploadedImageSrc}
                ideas={designIdeas}
                selectedIndex={selectedIdeaIndex}
                onSelect={(idx) => {
                  setSelectedIdeaIndex(idx);
                  if (idx >= 0 && designIdeas[idx]) {
                    const idea = designIdeas[idx];
                    if (idea.version_number) {
                      setActiveVersionNumber(idea.version_number);
                    }
                    if (idea.constraints) {
                      setConstraints(idea.constraints);
                    }
                  }
                }}
                generationError={generationError}
                onRetry={handleRenderNewDesign}
                isRendering={isRendering}
              />

              {/* Statistical yields */}
              <div className="grid grid-cols-5 gap-2 sm:gap-4 text-center">
                {/* Overall Score */}
                <div className="p-3 bg-white dark:bg-zinc-900 rounded-2xl border border-gray-100 dark:border-zinc-800 shadow-sm">
                  <span className="text-[9px] text-gray-400 block font-bold uppercase tracking-wider">Overall</span>
                  <span className="text-xs sm:text-base font-black text-gray-800 dark:text-zinc-100 font-mono">
                    {tradeoffs?.new_scores?.overall || (versions.find(v => v.version_number === activeVersionNumber)?.scores?.overall) || "8.8"}
                  </span>
                </div>
                {/* Aesthetic Rating */}
                <div className="p-3 bg-white dark:bg-zinc-900 rounded-2xl border border-gray-100 dark:border-zinc-800 shadow-sm">
                  <span className="text-[9px] text-gray-400 block font-bold uppercase tracking-wider">Aesthetic</span>
                  <span className="text-xs sm:text-base font-black text-gray-800 dark:text-zinc-100 font-mono">
                    {tradeoffs?.new_scores?.aesthetics || (versions.find(v => v.version_number === activeVersionNumber)?.scores?.aesthetics) || "9.0"}
                  </span>
                </div>
                {/* Functionality Rating */}
                <div className="p-3 bg-white dark:bg-zinc-900 rounded-2xl border border-gray-100 dark:border-zinc-800 shadow-sm">
                  <span className="text-[9px] text-gray-400 block font-bold uppercase tracking-wider">Functionality</span>
                  <span className="text-xs sm:text-base font-black text-gray-800 dark:text-zinc-100 font-mono">
                    {tradeoffs?.new_scores?.functionality || (versions.find(v => v.version_number === activeVersionNumber)?.scores?.functionality) || "9.2"}
                  </span>
                </div>
                {/* Storage improvement */}
                <div className="p-3 bg-white dark:bg-zinc-900 rounded-2xl border border-gray-100 dark:border-zinc-800 shadow-sm">
                  <span className="text-[9px] text-gray-400 block font-bold uppercase tracking-wider">Storage</span>
                  <span className="text-xs sm:text-base font-black text-blue-600 dark:text-blue-400 font-mono">
                    {tradeoffs?.new_scores?.storage_improvement || (versions.find(v => v.version_number === activeVersionNumber)?.scores?.storage_improvement) || "+31%"}
                  </span>
                </div>
                {/* Budget spent */}
                <div className="p-3 bg-white dark:bg-zinc-900 rounded-2xl border border-gray-100 dark:border-zinc-800 shadow-sm animate-pulse">
                  <span className="text-[9px] text-gray-400 block font-bold uppercase tracking-wider">Cost</span>
                  <span className="text-xs sm:text-base font-black text-gray-800 dark:text-zinc-100 font-mono">
                    ₹{(tradeoffs?.new_cost || (versions.find(v => v.version_number === activeVersionNumber)?.cost) || 48200).toLocaleString()}
                  </span>
                </div>
              </div>

              {/* Three Plan Cards Selection */}
              {plans && (
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  {['budget', 'recommended', 'dream'].filter(tier => plans[tier]).map((tierName) => {
                    const planData = plans[tierName];
                    const isSelected = activePlan === tierName;
                    
                    return (
                      <div
                        key={tierName}
                        onClick={() => handleSelectPlan(tierName)}
                        className={`border rounded-2xl p-4 shadow-sm cursor-pointer transition-all hover:scale-101 hover:shadow-md ${
                          isSelected 
                            ? 'bg-blue-50/20 border-blue-500 dark:bg-blue-900/10' 
                            : 'bg-white border-gray-100 dark:bg-zinc-900 dark:border-zinc-800'
                        }`}
                      >
                        <div className="flex justify-between items-center mb-1">
                          <span className="text-[9px] font-bold text-gray-400 uppercase tracking-wider">
                            {planData.name}
                          </span>
                          {isSelected && <span className="w-2 h-2 rounded-full bg-blue-600" />}
                        </div>
                        <div className="text-base sm:text-lg font-black text-gray-800 dark:text-zinc-100 font-mono">
                          ₹{(planData.cost || 0).toLocaleString()}
                        </div>
                        <div className="text-[10px] text-gray-400 mt-1 flex justify-between">
                          <span>Overall: {planData?.scores?.overall ?? 0}/10</span>
                          <span className="text-blue-600 font-bold">{planData?.scores?.storage_improvement ?? '0%'} Storage</span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Current Active Plan Itemized List */}
              <div className="bg-white dark:bg-zinc-900 border border-gray-100 dark:border-zinc-800 rounded-3xl p-5 shadow-sm space-y-4">
                <div className="flex items-center justify-between pb-3 border-b border-gray-100 dark:border-zinc-800">
                  <h3 className="font-semibold text-gray-800 dark:text-zinc-100 text-sm">
                    Renovation Items breakdown ({activePlan.toUpperCase()} plan)
                  </h3>
                  <span className="text-[10px] text-gray-400">
                    Optimized subset list
                  </span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {/* Must Haves */}
                  <div>
                    <span className="text-[10px] font-bold text-blue-600 dark:text-blue-400 uppercase tracking-wider block mb-2">Must Haves</span>
                    <div className="space-y-1.5">
                      {plans?.[activePlan]?.items?.filter(i => i.priority_group === "MUST HAVE").map(item => (
                        <div key={item.id} className="p-2 border border-blue-50/50 dark:border-zinc-800 bg-blue-50/10 dark:bg-zinc-950/20 rounded-xl flex items-center justify-between text-xs">
                          <span className="font-semibold">{item.name}</span>
                          <span className="font-mono text-blue-600 dark:text-blue-400 font-bold">₹{(item.cost || 0).toLocaleString()}</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Good to Haves & Optional */}
                  <div>
                    <span className="text-[10px] font-bold text-gray-400 uppercase tracking-wider block mb-2">Good to Have / Optional</span>
                    <div className="space-y-1.5">
                      {plans?.[activePlan]?.items?.filter(i => ["GOOD TO HAVE", "OPTIONAL"].includes(i.priority_group)).map(item => (
                        <div key={item.id} className="p-2 border border-gray-100 dark:border-zinc-800 bg-gray-50/40 dark:bg-zinc-950/10 rounded-xl flex items-center justify-between text-xs">
                          <span className="font-semibold text-gray-700 dark:text-zinc-300">{item.name}</span>
                          <span className="font-mono font-bold text-gray-600 dark:text-zinc-400">₹{(item.cost || 0).toLocaleString()}</span>
                        </div>
                      ))}
                      {/* Preserved items count indicator */}
                      <div className="p-2 border border-dashed border-gray-200 dark:border-zinc-800 text-[10px] rounded-xl flex justify-between items-center text-gray-400 font-medium">
                        <span>Preserved/Kept Elements</span>
                        <span>{plans?.[activePlan]?.items?.filter(i => i.priority_group === "PRESERVED").length} items</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              {/* Spatial Mapping Floor Plan / 3D View */}
              <div className="bg-white dark:bg-zinc-900 border border-gray-100 dark:border-zinc-800 rounded-3xl p-5 shadow-sm">
                <div className="flex justify-end mb-2">
                  <div className="inline-flex rounded-lg border border-gray-200 dark:border-zinc-700 overflow-hidden text-xs font-medium">
                    <button
                      type="button"
                      onClick={() => setSpatialViewMode('2d')}
                      className={`px-3 py-1.5 transition ${spatialViewMode === '2d' ? 'bg-blue-600 text-white' : 'bg-transparent text-gray-500 dark:text-zinc-400 hover:bg-gray-50 dark:hover:bg-zinc-800'}`}
                    >
                      2D Plan
                    </button>
                    <button
                      type="button"
                      onClick={() => setSpatialViewMode('3d')}
                      className={`px-3 py-1.5 transition ${spatialViewMode === '3d' ? 'bg-blue-600 text-white' : 'bg-transparent text-gray-500 dark:text-zinc-400 hover:bg-gray-50 dark:hover:bg-zinc-800'}`}
                    >
                      3D View
                    </button>
                  </div>
                </div>
                {spatialViewMode === '3d' ? (
                  <Room3DView
  spatialMap={analysis?.floor_map || analysis?.spatial_map}
  roomType={project?.room_type}
  currentStyle={selectedIdeaIndex >= 0 ? designIdeas[selectedIdeaIndex]?.style_keywords : constraints?.style}
  roomDimensions={analysis?.dimensions}
/>
                ) : (
               <SpatialMap spatialMap={analysis?.floor_map || analysis?.spatial_map} roomType={project?.room_type} roomDimensions={analysis?.dimensions} />
                )}
              </div>
            </div>

            {/* RIGHT COLUMN: Sidebar Panels (4 spans) */}
            <div className="lg:col-span-4 space-y-6">
              
              {/* Constraints slider controls */}
              <ConstraintPanel 
                constraints={constraints}
                detectedObjects={analysis?.detected_objects}
                actionableObjects={analysis?.actionable_objects || []}
                lockedObjects={analysis?.locked_objects || []}
                onUpdateConstraints={handleUpdateConstraints}
              />

              {/* What-If Simulation board */}
              <WhatIfPanel 
                onSimulate={handleSimulateWhatIf}
                onRenderNewDesign={handleRenderNewDesign}
                tradeoffs={tradeoffs}
                newCost={simulatedCost}
                newScores={simulatedScores}
                isSimulating={isSimulating}
                isRendering={isRendering}
                originalBudget={constraints?.budget}
              />

              {/* Version Logs history */}
              <VersionHistory 
                versions={versions}
                activeVersionNumber={activeVersionNumber}
                selectedCompareVersions={selectedCompareVersions}
                onSelectVersion={(v) => {
                  setActiveVersionNumber(v.version_number);
                  setConstraints(v.constraints);
                  // Restore plans
                  handleUpdateConstraints(v.constraints);
                }}
                onToggleCompareSelect={handleToggleCompareSelect}
                onTriggerCompare={handleTriggerCompare}
              />

              {/* AI Chat box */}
              <RenovationChat 
                messages={chatMessages}
                onSendMessage={handleSendMessage}
                onApplyChatChanges={handleApplyChatChanges}
                onRenderNewDesign={handleRenderNewDesign}
                isSending={isSendingChat}
              />

            </div>
          </div>
        )}
      </main>

      {/* Comparison Modal Overlay */}
      {comparisonData && (
        <DesignComparison 
          comparisonData={comparisonData} 
          onClose={() => setComparisonData(null)}
        />
      )}

      {/* --- FOOTER --- */}
      <footer className="border-t border-gray-200 dark:border-zinc-900 py-8 bg-white dark:bg-zinc-950 text-center text-xs text-gray-400 transition-colors mt-12">
        <div className="max-w-7xl mx-auto px-4 space-y-2">
          <p className="font-extrabold tracking-wider uppercase text-gray-500">Renvision AI</p>
          <p className="font-semibold text-gray-500 dark:text-zinc-500">
            Intelligent interior decision engine mapping spatial understanding, user constraints, and generative previews.
          </p>
        </div>
      </footer>
    </div>
  );
}