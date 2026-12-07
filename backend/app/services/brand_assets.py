"""Brand assets embedded in transactional emails.

Email clients widely support PNG attachments referenced with a Content-ID, so
the logo is generated once in-process and attached to each HTML message.
"""

from functools import lru_cache
from io import BytesIO

from PIL import Image, ImageDraw

BLUE = (56, 189, 248)
INDIGO = (99, 102, 241)
PURPLE = (168, 85, 247)


def _lerp(a: int, b: int, t: float) -> int:
    return round(a + (b - a) * t)


def _gradient_colour(t: float) -> tuple[int, int, int]:
    if t <= 0.5:
        local = t / 0.5
        return (
            _lerp(BLUE[0], INDIGO[0], local),
            _lerp(BLUE[1], INDIGO[1], local),
            _lerp(BLUE[2], INDIGO[2], local),
        )
    local = (t - 0.5) / 0.5
    return (
        _lerp(INDIGO[0], PURPLE[0], local),
        _lerp(INDIGO[1], PURPLE[1], local),
        _lerp(INDIGO[2], PURPLE[2], local),
    )


@lru_cache(maxsize=1)
def logo_png(size: int = 192) -> bytes:
    gradient = Image.new("RGB", (size, size))
    pixels = gradient.load()
    for y in range(size):
        for x in range(size):
            pixels[x, y] = _gradient_colour((x + y) / (2 * (size - 1)))

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size - 1, size - 1), radius=round(size * 0.23), fill=255
    )

    logo = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    logo.paste(gradient, (0, 0), mask)
    draw = ImageDraw.Draw(logo)
    draw.polygon(
        [
            (round(size * 0.36), round(size * 0.28)),
            (round(size * 0.36), round(size * 0.72)),
            (round(size * 0.73), round(size * 0.50)),
        ],
        fill=(255, 255, 255, 245),
    )

    output = BytesIO()
    logo.save(output, format="PNG", optimize=True)
    return output.getvalue()
