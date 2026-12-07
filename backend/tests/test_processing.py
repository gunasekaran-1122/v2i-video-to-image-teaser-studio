from pathlib import Path
from datetime import date
from uuid import uuid4

import numpy as np
import pytest
from PIL import Image

from app.models.frame import Frame
from app.services.frame_service import FrameService
from app.services.image_composition_service import ImageCompositionService
from app.services.product_isolation_service import ProductIsolationService
from app.utils.file_validation import validate_video_upload


def _mock_birefnet_logits(
    monkeypatch: pytest.MonkeyPatch,
    logits: np.ndarray,
) -> None:
    monkeypatch.setattr(
        ProductIsolationService,
        "_predict_logits",
        lambda self, image: logits,
    )


def test_video_extension_and_mime_validation() -> None:
    class Upload:
        filename = "demo.mp4"
        content_type = "video/mp4"

    validate_video_upload(Upload(), 1024, 500)

    class InvalidUpload:
        filename = "demo.txt"
        content_type = "text/plain"

    try:
        validate_video_upload(InvalidUpload(), 1024, 500)
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid video upload was accepted")


def test_product_isolation_and_compositing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    frame = np.full((200, 200, 3), 238, dtype=np.uint8)
    frame[40:160, 50:150] = (220, 120, 100)
    frame[80:120, 80:120] = (245, 245, 245)
    frame[10:20, 10:20] = (180, 180, 180)
    frame[60:68, 60:68] = (130, 35, 155)
    source = tmp_path / "frame.jpg"
    Image.fromarray(frame).save(source)
    logits = np.full((200, 200), -10.0, dtype=np.float32)
    logits[40:160, 50:150] = 10.0
    logits[40, 50:150] = np.linspace(-2.0, 2.0, num=100)
    logits[80:120, 80:120] = -10.0
    _mock_birefnet_logits(monkeypatch, logits)

    isolated_path = tmp_path / "isolated.png"
    isolated = ProductIsolationService().isolate(source, isolated_path)
    assert isolated["width"] < 200
    assert isolated["height"] < 200
    assert isolated["method"] == "birefnet"
    assert isolated["model"] == "ZhengPeng7/BiRefNet"
    assert isolated["revision"] == ProductIsolationService.MODEL_REVISION
    assert isolated_path.is_file()
    isolated_image = np.asarray(Image.open(isolated_path).convert("RGBA"))
    assert isolated_image[0, 0, 3] < 16
    assert isolated_image[isolated["height"] // 2, isolated["width"] // 2, 3] < 16
    product_pixel = isolated_image[
        isolated["height"] // 2,
        isolated["width"] // 4,
    ]
    assert product_pixel[3] > 245
    assert np.any(
        (isolated_image[:, :, 3] > 16)
        & (isolated_image[:, :, 3] < 240)
    )
    source_pixel = np.asarray(Image.open(source).convert("RGB"))[100, 75]
    np.testing.assert_array_equal(product_pixel[:3], source_pixel)

    output_path = tmp_path / "output.png"
    result = ImageCompositionService().composite(
        isolated_path,
        output_path,
        primary_color="#153A62",
        secondary_color="#A9D6E5",
        launch_date=date(2027, 1, 15),
        contact_email="launch@example.com",
        mobile_number="+91 98765 43210",
    )
    assert result["width"] == 1080
    assert result["height"] == 1350
    assert result["size_bytes"] > 0
    assert output_path.is_file()
    output = np.asarray(Image.open(output_path).convert("RGB"))
    np.testing.assert_array_equal(output[0, 0], np.array((21, 58, 98)))


def test_product_isolation_trims_a_thin_background_shadow(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    frame = np.full((180, 180, 3), 238, dtype=np.uint8)
    frame[49:131, 49:131] = (180, 180, 180)
    frame[50:130, 50:130] = (220, 120, 100)
    source = tmp_path / "shadowed-frame.png"
    Image.fromarray(frame).save(source)
    logits = np.full((180, 180), -10.0, dtype=np.float32)
    logits[50:130, 50:130] = 10.0
    _mock_birefnet_logits(monkeypatch, logits)

    isolated_path = tmp_path / "shadow-trimmed.png"
    isolated = ProductIsolationService().isolate(source, isolated_path)
    isolated_image = np.asarray(Image.open(isolated_path).convert("RGBA"))

    assert isolated["width"] < 88
    assert isolated_image[isolated["height"] // 2, isolated["width"] // 2, 3] > 245


def test_foreground_mask_keeps_low_contrast_strap_and_rejects_side_shadow() -> None:
    frame = np.full((200, 160, 3), 238, dtype=np.uint8)
    frame[10:190, 70:90] = (220, 150, 130)
    frame[60:120, 55:105] = (25, 25, 25)
    frame[90:190, :48] = (155, 155, 155)

    mask = ProductIsolationService.foreground_mask(frame)

    assert mask[20, 80] > 0
    assert mask[180, 80] > 0
    assert mask[150, 20] == 0


def test_frame_selection_prefers_a_complete_product_over_a_sharper_crop() -> None:
    video_id = uuid4()
    owner_id = uuid4()
    cropped = Frame(
        video_id=video_id,
        owner_id=owner_id,
        storage_key="frames/cropped.jpg",
        frame_index=0,
        timestamp_seconds=0,
        quality_score=0.9,
        product_visibility_score=0.0,
    )
    complete = Frame(
        video_id=video_id,
        owner_id=owner_id,
        storage_key="frames/complete.jpg",
        frame_index=1,
        timestamp_seconds=1,
        quality_score=0.6,
        product_visibility_score=0.05,
    )

    selected = FrameService._select_best_frame([cropped, complete])

    assert selected is complete


def test_composition_auto_fits_product_with_transparent_margins(
    tmp_path: Path,
) -> None:
    product = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    product.alpha_composite(Image.new("RGBA", (20, 60), (220, 20, 20, 255)), (90, 70))
    product_path = tmp_path / "padded-product.png"
    product.save(product_path)
    output_path = tmp_path / "auto-fitted.png"

    ImageCompositionService().composite(
        product_path,
        output_path,
        primary_color="#183C80",
        secondary_color="#A9D6E5",
        launch_date=date(2027, 1, 15),
        contact_email="launch@example.com",
        mobile_number="9876543210",
    )

    output = np.asarray(Image.open(output_path).convert("RGB"))
    product_pixels = (
        (output[:, :, 0] > 130)
        & (output[:, :, 1] < 90)
        & (output[:, :, 2] < 100)
    )
    rows = np.flatnonzero(product_pixels.any(axis=1))
    assert rows[-1] - rows[0] + 1 >= 500


def test_product_isolation_rejects_images_without_a_foreground(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = tmp_path / "empty-frame.png"
    Image.new("RGB", (40, 40), "#eeeeee").save(source)
    _mock_birefnet_logits(
        monkeypatch,
        np.full((1024, 1024), -10.0, dtype=np.float32),
    )

    with pytest.raises(ValueError, match="did not detect a foreground product"):
        ProductIsolationService().isolate(source, tmp_path / "isolated.png")
