from io import BytesIO
from pathlib import Path

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
ALLOWED_VIDEO_MIME_TYPES = {
    "video/mp4",
    "video/quicktime",
    "video/x-msvideo",
    "video/x-matroska",
    "video/webm",
}

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_IMAGE_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
}
IMAGE_FORMAT_EXTENSIONS = {
    "JPEG": {".jpg", ".jpeg"},
    "PNG": {".png"},
    "WEBP": {".webp"},
}
MAX_PROFILE_PHOTO_PIXELS = 30_000_000
PROFILE_PHOTO_MAX_EDGE = 1024
Image.MAX_IMAGE_PIXELS = MAX_PROFILE_PHOTO_PIXELS


def validate_video_upload(upload: UploadFile, size_bytes: int, max_mb: int) -> None:
    extension = Path(upload.filename or "").suffix.lower()
    if extension not in ALLOWED_VIDEO_EXTENSIONS:
        raise ValueError("Unsupported video file extension")
    if upload.content_type not in ALLOWED_VIDEO_MIME_TYPES:
        raise ValueError("Unsupported video MIME type")
    if size_bytes <= 0:
        raise ValueError("Video file is empty")
    if size_bytes > max_mb * 1024 * 1024:
        raise ValueError(f"Video exceeds the {max_mb} MB upload limit")


def process_profile_photo(
    upload: UploadFile,
    data: bytes,
    max_mb: int,
) -> tuple[bytes, str, str]:
    """Validate and safely re-encode an uploaded profile photo.

    Re-encoding strips metadata, neutralises malformed image payloads and keeps
    stored avatars small and predictable. Returns (bytes, suffix, mime_type).
    """
    extension = Path(upload.filename or "").suffix.lower()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("Profile photo must be a JPG, JPEG, PNG or WebP file")
    if upload.content_type not in ALLOWED_IMAGE_MIME_TYPES:
        raise ValueError("Profile photo must be a JPG, JPEG, PNG or WebP image")
    if not data:
        raise ValueError("Profile photo is empty")
    if len(data) > max_mb * 1024 * 1024:
        raise ValueError(f"Profile photo must be smaller than {max_mb} MB")

    try:
        with Image.open(BytesIO(data)) as probe:
            detected_format = probe.format
            width, height = probe.size
            probe.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError("The uploaded file is not a valid image") from exc
    except Image.DecompressionBombError as exc:  # type: ignore[attr-defined]
        raise ValueError("The uploaded image is too large") from exc

    if detected_format not in IMAGE_FORMAT_EXTENSIONS:
        raise ValueError("Profile photo must be a JPG, JPEG, PNG or WebP image")
    if extension not in IMAGE_FORMAT_EXTENSIONS[detected_format]:
        raise ValueError("The image extension does not match its contents")
    if width <= 0 or height <= 0 or width * height > MAX_PROFILE_PHOTO_PIXELS:
        raise ValueError("The uploaded image has invalid dimensions")

    try:
        with Image.open(BytesIO(data)) as image:
            image = ImageOps.exif_transpose(image)
            if image.mode in ("RGBA", "LA") or (
                image.mode == "P" and "transparency" in image.info
            ):
                rgba = image.convert("RGBA")
                background = Image.new("RGB", rgba.size, (255, 255, 255))
                background.paste(rgba, mask=rgba.split()[-1])
                image = background
            else:
                image = image.convert("RGB")
            image.thumbnail(
                (PROFILE_PHOTO_MAX_EDGE, PROFILE_PHOTO_MAX_EDGE),
                Image.Resampling.LANCZOS,
            )
            output = BytesIO()
            image.save(
                output,
                format="JPEG",
                quality=88,
                optimize=True,
                progressive=True,
            )
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValueError("The uploaded image could not be processed") from exc

    return output.getvalue(), "jpg", "image/jpeg"
