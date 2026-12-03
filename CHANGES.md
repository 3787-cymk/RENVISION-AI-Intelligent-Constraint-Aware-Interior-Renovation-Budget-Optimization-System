# RENVISION — Same-Room Renovation Fix (this pass)

This pass focused entirely on your core complaint: **the AI was generating a
different room instead of renovating your actual photo.** I did not touch
the frontend UI, the DB schema, or anything that was already working —
every change below is either a genuine bug fix or the specific provider
re-ordering you asked for.

I ran the project's own test suite (`backend/tests/test_renovation_pipeline.py`)
before and after, and wrote and ran live end-to-end simulations (project
creation → analyze → plan → generate-ideas) using FastAPI's TestClient with
mocked AI calls, to actually execute the code paths rather than just reading
them. Every fix below is confirmed working by execution, not just inspection.

```
Before: 4 passed, 1 failed   (test_edit_prompt_is_image_edit_not_new_room)
After:  6 passed, 0 failed   (+1 new regression test I added)
```

---

## The 6 real bugs found and fixed

### 1. The actual smoking gun: local SDXL was fed a JSON dump as its prompt
**File:** `backend/providers/local_sdxl_provider.py`

Plain SDXL / SDXL-Turbo `img2img` pipelines are **not** instruction-following
editors (unlike Qwen-Image-Edit/FLUX/Gemini), and their CLIP text encoder
**truncates at 77 tokens**. The code was passing the *entire* multi-paragraph
instruction — headers, a JSON room analysis, a JSON renovation plan, hundreds
of tokens — straight in as `prompt`. The model was denoising against a
truncated fragment of JSON syntax, not your room. This is very likely why you
saw an unrelated room: the model was working from garbled input, not from a
faithful description of your intended changes.

**Fix:** added `_condense_prompt()`, which extracts the room type, style, and
actual renovation-plan item names from the instruction and distills them into
one short, dense, plain-language prompt (~150–250 chars) that a non-instruction
model can actually use — e.g.:
```
same living room, same layout, same camera angle, same walls windows doors
and floor, renovated in Scandinavian style, update: New oak bed,
photorealistic interior photo, high detail
```
Also added a regression test (`test_local_sdxl_prompt_is_short_and_has_no_raw_json`)
so this can't silently regress again.

### 2. `.env` was routing around your best AI entirely
**File:** `backend/.env`

```diff
- VISION_PROVIDER=local              # skips real Groq vision -> empty room analysis
- IMAGE_EDIT_PROVIDERS=local         # skips Qwen-Image-Edit/FLUX/Gemini entirely
+ VISION_PROVIDER=groq
+ IMAGE_EDIT_PROVIDERS=huggingface,gemini,local
```
This is exactly the "try the good API first, only fall back to local SDXL if
it fails" behavior you asked for — the fallback chain was already built into
`ImageEditProvider`, it just wasn't configured to use it.

### 3. Every optimizer call was missing the real room analysis
**File:** `backend/routers/renvision.py` (7 call sites: `/plan`, `/optimize`,
`/what-if` ×2, `/generate`, `/generate-ideas`, `/chat`)

`PlanService` is specifically designed to build renovation options **only
from what's actually detected in your photo** — no generic catalog. But every
router endpoint was calling `OptimizationService.optimize(...)` without
passing `analysis=`, so it always fell back to an empty object list. Verified
live: before the fix this silently produces an empty plan; after the fix, a
mocked "living room with a sofa + TV console" analysis produces exactly
`["... sofa", "... TV console"]` — grounded in the real room.

### 4. Missing `/generate-ideas` endpoint — the actual "Renovate" button
**Files:** `backend/routers/renvision.py`

The frontend's real render flow (`handleRenderNewDesign` in `App.jsx`) calls
`POST /api/projects/{id}/generate-ideas`. **This endpoint did not exist
anywhere in the backend** — it was a guaranteed 404. `PlanService.propose_design_directions()`
(multiple style variations) was fully implemented but never wired to a route.
Your actual "renovate" button was hitting a dead endpoint, not the (already
fairly good) `/generate` endpoint.

