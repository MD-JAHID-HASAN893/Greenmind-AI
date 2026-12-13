"""Helpers for validating uploaded plant photos and making thumbnails."""

import base64
import io

from django.conf import settings
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp", "GIF": "image/gif"}


class InvalidImage(Exception):
    pass


def read_upload(uploaded_file) -> tuple[bytes, str]:
    """Return (bytes, mime_type) for an uploaded image, or raise InvalidImage."""
    if uploaded_file is None:
        raise InvalidImage("Please choose a plant photo.")

    max_bytes = settings.MAX_IMAGE_UPLOAD_MB * 1024 * 1024
    if uploaded_file.size > max_bytes:
        raise InvalidImage(f"The photo is too large. Maximum size is {settings.MAX_IMAGE_UPLOAD_MB} MB.")

    data = uploaded_file.read()
    if not data:
        raise InvalidImage("The photo is empty.")

    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = img.format
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise InvalidImage("That file is not a valid image. Please upload a JPG, PNG or WEBP photo.")

    if fmt not in ALLOWED_FORMATS:
        raise InvalidImage("Unsupported image type. Please upload a JPG, PNG or WEBP photo.")

    # Re-encode to a reasonably sized JPEG for the AI request.
    return prepare_for_ai(data), "image/jpeg"


def prepare_for_ai(data: bytes, max_side: int = 1280) -> bytes:
    with Image.open(io.BytesIO(data)) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((max_side, max_side))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=88)
        return out.getvalue()


def make_thumbnail_data_url(data: bytes, max_side: int = 480) -> str:
    """Small JPEG thumbnail as a data: URL, stored in the database."""
    with Image.open(io.BytesIO(data)) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((max_side, max_side))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=78)
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii")


def make_avatar_data_url(data: bytes, size: int = 256) -> str:
    """Center-cropped square JPEG avatar as a data: URL."""
    with Image.open(io.BytesIO(data)) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = ImageOps.fit(img, (size, size), method=Image.LANCZOS)
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii")
