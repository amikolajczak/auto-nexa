"""Server-side validation of uploaded images.

The client's Content-Type header and filename are not trusted: the format is detected from
the bytes, and the file must parse as an image before it is stored and served to others.
"""

from io import BytesIO

from PIL import Image, UnidentifiedImageError

_MIME_BY_FORMAT = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp", "GIF": "image/gif"}


class InvalidImage(ValueError):
    """The payload is not a readable image."""


def detect_image_type(data: bytes) -> str:
    """Return the MIME type of `data`, or raise InvalidImage.

    `verify()` checks file integrity without decoding all pixels. Pillow raises
    DecompressionBombError for images far above its pixel limit, which is treated as invalid.
    """
    try:
        with Image.open(BytesIO(data)) as img:
            image_format = img.format or ""
            img.verify()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise InvalidImage(str(exc)) from exc
    return _MIME_BY_FORMAT.get(image_format, f"image/x-{image_format.lower() or 'unknown'}")