**Fix:** added the endpoint — it re-optimizes for the selected budget tier,
proposes 3–4 design directions, edits your actual photo once per direction,
persists each as a version, and degrades gracefully (200 + a clear
`generation_error` message, never a 500) if every AI provider is unavailable.
Verified end-to-end with a mocked image editor: 4/4 ideas rendered and
persisted as versions 1–4; also verified the total-failure path returns a
clean error instead of crashing.

### 5. `create_project` crashed for every "Living Room" project
**File:** `backend/routers/renvision.py`

A leftover/duplicated code block referenced `default_changes` before it was
ever assigned for the "living room" branch — guaranteed `NameError` → 500 on
every living-room project creation. Verified live: project creation now
returns `200` for a living-room project (previously would have 500'd).

### 6. Two data bugs found only by actually running the pipeline
**File:** `backend/services/plan_service.py`, `backend/services/optimization_service.py`

- **ADD items showed literal Python dict text as their name** — e.g. a plan
  item was literally named `"Quality Modern Minimal {'name': 'a bookshelf',
  'estimated_cost': None}"`. Cause: `str(add_item)` was called on a dict
  instead of extracting `add_item["name"]`. Fixed, and now honors a
  user/chat-supplied `estimated_cost` when present.
- **Every plan item was hardcoded to "Modern Minimal" style**, regardless of
  what you actually selected (confirmed: selecting "Scandinavian" still
  produced `"Quality Modern Minimal Grey sofa"`). `OptimizationService.optimize()`
  had no `style` parameter at all. Added one and threaded your actual chosen
  style through every call site — verified live, item names now correctly
  read `"Quality Scandinavian Grey 3-seater sofa"`.

### 7. Strengthened the preservation instruction for the remote editors
**File:** `backend/services/image_service.py`

Front-loaded an emphatic, all-caps hard-constraints block ("EDIT THE PROVIDED
IMAGE... Do not generate a different room... Keep the same room type, camera
angle... Do not invent furniture...") ahead of the existing (good) prose
instruction. Instruction-tuned editors like Qwen-Image-Edit/FLUX weight
early, emphatic directives more heavily. This was also the one pre-existing
failing test — now passes.

---

## What I deliberately did NOT change

- The core optimizer algorithm (`OptimizationService`), which the tests prove
  was already correct — no fake catalog injection, real budget-drop
  behavior, correct remove-only-targets-that-object behavior.
- `ChatService`'s canned rule-based responses — cosmetic, not related to your
  bug report.
- `PlanService.propose_item_options` (the async, LLM-based item proposer) is
  still not wired into the synchronous `OptimizationService.optimize()` path
  — it currently always uses the local heuristic option-builder. Wiring the
  LLM proposer in would mean making `optimize()` async across every call
  site, which is a bigger, riskier refactor than your bug report asked for.
  Flagging it here as a good next improvement, not fixing it now.

---

## ⚠️ Security note

`backend/.env` in your upload contains **real** `GROQ_API_KEY` and
`HUGGINGFACE_API_KEY` values. Your `.gitignore` already excludes `.env`, but
since this file was included in the zip you shared, please **rotate both
keys** if this project has ever been pushed anywhere or shared elsewhere.

---

## Local SDXL setup for your M2 MacBook Air (8GB)

```
LOCAL_SDXL_MODEL=stabilityai/sdxl-turbo   # small, fast, 4-step — best fit for 8GB unified memory
LOCAL_SDXL_MAX_SIDE=512                   # auto-retries at 384px if it OOMs once
LOCAL_SDXL_STEPS=4
LOCAL_SDXL_STRENGTH=0.5                   # lower (0.3-0.4) = more faithful/subtler, higher (0.55-0.7) = bolder but riskier
```
If you ever hit repeated out-of-memory errors even at 384px, switch to the
much lighter `stabilityai/sd-turbo` (SD1.5-based, ~2GB vs SDXL's ~7GB).

```bash
cd backend
pip install -r requirements.txt   # pulls in torch + diffusers for the local fallback
pytest tests/ -v                  # should show 6 passed
uvicorn main:app --reload
```

```bash
cd frontend
npm install
npm run dev
```
