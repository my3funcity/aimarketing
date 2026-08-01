"""
Only used in desktop mode. Instagram/Facebook's publish APIs require a
publicly reachable image URL — a desktop app running on someone's laptop
has no such URL of its own, so we upload the generated poster to imgbb.com
(free image host, get a key at https://api.imgbb.com/) and use the
temporary link it returns. The image is not private data — it's the
poster the user is about to publish publicly on their own social accounts
anyway.

Swap this for any other host (S3 + presigned URL, Cloudinary, etc.) by
replacing upload_to_imgbb() with an equivalent function that returns a
public URL.
"""
import base64
import requests

IMGBB_UPLOAD_URL = "https://api.imgbb.com/1/upload"


def upload_to_imgbb(image_path, api_key, expiration_seconds=3600):
    """Returns a public URL for the image, or None on failure."""
    if not api_key:
        return None
    try:
        with open(image_path, "rb") as f:
            b64_image = base64.b64encode(f.read()).decode("utf-8")

        resp = requests.post(
            IMGBB_UPLOAD_URL,
            data={"key": api_key, "image": b64_image, "expiration": expiration_seconds},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("success"):
            return data["data"]["url"]
        return None
    except Exception:
        return None
