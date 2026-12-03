import os
import uuid
import httpx
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
SUPABASE_BUCKET = "renvision-images"

STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
UPLOAD_DIR = os.path.join(STATIC_DIR, "uploads")

# Ensure static directories exist
os.makedirs(UPLOAD_DIR, exist_ok=True)

class StorageHelper:
    @classmethod
    async def save_image(cls, file_bytes: bytes, file_name: str) -> str:
        """
        Saves image bytes locally or to Supabase Storage.
        Returns the accessible URL.
        """
        ext = os.path.splitext(file_name)[1] or ".jpg"
        unique_name = f"{uuid.uuid4()}{ext}"

        # 1. Save Locally
        local_path = os.path.join(UPLOAD_DIR, unique_name)
        with open(local_path, "wb") as f:
            f.write(file_bytes)
        
        local_url = f"http://127.0.0.1:8000/static/uploads/{unique_name}"

        # 2. Try Supabase Storage if credentials exist
        if SUPABASE_URL and SUPABASE_KEY:
            try:
                # We can upload via standard Supabase storage REST endpoint
                # PUT /storage/v1/object/bucket/path
                clean_url = SUPABASE_URL.rstrip("/")
                upload_url = f"{clean_url}/storage/v1/object/{SUPABASE_BUCKET}/{unique_name}"
                headers = {
                    "apikey": SUPABASE_KEY,
                    "Authorization": f"Bearer {SUPABASE_KEY}",
                    "Content-Type": "image/jpeg"  # Fallback content type
                }
                async with httpx.AsyncClient() as client:
                    response = await client.post(upload_url, content=file_bytes, headers=headers)
                    if response.status_code in [200, 201]:
                        # Get public url: GET /storage/v1/object/public/bucket/path
                        public_url = f"{clean_url}/storage/v1/object/public/{SUPABASE_BUCKET}/{unique_name}"
                        print(f"Uploaded successfully to Supabase Storage: {public_url}")
                        return public_url
                    else:
                        # If bucket doesn't exist, we can try to create it or just fallback to local
                        print(f"Supabase storage upload failed ({response.status_code}): {response.text}")
            except Exception as e:
                print(f"Error uploading to Supabase storage: {e}")

        # Fallback to local url
        print(f"Image saved locally: {local_url}")
        return local_url

    @classmethod
    async def read_image_bytes(cls, image_url: str) -> tuple[bytes | None, str | None]:
        """
        Reads the raw bytes + mime type of an image given its stored URL.
        Handles local /static/uploads/ files directly from disk, and falls back
        to an HTTP download for remote URLs (e.g. Supabase public URLs).
        Returns (None, None) if the image could not be read.
        """
        MIME_BY_EXT = {
            ".png": "image/png",
            ".webp": "image/webp",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
        }

        if not image_url:
            return None, None

        # 1. Local static file
        if "/static/uploads/" in image_url:
            filename = image_url.split("/static/uploads/")[-1]
            local_path = os.path.join(UPLOAD_DIR, filename)
            if os.path.exists(local_path):
                with open(local_path, "rb") as f:
                    file_bytes = f.read()
                ext = os.path.splitext(filename)[1].lower()
                mime_type = MIME_BY_EXT.get(ext, "image/jpeg")
                return file_bytes, mime_type

        # 2. Remote URL (e.g. Supabase public storage) - download it
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(image_url, timeout=15.0)
                if response.status_code == 200:
                    content_type = response.headers.get("content-type", "image/jpeg").split(";")[0]
                    return response.content, content_type
        except Exception as e:
            print(f"Error downloading remote image for processing: {e}")

        return None, None
