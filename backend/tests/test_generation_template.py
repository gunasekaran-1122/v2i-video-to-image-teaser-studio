from datetime import date

import pytest
from PIL import Image, ImageDraw
from pydantic import ValidationError

from app.schemas.generation import GenerationCreate
from app.services.image_composition_service import (
    CANVAS_SIZE,
    SECONDARY_LIGHTENING,
    ImageCompositionService,
)


def test_generation_request_validates_and_normalizes_template_inputs() -> None:
    request = GenerationCreate(
        primary_color="#153A62",
        secondary_color="#A9D6E5",
        launch_date="2027-01-15",
        contact_email="launch@example.com",
        mobile_number="+91 98765 43210",
    )

    assert request.primary_color == "#153A62"
    assert request.secondary_color == "#A9D6E5"
    assert request.launch_date.isoformat() == "2027-01-15"
    assert request.mobile_number == "+91 98765 43210"


@pytest.mark.parametrize(
    "overrides",
    [
        {"primary_color": "blue"},
        {"secondary_color": "#12345"},
        {"contact_email": "not-an-email"},
        {"mobile_number": "1234567890"},
        {"launch_date": "not-a-date"},
    ],
)
def test_generation_request_rejects_invalid_template_inputs(
    overrides: dict[str, str],
) -> None:
    payload = {
        "primary_color": "#153A62",
        "secondary_color": "#A9D6E5",
        "launch_date": "2027-01-15",
        "contact_email": "launch@example.com",
        "mobile_number": "9876543210",
    }
    payload.update(overrides)

    with pytest.raises(ValidationError):
        GenerationCreate(**payload)


def _render(tmp_path, **overrides):
    product_path = tmp_path / "product.png"
    output_path = tmp_path / "teaser.png"
    product = Image.new("RGBA", (120, 140), (0, 0, 0, 0))
    ImageDraw.Draw(product).ellipse((10, 10, 110, 130), fill=(240, 80, 40, 255))
    product.save(product_path)
    options = {
        "primary_color": "#153A62",
        "secondary_color": "#A9D6E5",
        "launch_date": date(2027, 1, 15),
        "contact_email": "launch@example.com",
        "mobile_number": "+91 98765 43210",
    }
    options.update(overrides)
    ImageCompositionService().composite(product_path, output_path, **options)
    return output_path


def test_composition_keeps_primary_and_uses_brightened_secondary_badge(
    tmp_path,
) -> None:
    output_path = _render(tmp_path)

    badge_color = ImageCompositionService._lighten_color(
        (169, 214, 229),
        SECONDARY_LIGHTENING,
    )
    with Image.open(output_path) as teaser:
        assert teaser.size == CANVAS_SIZE
        assert teaser.getpixel((0, 0)) == (21, 58, 98)
        assert teaser.getpixel((10, 10)) == (21, 58, 98)
        # The badge is centred under the product; its lower body is the
        # (brightened) secondary colour on both sides of the centre line.
        left = (CANVAS_SIZE[0] - 372) // 2
        bottom = 1030 + 176 - 14
        for x in (left + 12, CANVAS_SIZE[0] - left - 12):
            pixel = teaser.getpixel((x, bottom))
            assert all(abs(pixel[i] - badge_color[i]) <= 6 for i in range(3))


def test_composition_glow_is_much_brighter_than_primary(tmp_path) -> None:
    with Image.open(_render(tmp_path)) as teaser:
        centre = teaser.getpixel((540, 420))
    assert sum(centre) - sum((21, 58, 98)) > 150


def test_composition_draws_outlined_circles_and_triangles(tmp_path) -> None:
    with Image.open(_render(tmp_path)) as teaser:
        # Ring of the circle at (95, 455) r=150: outline pixel, empty centre.
        ring = teaser.getpixel((95 + 150, 455))
        centre = teaser.getpixel((95, 455))
        assert ring != centre
        assert sum(ring) > sum(centre)
        # Filled triangle centred at (1000, 520) differs from plain background.
        assert teaser.getpixel((1000, 530)) != (21, 58, 98)


def test_composition_uses_distinct_bundled_fonts() -> None:
    fonts = {
        role: ImageCompositionService._font(role, 40).getname()
        for role in ("heading", "highlight", "label", "contact")
    }
    assert all(name[0].startswith("Inter") for name in fonts.values())
    assert len({name[1] for name in fonts.values()}) == 4


def test_composition_handles_long_email_and_light_background(tmp_path) -> None:
    output_path = _render(
        tmp_path,
        primary_color="#F2EFE9",
        secondary_color="#E4572E",
        contact_email="hello.launch.team@mycompany-products.in",
    )
    with Image.open(output_path) as teaser:
        assert teaser.size == CANVAS_SIZE
        assert teaser.getpixel((0, 0)) == (242, 239, 233)
