import os
from dotenv import load_dotenv

load_dotenv()


def _csv(name: str, default: str = "") -> list[str]:
    raw = os.getenv(name, default) or ""
    return [part.strip() for part in raw.split(",") if part.strip()]


class ProviderConfig:
    groq_api_key = os.getenv("GROQ_API_KEY", "")
    huggingface_api_key = os.getenv("HUGGINGFACE_API_KEY") or os.getenv("HF_TOKEN", "")
    gemini_api_key = os.getenv("GEMINI_API_KEY", "")

    vision_provider = os.getenv("VISION_PROVIDER", "groq").strip().lower()
    vision_model = os.getenv("VISION_MODEL", "qwen/qwen3.6-27b")
    # The room-analysis schema (architectural elements + furniture + surfaces, each with
    # positions/descriptions) is verbose. 2048 tokens is too tight for a busy room photo and
    # causes the completion to get cut off mid-JSON, which Groq's json_object validator then
    # rejects with a 400 "Failed to validate JSON" / json_validate_failed error. Give it more
    # headroom by default.
    vision_max_tokens = max(1024, min(int(os.getenv("VISION_MAX_TOKENS", "1800")), 8192))
    # Free-tier fallback: set VISION_PROVIDER=gemini + GEMINI_API_KEY to use this instead of Groq.
    gemini_vision_model = os.getenv("GEMINI_VISION_MODEL", "gemini-3.6-flash")

    reasoning_provider = os.getenv("REASONING_PROVIDER", "groq").strip().lower()
    reasoning_model = os.getenv("REASONING_MODEL", "openai/gpt-oss-120b")

    # Comma-separated chain. huggingface is the default image-edit path.
    # gemini is optional and only used when GEMINI_API_KEY is set.
    image_edit_providers = [
        p.lower()
        for p in _csv("IMAGE_EDIT_PROVIDERS", os.getenv("IMAGE_EDIT_PROVIDER", "huggingface"))
    ]
    image_edit_model = os.getenv("IMAGE_EDIT_MODEL", "Qwen/Qwen-Image-Edit")
    # sdxl-turbo is cached and fast enough for interactive use on Apple Silicon. Geometry is
    # preserved by using a LOW img2img strength (the old 0.75 default was the real cause of
    # the room changing shape), not by switching to the much slower full SDXL base model.
    local_sdxl_model = os.getenv("LOCAL_SDXL_MODEL", "stabilityai/sdxl-turbo")
    local_sdxl_max_side = int(os.getenv("LOCAL_SDXL_MAX_SIDE", "512"))
    local_sdxl_steps = int(os.getenv("LOCAL_SDXL_STEPS", "6"))
    local_sdxl_strength = float(os.getenv("LOCAL_SDXL_STRENGTH", "0.72"))
    local_sdxl_user_override_strength = float(os.getenv("LOCAL_SDXL_USER_OVERRIDE_STRENGTH", "0.82"))
    # Classifier-free guidance scale for non-turbo models (turbo forces 0.0 internally).
    local_sdxl_guidance = float(os.getenv("LOCAL_SDXL_GUIDANCE", "6.5"))
    # Empty/sparse rooms (e.g. a bare balcony) must be FURNISHED, which means the model has to
    # invent substantial new content. That needs a much higher img2img strength than a normal
    # restyle — at the preservation-friendly 0.4 the model just recolours the empty space. This
    # is a principled, room-conditional value, not a blanket strength increase.
    local_sdxl_sparse_strength = float(os.getenv("LOCAL_SDXL_SPARSE_STRENGTH", "0.88"))
    local_sdxl_local_only = os.getenv("LOCAL_SDXL_LOCAL_ONLY", "false").lower() == "true"
    image_edit_fallback_models = _csv(
        "IMAGE_EDIT_FALLBACK_MODELS",
        "Qwen/Qwen-Image-Edit-2509,black-forest-labs/FLUX.1-dev",
    )
    hf_inference_provider = os.getenv("HF_INFERENCE_PROVIDER", "auto")
    gemini_image_model = os.getenv("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
    idea_count = max(3, min(int(os.getenv("RENOVATION_IDEA_COUNT", "7")), 7))
