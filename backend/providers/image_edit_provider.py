import asyncio
import base64
import io
import urllib.parse
from typing import Callable

import httpx
from providers.config import ProviderConfig
from providers.local_sdxl_provider import LocalSDXLProvider

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None

try:
    from huggingface_hub import InferenceClient
except ImportError:  # pragma: no cover
    InferenceClient = None


class ImageEditError(RuntimeError):
    pass


def _to_data_url(image_bytes: bytes, mime: str = "image/png") -> str:
    encoded = base64.b64encode(image_bytes).decode("utf-8")
    return f"data:{mime};base64,{encoded}"


def _prepare_image(image_bytes: bytes, mime: str, max_side: int = 1280) -> tuple[bytes, str]:
    """Downscale large uploads so image-edit APIs stay reliable."""
    if Image is None:
        print("WARNING: PIL/Pillow is not installed. Image downscaling is skipped.")
        return image_bytes, mime
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img = img.convert("RGB")
        longest = max(img.size)
        if longest > max_side:
            scale = max_side / longest
            img = img.resize((int(img.width * scale), int(img.height * scale)), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=88)
        return buf.getvalue(), "image/jpeg"
    except Exception:
        return image_bytes, mime


def _pil_to_data_url(pil_image) -> str:
    buf = io.BytesIO()
    pil_image.convert("RGB").save(buf, format="JPEG", quality=92)
    return _to_data_url(buf.getvalue(), "image/jpeg")


