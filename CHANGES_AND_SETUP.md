# Why nothing looked right (root causes found this round)

I ran the actual app end-to-end (built the frontend, booted the backend, uploaded your real
bedroom photo through the API) to find the real bugs instead of guessing. Three separate
problems were stacking on top of each other:

## 1. The frontend has a hidden "fake everything" mode

`frontend/src/App.jsx` hardcodes `BACKEND_URL = "http://127.0.0.1:8000"` and checks it on load.
**If the Python backend isn't running (or can't be reached), the app silently switches to a
"Local Standalone Demo Mode"** that lives entirely in the browser — canned scanning log
messages, ~6 hardcoded Unsplash stock photos, budget numbers that don't really drive anything.
This is almost certainly what you were seeing: the small badge in the top-right of the header
reads **"Demo Mode"** instead of **"Live Mode"** whenever this happens.

➡️ **You must run the backend and the frontend at the same time, in two separate terminals,
every time**, and confirm the badge says "Live Mode" before trusting anything on screen.

## 2. Even in real ("Live") mode, no AI keys means the *backend's own* demo mode kicks in

Your `backend/.env` has all keys empty. Confirmed by actually running it — the terminal prints:
```
Vision API: No Groq API Key found. Returning mock analysis (Demo Mode).
Image Gen API: No Hugging Face API key found. Returning demo placeholder image.
```
This is the backend equivalent of #1 — a safe fallback so the app doesn't crash, but it means
your photo is never actually analyzed or redesigned. I verified the budget optimizer itself
*is* working correctly (feeding the same photo through `/plan` produced three genuinely
different, correctly-costed plans: ₹28,000 budget / ₹49,500 recommended / ₹1,08,000 dream) —
it just has nothing real to hand off to for the vision/image steps without keys.

**Get free keys and add them to `backend/.env`:**
- `GROQ_API_KEY` → https://console.groq.com/keys (room analysis + chat copilot)
- `HUGGINGFACE_API_KEY` → https://huggingface.co/settings/tokens, "Inference" permission
  (redesigned image generation)

## 3. The light/dark toggle button did nothing — real UI bug, now fixed

This is likely the "can't see what's written on the button" issue. The app is built on
**Tailwind CSS v4**, which changed how dark mode is configured. The code toggles a `dark` class
on `<html>` in JavaScript, but `frontend/src/index.css` never told Tailwind to key off that
class — so `dark:`-prefixed styles were only ever driven by your **OS's** theme setting, not
the in-app toggle. Depending on your system theme, some text/background color pairs ended up
mismatched no matter what the toggle showed. **Fixed** by adding one line to `index.css`:
```css
@custom-variant dark (&:where(.dark, .dark *));
```
I also deleted leftover unused Vite-starter-template CSS (`index.css`) that set a global dark
button background + near-white text color, which could fight with the app's own styling.

## 4. ~30 invalid Tailwind color/spacing classes across the codebase

The generated code used shade numbers that don't exist in Tailwind's palette — e.g.
`border-gray-150`, `bg-zinc-850`, `text-gray-450`, `bg-blue-755`, `scale-98`, `w-4.5`. Tailwind
silently drops classes it doesn't recognize (no error, no style), which caused missing borders,
dead hover states, and inconsistent coloring throughout the UI. **Fixed**: every invalid class
snapped to the nearest real Tailwind value across `App.jsx` and all `components/*.jsx` files.
I rebuilt the frontend (`npm run build`) after the fix to confirm it compiles cleanly.

# What YOU still need to do

1. **Always run both servers**, each in its own terminal:
   ```bash
   # Terminal 1
   cd backend
   uvicorn main:app --reload

   # Terminal 2
   cd frontend
   npm install   # only needed once
   npm run dev
   ```
2. Open the frontend URL Vite prints (usually `http://localhost:5173`) and check the header
   badge says **"Live Mode"**, not "Demo Mode". If it says Demo Mode, the backend terminal isn't
   running or crashed — check that terminal for errors first.
3. Add real `GROQ_API_KEY` and `HUGGINGFACE_API_KEY` values to `backend/.env` so the analysis
   and image generation are real instead of the safe mock fallback.
4. The free Hugging Face Inference API can be flaky for image-editing models specifically (cold
   starts, rate limits). If `/generate` still returns a stock photo after adding a real key,
   check the backend terminal for a line starting `Hugging Face img2img API returned error
   status:` — it prints the exact HTTP error from Hugging Face.

# Files changed this round

| File | Change |
|---|---|
| `backend/services/image_service.py` | Real image-to-image editing on your uploaded photo (carried over from previous fix) |
| `backend/services/vision_service.py` | Current Groq vision model (carried over) |
| `backend/services/chat_service.py` | Current Groq chat model (carried over) |
| `backend/utils/storage_helper.py` | Reliable read of your uploaded photo's bytes (carried over) |
| `backend/routers/renvision.py` | Wires real photo bytes into analyze/generate (carried over) |
| `frontend/src/index.css` | **New**: fixed Tailwind v4 dark-mode class variant + removed conflicting legacy styles |
| `frontend/src/App.jsx` + `frontend/src/components/*.jsx` | **New**: fixed ~30 invalid Tailwind utility classes |

I did not touch `OptimizationService` (the budget math) — I tested it directly and it's
producing correct, distinct, properly-costed plans per tier already.
