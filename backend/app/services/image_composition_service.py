import colorsys
import logging
import math
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


logger = logging.getLogger(__name__)

CANVAS_SIZE = (1080, 1350)
HEADING = "Something New"
SUBHEADING = "Is Coming"
BADGE_LABEL = "LAUNCH DATE"
TEMPLATE_VERSION = "minimal-launch-teaser-v2"
SECONDARY_LIGHTENING = 0.25

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

# Every role lists the bundled Inter file first, so the output no longer depends
# on which fonts happen to be installed on the machine running the worker.
FONT_ROLES: dict[str, tuple[str, ...]] = {
    "heading": (
        str(FONT_DIR / "InterDisplay-Black.otf"),
        "C:/Windows/Fonts/seguibl.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
    "highlight": (
        str(FONT_DIR / "Inter-BlackItalic.otf"),
        "C:/Windows/Fonts/seguibli.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf",
    ),
    "label": (
        str(FONT_DIR / "Inter-SemiBold.otf"),
        "C:/Windows/Fonts/seguisb.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
    "contact": (
        str(FONT_DIR / "Inter-Medium.otf"),
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ),
}

RGB = tuple[int, int, int]
RGBA = tuple[int, int, int, int]
Font = ImageFont.FreeTypeFont | ImageFont.ImageFont

# (x, y, radius, stroke, alpha) in 1080x1350 canvas coordinates.
DECOR_CIRCLES = (
    (540, 702, 372, 2, 70),
    (95, 455, 150, 3, 105),
    (985, 300, 95, 3, 100),
    (930, 760, 52, 3, 115),
    (140, 880, 34, 3, 115),
    (80, 1085, 88, 3, 90),
    (255, 1010, 18, 3, 120),
    (915, 440, 16, 3, 120),
)
# (x, y, size, rotation_degrees, filled, alpha)
DECOR_TRIANGLES = (
    (90, 185, 26, 15, False, 150),
    (1000, 520, 30, -20, True, 110),
    (190, 700, 22, 40, True, 110),
    (330, 345, 20, 0, False, 150),
    (770, 345, 22, -30, True, 110),
    (845, 905, 24, 10, False, 150),
    (300, 1120, 22, 25, False, 150),
    (215, 1185, 16, 0, True, 110),
)


class ImageCompositionService:
    def composite(
        self,
        product_path: Path,
        output_path: Path,
        *,
        primary_color: str,
        secondary_color: str,
        launch_date: date,
        contact_email: str,
        mobile_number: str,
        heading: str = HEADING,
        subheading: str = SUBHEADING,
    ) -> dict[str, int]:
        width, height = CANVAS_SIZE
        primary_rgb = self._parse_color(primary_color)
        secondary_rgb = self._lighten_color(
            self._parse_color(secondary_color),
            SECONDARY_LIGHTENING,
        )
        accent_rgb = self._accent_color(secondary_rgb, primary_rgb)
        text_color = self._text_color(primary_rgb)
        background = Image.new("RGB", CANVAS_SIZE, primary_rgb).convert("RGBA")
        self._add_soft_glow(background, secondary_rgb)
        self._add_decorations(background, accent_rgb)

        with Image.open(product_path) as source:
            product = source.convert("RGBA")
        bounds = product.getchannel("A").getbbox()
        if bounds is None:
            raise ValueError("Cannot composite a fully transparent product image")
        product = product.crop(bounds)

        max_width = int(width * 0.58)
        max_height = int(height * 0.44)
        scale = min(max_width / product.width, max_height / product.height)
        product = product.resize(
            (
                max(1, round(product.width * scale)),
                max(1, round(product.height * scale)),
            ),
            Image.Resampling.LANCZOS,
        )
        position = (
            (width - product.width) // 2,
            int(height * 0.52 - product.height / 2),
        )
        self._add_product_shadow(background, product, position)
        background.alpha_composite(product, dest=position)

        self._draw_headings(
            background, text_color, accent_rgb,
            heading or HEADING, subheading or SUBHEADING,
        )

        month_name = (
            "JAN",
            "FEB",
            "MAR",
            "APR",
            "MAY",
            "JUN",
            "JUL",
            "AUG",
            "SEP",
            "OCT",
            "NOV",
            "DEC",
        )[launch_date.month - 1]
        date_text = f"{launch_date.day:02d} {month_name} {launch_date.year}"
        self._draw_date_badge(
            background,
            date_text,
            secondary_rgb,
            primary_rgb,
            accent_rgb,
            right_margin=354,
            top=1030,
        )
        self._draw_contact_row(
            background,
            contact_email,
            mobile_number,
            text_color,
            accent_rgb,
            center_y=1268,
        )
        self._draw_headings(
            background, text_color, accent_rgb,
            heading or HEADING, subheading or SUBHEADING,
        )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        background.convert("RGB").save(output_path, format="PNG", optimize=True)
        return {
            "width": width,
            "height": height,
            "size_bytes": output_path.stat().st_size,
        }

    # ------------------------------------------------------------------ colour
    @staticmethod
    def _parse_color(value: str) -> RGB:
        if len(value) != 7 or not value.startswith("#"):
            raise ValueError("Colors must use #RRGGBB format")
        try:
            return tuple(
                int(value[index : index + 2], 16)
                for index in (1, 3, 5)
            )
        except ValueError as exc:
            raise ValueError("Colors must use #RRGGBB format") from exc

    @staticmethod
    def _lighten_color(rgb: RGB, amount: float) -> RGB:
        return tuple(
            round(channel + (255 - channel) * amount)
            for channel in rgb
        )

    @staticmethod
    def _text_color(rgb: RGB) -> RGBA:
        luminance = (
            0.2126 * rgb[0]
            + 0.7152 * rgb[1]
            + 0.0722 * rgb[2]
        )
        if luminance > 155:
            return (25, 30, 40, 255)
        return (250, 250, 252, 255)

    @staticmethod
    def _relative_luminance(rgb: RGB) -> float:
        def linear(channel: int) -> float:
            value = channel / 255
            return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

        red, green, blue = (linear(channel) for channel in rgb)
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue

    @classmethod
    def _contrast(cls, first: RGB, second: RGB) -> float:
        lighter, darker = sorted(
            (cls._relative_luminance(first), cls._relative_luminance(second)),
            reverse=True,
        )
        return (lighter + 0.05) / (darker + 0.05)

    @classmethod
    def _accent_color(cls, secondary: RGB, primary: RGB) -> RGB:
        """A vivid, high-contrast variant of the secondary colour.

        Used for the highlighted heading, icons and decorations so they stand
        apart from the plain heading colour while staying in the secondary hue.
        """
        hue, saturation, value = colorsys.rgb_to_hsv(*(c / 255 for c in secondary))
        if saturation > 0.08:
            saturation = max(saturation, 0.55)
        value = max(value, 0.95)
        accent = tuple(
            round(channel * 255)
            for channel in colorsys.hsv_to_rgb(hue, saturation, value)
        )
        target = 255 if cls._relative_luminance(primary) < 0.5 else 0
        for _ in range(20):
            if cls._contrast(accent, primary) >= 3.5:
                break
            accent = tuple(
                round(channel + (target - channel) * 0.12)
                for channel in accent
            )
        return accent

    # ------------------------------------------------------------------- fonts
    @staticmethod
    def _font(role: str, size: int) -> Font:
        for candidate in FONT_ROLES[role]:
            try:
                return ImageFont.truetype(candidate, size=size)
            except OSError:
                continue
        logger.warning("No %s font found; using Pillow's default font", role)
        return ImageFont.load_default(size=size)

    @classmethod
    def _fit_font(
        cls,
        draw: ImageDraw.ImageDraw,
        text: str,
        role: str,
        *,
        max_width: int,
        initial_size: int,
        minimum_size: int,
    ) -> Font:
        for size in range(initial_size, minimum_size - 1, -2):
            font = cls._font(role, size)
            if draw.textlength(text, font=font) <= max_width:
                return font
        return cls._font(role, minimum_size)

    @staticmethod
    def _tracked_width(
        draw: ImageDraw.ImageDraw,
        text: str,
        font: Font,
        tracking: int,
    ) -> float:
        return sum(draw.textlength(char, font=font) for char in text) + tracking * (
            len(text) - 1
        )

    @classmethod
    def _draw_tracked(
        cls,
        draw: ImageDraw.ImageDraw,
        origin: tuple[float, float],
        text: str,
        font: Font,
        fill: RGBA,
        tracking: int,
    ) -> None:
        x, y = origin
        for char in text:
            draw.text((x, y), char, font=font, fill=fill)
            x += draw.textlength(char, font=font) + tracking

    # ---------------------------------------------------------------- headings
    @classmethod
    def _draw_headings(
        cls,
        background: Image.Image,
        text_color: RGBA,
        accent: RGB,
        heading_text: str,
        subheading_text: str,
    ) -> None:
        width = background.width
        draw = ImageDraw.Draw(background)
        heading_font = cls._fit_font(
            draw,
            heading_text,
            "heading",
            max_width=int(width * 0.84),
            initial_size=104,
            minimum_size=28,
        )
        heading_box = draw.textbbox((0, 0), heading_text, font=heading_font)
        heading_top = 96
        cls._draw_shadowed_centered(
            background, heading_text, heading_font, heading_top, text_color
        )

        highlight_font = cls._fit_font(
            draw,
            subheading_text,
            "highlight",
            max_width=int(width * 0.6),
            initial_size=78,
            minimum_size=24,
        )
        highlight_top = heading_top + (heading_box[3] - heading_box[1]) + 26
        highlight_box = draw.textbbox((0, 0), subheading_text, font=highlight_font)
        cls._draw_shadowed_centered(
            background, subheading_text, highlight_font, highlight_top, (*accent, 255)
        )

        # Thin accent rules either side of the highlighted line.
        draw = ImageDraw.Draw(background)
        line_y = highlight_top + (highlight_box[3] - highlight_box[1]) // 2
        half_text = (highlight_box[2] - highlight_box[0]) // 2
        gap = 28
        rule = 120
        for start, end in (
            (width // 2 - half_text - gap - rule, width // 2 - half_text - gap),
            (width // 2 + half_text + gap, width // 2 + half_text + gap + rule),
        ):
            draw.line((start, line_y, end, line_y), fill=(*accent, 150), width=2)

    @staticmethod
    def _draw_shadowed_centered(
        background: Image.Image,
        text: str,
        font: Font,
        top: int,
        fill: RGBA,
    ) -> None:
        draw = ImageDraw.Draw(background)
        bounds = draw.textbbox((0, 0), text, font=font)
        x = (background.width - (bounds[2] - bounds[0])) // 2 - bounds[0]
        y = top - bounds[1]
        shadow = Image.new("RGBA", background.size, (0, 0, 0, 0))
        ImageDraw.Draw(shadow).text((x, y + 5), text, font=font, fill=(0, 0, 0, 90))
        background.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(7)))
        ImageDraw.Draw(background).text((x, y), text, font=font, fill=fill)

    # ------------------------------------------------------------- date badge
    @classmethod
    def _draw_date_badge(
        cls,
        background: Image.Image,
        date_text: str,
        badge_color: RGB,
        primary: RGB,
        accent: RGB,
        *,
        right_margin: int,
        top: int,
    ) -> None:
        badge_width, badge_height, header_height, radius = 372, 176, 58, 26
        left = background.width - right_margin - badge_width
        box = (left, top, left + badge_width, top + badge_height)

        # Outer glow in the secondary colour.
        glow = Image.new("RGBA", background.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle(
            (left - 4, top - 4, box[2] + 4, box[3] + 4),
            radius=radius + 4,
            fill=(*badge_color, 150),
        )
        background.alpha_composite(glow.filter(ImageFilter.GaussianBlur(20)))
        # Drop shadow.
        shadow = Image.new("RGBA", background.size, (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle(
            (left, top + 8, box[2], box[3] + 8),
            radius=radius,
            fill=(0, 0, 0, 80),
        )
        background.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(10)))

        # Badge body: vertical gradient clipped to a rounded rectangle.
        body = Image.new("RGBA", (badge_width, badge_height))
        body_draw = ImageDraw.Draw(body)
        light = cls._lighten_color(badge_color, 0.30)
        for row in range(badge_height):
            mix = row / (badge_height - 1)
            colour = tuple(
                round(light[i] + (badge_color[i] - light[i]) * mix)
                for i in range(3)
            )
            body_draw.line((0, row, badge_width, row), fill=(*colour, 255))
        # Dark header band carrying the label.
        header_color = tuple(round(channel * 0.42) for channel in primary)
        if cls._relative_luminance(primary) > 0.5:
            header_color = (24, 28, 38)
        body_draw.rectangle((0, 0, badge_width, header_height), fill=(*header_color, 255))
        body_draw.line(
            (0, header_height, badge_width, header_height),
            fill=(*accent, 255),
            width=3,
        )

        label_font = cls._font("label", 23)
        label_width = cls._tracked_width(body_draw, BADGE_LABEL, label_font, 4)
        label_bounds = body_draw.textbbox((0, 0), "LAUNCH", font=label_font)
        cls._draw_tracked(
            body_draw,
            (
                (badge_width - label_width) / 2,
                (header_height - (label_bounds[3] - label_bounds[1])) / 2
                - label_bounds[1],
            ),
            BADGE_LABEL,
            label_font,
            (*cls._lighten_color(accent, 0.35), 255),
            4,
        )

        date_color = cls._text_color(badge_color)
        date_font = cls._fit_font(
            body_draw,
            date_text,
            "heading",
            max_width=badge_width - 56,
            initial_size=48,
            minimum_size=24,
        )
        date_bounds = body_draw.textbbox((0, 0), date_text, font=date_font)
        body_area_height = badge_height - header_height
        body_draw.text(
            (
                (badge_width - (date_bounds[2] - date_bounds[0])) / 2 - date_bounds[0],
                header_height
                + (body_area_height - (date_bounds[3] - date_bounds[1])) / 2
                - date_bounds[1],
            ),
            date_text,
            font=date_font,
            fill=date_color,
        )

        mask = Image.new("L", (badge_width, badge_height), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            (0, 0, badge_width - 1, badge_height - 1), radius=radius, fill=255
        )
        background.paste(body, (left, top), mask)

        ImageDraw.Draw(background).rounded_rectangle(
            box,
            radius=radius,
            outline=(*cls._lighten_color(accent, 0.45), 255),
            width=3,
        )

    # ---------------------------------------------------------------- contacts
    @classmethod
    def _draw_contact_row(
        cls,
        background: Image.Image,
        email: str,
        mobile: str,
        text_color: RGBA,
        accent: RGB,
        *,
        center_y: int,
    ) -> None:
        draw = ImageDraw.Draw(background)
        icon_size, icon_gap, divider_gap = 34, 14, 34
        max_row = int(background.width * 0.9)
        font = cls._font("contact", 30)
        for size in range(30, 15, -1):
            font = cls._font("contact", size)
            total = (
                icon_size * 2
                + icon_gap * 2
                + draw.textlength(email, font=font)
                + draw.textlength(mobile, font=font)
                + divider_gap * 2
                + 2
            )
            if total <= max_row:
                break
        email_width = draw.textlength(email, font=font)
        mobile_width = draw.textlength(mobile, font=font)
        total = (
            icon_size * 2
            + icon_gap * 2
            + email_width
            + mobile_width
            + divider_gap * 2
            + 2
        )
        x = (background.width - total) / 2
        text_bounds = draw.textbbox((0, 0), "Ag@+9", font=font)
        text_y = center_y - (text_bounds[1] + text_bounds[3]) / 2

        cls._paste_icon(background, cls._envelope_icon(icon_size, accent), x, center_y)
        x += icon_size + icon_gap
        draw.text((x, text_y), email, font=font, fill=text_color)
        x += email_width + divider_gap
        draw.line((x, center_y - 20, x, center_y + 20), fill=(*accent, 170), width=2)
        x += 2 + divider_gap
        cls._paste_icon(background, cls._phone_icon(icon_size, accent), x, center_y)
        x += icon_size + icon_gap
        draw.text((x, text_y), mobile, font=font, fill=text_color)

    @staticmethod
    def _paste_icon(
        background: Image.Image,
        icon: Image.Image,
        left: float,
        center_y: int,
    ) -> None:
        background.alpha_composite(
            icon, dest=(round(left), round(center_y - icon.height / 2))
        )

    @staticmethod
    def _envelope_icon(size: int, color: RGB) -> Image.Image:
        scale = 4
        tile = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
        draw = ImageDraw.Draw(tile)
        stroke = 2 * scale
        left, right = 1 * scale, (size - 1) * scale
        top, bottom = int(size * 0.2) * scale, int(size * 0.8) * scale
        draw.rounded_rectangle(
            (left, top, right, bottom), radius=3 * scale, outline=(*color, 255), width=stroke
        )
        middle = ((left + right) // 2, (top + bottom) // 2 + 2 * scale)
        draw.line(
            (left + scale, top + scale, *middle, right - scale, top + scale),
            fill=(*color, 255),
            width=stroke,
            joint="curve",
        )
        return tile.resize((size, size), Image.Resampling.LANCZOS)

    @staticmethod
    def _phone_icon(size: int, color: RGB) -> Image.Image:
        scale = 4
        tile = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
        draw = ImageDraw.Draw(tile)
        left, right = int(size * 0.28) * scale, int(size * 0.72) * scale
        top, bottom = 1 * scale, (size - 1) * scale
        draw.rounded_rectangle(
            (left, top, right, bottom),
            radius=4 * scale,
            outline=(*color, 255),
            width=2 * scale,
        )
        draw.line(
            (left + 5 * scale, top + 5 * scale, right - 5 * scale, top + 5 * scale),
            fill=(*color, 255),
            width=scale,
        )
        dot_y = bottom - 5 * scale
        centre_x = (left + right) // 2
        draw.ellipse(
            (centre_x - scale, dot_y - scale, centre_x + scale, dot_y + scale),
            fill=(*color, 255),
        )
        return tile.resize((size, size), Image.Resampling.LANCZOS)

    # -------------------------------------------------------------- background
    @staticmethod
    def _add_soft_glow(background: Image.Image, color: RGB) -> None:
        """Bright, wide radial glow behind the product.

        Two smooth falloffs (wide halo + brighter core) that reach exactly zero,
        so the canvas corners keep the pure primary colour.
        """
        width, height = background.size
        yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
        center_x, center_y = width / 2, height * 0.52

        def falloff(radius_x: float, radius_y: float, peak: float) -> np.ndarray:
            distance = np.sqrt(
                ((xx - center_x) / radius_x) ** 2 + ((yy - center_y) / radius_y) ** 2
            )
            t = np.clip(1.0 - distance, 0.0, 1.0)
            return peak * t * t * (3.0 - 2.0 * t)

        halo = falloff(width * 0.66, height * 0.42, 0.55)
        core = falloff(width * 0.32, height * 0.21, 0.30)
        alpha = 1.0 - (1.0 - halo) * (1.0 - core)
        glow = np.zeros((height, width, 4), dtype=np.uint8)
        glow[..., :3] = color
        glow[..., 3] = np.rint(alpha * 255).astype(np.uint8)
        background.alpha_composite(Image.fromarray(glow, "RGBA"))

    @staticmethod
    def _add_decorations(background: Image.Image, color: RGB) -> None:
        """Outlined circles and small triangles, drawn 2x then downsampled."""
        scale = 2
        layer = Image.new(
            "RGBA",
            (background.width * scale, background.height * scale),
            (0, 0, 0, 0),
        )
        draw = ImageDraw.Draw(layer)
        for x, y, radius, stroke, alpha in DECOR_CIRCLES:
            draw.ellipse(
                (
                    (x - radius) * scale,
                    (y - radius) * scale,
                    (x + radius) * scale,
                    (y + radius) * scale,
                ),
                outline=(*color, alpha),
                width=stroke * scale,
            )
        for x, y, size, rotation, filled, alpha in DECOR_TRIANGLES:
            points = []
            for index in range(3):
                angle = math.radians(rotation - 90 + index * 120)
                points.append(
                    (
                        (x + size * math.cos(angle)) * scale,
                        (y + size * math.sin(angle)) * scale,
                    )
                )
            if filled:
                draw.polygon(points, fill=(*color, alpha))
            else:
                draw.line(
                    (*points, points[0], points[1]),
                    fill=(*color, alpha),
                    width=3 * scale,
                    joint="curve",
                )
        background.alpha_composite(
            layer.resize(background.size, Image.Resampling.LANCZOS)
        )

    @staticmethod
    def _add_product_shadow(
        background: Image.Image,
        product: Image.Image,
        position: tuple[int, int],
    ) -> None:
        # Blur on a full-size canvas. Blurring inside a product-sized image
        # hard-clips the shadow into a visible rectangle at the product bounds.
        mask = Image.new("L", background.size, 0)
        mask.paste(product.getchannel("A"), (position[0], position[1] + 12))
        mask = mask.filter(ImageFilter.GaussianBlur(radius=24))
        shadow = Image.new("RGBA", background.size, (0, 0, 0, 0))
        shadow.putalpha(mask.point(lambda value: int(value * 0.16)))
        background.alpha_composite(shadow)