class ImageEditProvider:
    """Image-to-image renovation only. Never falls back to text-to-image."""

    @classmethod
    async def edit_image(cls, image_bytes: bytes, image_mime: str, instruction: str) -> str:
        if not image_bytes:
            raise ImageEditError("No uploaded room image was available to edit.")

        prepared_bytes, prepared_mime = _prepare_image(image_bytes, image_mime or "image/jpeg")
        errors: list[str] = []

        for provider_name in ProviderConfig.image_edit_providers:
            editor = cls._editor_for(provider_name)
            if editor is None:
                errors.append(f"{provider_name}: not configured")
                continue
            try:
                result = await editor(prepared_bytes, prepared_mime, instruction)
                if result:
                    print(f"Image edit succeeded via {provider_name}.")
                    return result
                errors.append(f"{provider_name}: empty result")
            except Exception as exc:
                print(f"Image edit provider {provider_name} failed: {exc}")
                errors.append(f"{provider_name}: {exc}")

        raise ImageEditError(
            "Renovation rendering failed. The uploaded room was not edited. "
            + " | ".join(errors)
        )

    @classmethod
    def _editor_for(cls, name: str) -> Callable | None:
        if name == "huggingface":
            if not ProviderConfig.huggingface_api_key:
                return None
            return cls._edit_huggingface
        if name == "gemini":
            if not ProviderConfig.gemini_api_key:
                return None
            return cls._edit_gemini
        if name == "local":
            return LocalSDXLProvider.edit_image
        if name == "pollinations":
            return cls._edit_pollinations
        return None

    @classmethod
    async def _edit_huggingface(cls, image_bytes: bytes, image_mime: str, instruction: str) -> str | None:
        models = [ProviderConfig.image_edit_model, *ProviderConfig.image_edit_fallback_models]
        seen = []
        last_error = None
        for model in models:
            if not model or model in seen:
                continue
            seen.append(model)
            try:
                result = await cls._hf_inference_client(image_bytes, instruction, model)
                if result:
                    return result
            except Exception as exc:
                last_error = exc
                print(f"HF InferenceClient ({model}) failed: {exc}")
                if "402" in str(exc) or "depleted" in str(exc).lower():
                    raise exc
            try:
                result = await cls._hf_router_json(image_bytes, instruction, model)
                if result:
                    return result
            except Exception as exc:
                last_error = exc
                print(f"HF router JSON ({model}) failed: {exc}")
                if "402" in str(exc) or "depleted" in str(exc).lower():
                    raise exc
        if last_error:
            raise last_error
        return None

    @classmethod
    async def _hf_inference_client(cls, image_bytes: bytes, instruction: str, model: str) -> str | None:
        if InferenceClient is None:
            return None

        def _run(provider: str):
            client = InferenceClient(
                provider=provider,
                api_key=ProviderConfig.huggingface_api_key,
            )
            output = client.image_to_image(
                image_bytes,
                prompt=instruction,
                model=model,
                strength=0.5,
            )
            if output is None:
                return None
            if hasattr(output, "save"):
                return _pil_to_data_url(output)
            if isinstance(output, (bytes, bytearray)):
                return _to_data_url(bytes(output), "image/jpeg")
            return None

        # "auto" provider selection frequently fails to resolve a working backend for
        # image-edit models like Qwen-Image-Edit. Try the configured provider first
        # (defaults to fal-ai, which HF's own docs use for this model), then fall back
        # to "auto" once before giving up, instead of immediately dropping to the next
        # model / provider in the chain.
        providers_to_try = [ProviderConfig.hf_inference_provider or "fal-ai"]
        if "auto" not in providers_to_try:
            providers_to_try.append("auto")

        last_exc = None
        for provider in providers_to_try:
            try:
                result = await asyncio.to_thread(_run, provider)
                if result:
                    return result
            except Exception as exc:
                last_exc = exc
                print(f"HF InferenceClient provider={provider} model={model} failed: {exc}")
        if last_exc:
            raise last_exc
        return None

    @classmethod
    async def _hf_router_json(cls, image_bytes: bytes, instruction: str, model: str) -> str | None:
        b64_source = base64.b64encode(image_bytes).decode("utf-8")
        headers = {
            "Authorization": f"Bearer {ProviderConfig.huggingface_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "inputs": b64_source,
            "parameters": {
                "prompt": instruction,
                "guidance_scale": 2.5,
                "num_inference_steps": 28,
                "strength": 0.5,
            },
        }
        urls = [
            f"https://router.huggingface.co/hf-inference/models/{model}",
            f"https://api-inference.huggingface.co/models/{model}",
        ]
        async with httpx.AsyncClient() as client:
            for url in urls:
                response = await client.post(url, json=payload, headers=headers, timeout=180.0)
                if response.status_code == 200 and response.content:
                    content_type = response.headers.get("content-type", "")
                    if "application/json" in content_type:
                        data = response.json()
                        if isinstance(data, dict):
                            parsed = cls._json_image(data)
                            if parsed:
                                return parsed
                    elif response.content[:8] != b"{" and len(response.content) > 100:
                        mime = "image/png" if response.content.startswith(b"\x89PNG") else "image/jpeg"
                        return _to_data_url(response.content, mime)
                print(f"HF HTTP {url} -> {response.status_code}: {response.text[:240]}")
        return None

    @classmethod
    def _json_image(cls, data: dict) -> str | None:
        for key in ("image", "b64_json", "output"):
            value = data.get(key)
            if isinstance(value, str) and value.startswith("data:"):
                return value
            if isinstance(value, str) and len(value) > 100:
                return _to_data_url(base64.b64decode(value), "image/png")
            if isinstance(value, list) and value:
                first = value[0]
                if isinstance(first, dict):
                    return cls._json_image(first)
                if isinstance(first, str) and first.startswith("http"):
                    return first
        return None

    @classmethod
    async def _edit_gemini(cls, image_bytes: bytes, image_mime: str, instruction: str) -> str | None:
        b64_source = base64.b64encode(image_bytes).decode("utf-8")
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{ProviderConfig.gemini_image_model}:generateContent"
        )
        payload = {
            "contents": [{
                "parts": [
                    {"text": instruction},
                    {"inline_data": {"mime_type": image_mime, "data": b64_source}},
                ]
            }]
        }
        headers = {
            "x-goog-api-key": ProviderConfig.gemini_api_key,
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=headers, json=payload, timeout=90.0)
        if response.status_code != 200:
            raise ImageEditError(f"Gemini edit failed ({response.status_code}): {response.text[:300]}")
        parts = response.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
        for part in parts:
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                mime = inline.get("mimeType") or inline.get("mime_type") or "image/png"
                return f"data:{mime};base64,{inline['data']}"
        raise ImageEditError("Gemini returned no edited image.")
    @classmethod
    async def _edit_pollinations(cls, image_bytes: bytes, image_mime: str, instruction: str) -> str | None:
        """
        Pollinations.ai -- free, no signup, no API key. Its "kontext" model does real
        image editing. Its endpoint only accepts a PUBLIC URL for the source image, so
        this first uploads to 0x0.st (free, anonymous, auto-expiring) to get one.
        """
        async with httpx.AsyncClient() as client:
            upload = await client.post(
                "https://0x0.st",
                files={"file": ("room.jpg", image_bytes, image_mime or "image/jpeg")},
                headers={"User-Agent": "curl/8.4.0"},
                timeout=60.0,
            )
        if upload.status_code != 200 or not upload.text.strip().startswith("http"):
            raise ImageEditError(f"Pollinations pre-upload failed ({upload.status_code}): {upload.text[:200]}")
        public_image_url = upload.text.strip()

        prompt = instruction[:600]
        params = {"model": "kontext", "image": public_image_url, "width": 1024, "height": 1024, "nologo": "true"}
        url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}?{urllib.parse.urlencode(params)}"

        async with httpx.AsyncClient() as client:
            response = await client.get(url, timeout=90.0)
        if response.status_code != 200 or not response.content:
            raise ImageEditError(f"Pollinations edit failed ({response.status_code}): {response.text[:200]}")
        if "image" not in response.headers.get("content-type", ""):
            raise ImageEditError(f"Pollinations did not return an image: {response.text[:200]}")
        mime = "image/png" if response.content.startswith(b"\x89PNG") else "image/jpeg"
        return _to_data_url(response.content, mime)
