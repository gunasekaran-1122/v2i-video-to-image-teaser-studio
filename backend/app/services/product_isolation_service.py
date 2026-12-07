from pathlib import Path
from threading import Lock
from typing import Any

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError


class ProductIsolationService:
    MAX_SEGMENTATION_SIDE = 640
    MODEL_ID = "ZhengPeng7/BiRefNet"
    MODEL_REVISION = "e2bf8e4460fc8fa32bba5ea4d94b3233d367b0e4"
    MODEL_INPUT_SIZE = (1024, 1024)
    _model_lock = Lock()
    _inference_lock = Lock()
    _model: Any | None = None
    _torch: Any | None = None
    _device: Any | None = None
    _dtype: Any | None = None

    @staticmethod
    def is_valid_isolated_image(path: Path) -> bool:
        if not path.is_file():
            return False
        try:
            with Image.open(path) as image:
                image.load()
                return (
                    image.mode == "RGBA"
                    and image.getchannel("A").getbbox() is not None
                )
        except (OSError, UnidentifiedImageError):
            return False

    def isolate(self, source_path: Path, output_path: Path) -> dict:
        image = Image.open(source_path).convert("RGB")
        rgb = np.asarray(image)
        logits = self._predict_logits(image)
        alpha = self._alpha_from_logits(logits, image.size)
        if not np.any(alpha > 16):
            raise ValueError("BiRefNet did not detect a foreground product")
        rgb = self._refine_foreground(rgb, alpha)
        rgb[alpha == 0] = 0
        rgba = np.dstack((rgb, alpha))
        isolated = Image.fromarray(rgba)
        visible_alpha = isolated.getchannel("A").point(
            lambda value: 255 if value > 16 else 0
        )
        bounds = visible_alpha.getbbox()
        if bounds is None:
            raise ValueError("Product isolation found no foreground subject")
        left, top, right, bottom = bounds
        padding = max(2, int(max(right - left, bottom - top) * 0.03))
        cropped = isolated.crop(bounds)
        fitted = Image.new(
            "RGBA",
            (cropped.width + padding * 2, cropped.height + padding * 2),
            (0, 0, 0, 0),
        )
        fitted.alpha_composite(cropped, dest=(padding, padding))

        output_path.parent.mkdir(parents=True, exist_ok=True)
        fitted.save(output_path, "PNG")
        return {
            "width": fitted.width,
            "height": fitted.height,
            "method": "birefnet",
            "model": self.MODEL_ID,
            "revision": self.MODEL_REVISION,
        }

    def _predict_logits(self, image: Image.Image) -> np.ndarray:
        model, torch, device, dtype = self._get_model()
        resized = image.resize(self.MODEL_INPUT_SIZE, Image.Resampling.BILINEAR)
        pixels = np.asarray(resized, dtype=np.float32) / 255.0
        mean = np.array((0.485, 0.456, 0.406), dtype=np.float32)
        std = np.array((0.229, 0.224, 0.225), dtype=np.float32)
        normalized = (pixels - mean) / std
        input_array = np.ascontiguousarray(normalized.transpose(2, 0, 1)[None])
        input_tensor = torch.from_numpy(input_array).to(device=device, dtype=dtype)

        try:
            with self._inference_lock, torch.inference_mode():
                predictions = model(input_tensor)
        except Exception as exc:
            raise RuntimeError("BiRefNet inference failed") from exc

        if not isinstance(predictions, (tuple, list)) or not predictions:
            raise RuntimeError("BiRefNet returned an invalid prediction")
        logits = predictions[-1]
        if logits.ndim == 4:
            logits = logits[0, 0]
        elif logits.ndim == 3:
            logits = logits[0]
        elif logits.ndim != 2:
            raise RuntimeError("BiRefNet returned a mask with an unsupported shape")
        return logits.detach().float().cpu().numpy()

    @classmethod
    def _get_model(cls) -> tuple[Any, Any, Any, Any]:
        if cls._model is not None:
            return cls._model, cls._torch, cls._device, cls._dtype

        with cls._model_lock:
            if cls._model is not None:
                return cls._model, cls._torch, cls._device, cls._dtype
            try:
                import torch
                from transformers import AutoModelForImageSegmentation
            except ImportError as exc:
                raise RuntimeError(
                    "BiRefNet isolation requires the torch and transformers dependencies"
                ) from exc

            device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            dtype = torch.float16 if device.type == "cuda" else torch.float32
            try:
                model = AutoModelForImageSegmentation.from_pretrained(
                    cls.MODEL_ID,
                    revision=cls.MODEL_REVISION,
                    trust_remote_code=True,
                    use_safetensors=True,
                )
                model.to(device=device, dtype=dtype)
                model.eval()
            except Exception as exc:
                raise RuntimeError(
                    f"Could not load {cls.MODEL_ID} at revision {cls.MODEL_REVISION}"
                ) from exc
            cls._model = model
            cls._torch = torch
            cls._device = device
            cls._dtype = dtype

        return cls._model, cls._torch, cls._device, cls._dtype

    @classmethod
    def _alpha_from_logits(
        cls,
        logits: np.ndarray,
        image_size: tuple[int, int],
    ) -> np.ndarray:
        width, height = image_size
        full_size_logits = cv2.resize(
            logits.astype(np.float32),
            (width, height),
            interpolation=cv2.INTER_LINEAR,
        )
        probabilities = 1.0 / (
            1.0 + np.exp(-np.clip(full_size_logits, -50.0, 50.0))
        )
        return np.rint(probabilities * 255.0).astype(np.uint8)

    @staticmethod
    def _refine_foreground(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
        image = rgb.astype(np.float32) / 255.0
        opacity = alpha.astype(np.float32)[:, :, None] / 255.0

        def estimate(
            foreground: np.ndarray,
            background: np.ndarray,
            radius: int,
        ) -> tuple[np.ndarray, np.ndarray]:
            blurred_alpha = cv2.blur(opacity, (radius, radius))[:, :, None]
            blurred_foreground = cv2.blur(foreground * opacity, (radius, radius))
            blurred_foreground /= blurred_alpha + 1e-5
            blurred_background = cv2.blur(
                background * (1.0 - opacity),
                (radius, radius),
            )
            blurred_background /= (1.0 - blurred_alpha) + 1e-5
            refined = blurred_foreground + opacity * (
                image
                - opacity * blurred_foreground
                - (1.0 - opacity) * blurred_background
            )
            return np.clip(refined, 0.0, 1.0), blurred_background

        foreground, blurred_background = estimate(image, image, 90)
        foreground, _ = estimate(foreground, blurred_background, 6)
        return np.rint(foreground * 255.0).astype(np.uint8)

    @staticmethod
    def foreground_mask(rgb: np.ndarray) -> np.ndarray:
        original_height, original_width = rgb.shape[:2]
        scale = min(
            1.0,
            ProductIsolationService.MAX_SEGMENTATION_SIDE
            / max(original_height, original_width),
        )
        if scale < 1:
            working_rgb = cv2.resize(
                rgb,
                (max(1, round(original_width * scale)), max(1, round(original_height * scale))),
                interpolation=cv2.INTER_AREA,
            )
        else:
            working_rgb = rgb

        foreground = ProductIsolationService._foreground_mask_at_size(working_rgb)
        if scale < 1:
            foreground = cv2.resize(
                foreground,
                (original_width, original_height),
                interpolation=cv2.INTER_LINEAR,
            )
        return foreground

    @staticmethod
    def _foreground_mask_at_size(rgb: np.ndarray) -> np.ndarray:
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
        height, width = rgb.shape[:2]

        border = np.concatenate(
            (lab[0], lab[-1], lab[1:-1, 0], lab[1:-1, -1]),
            axis=0,
        )
        background_color = np.median(border, axis=0)
        color_distance = np.linalg.norm(lab - background_color, axis=2)
        candidates = (color_distance <= 55).astype(np.uint8)

        _, labels, _, _ = cv2.connectedComponentsWithStats(candidates, connectivity=8)
        border_labels = np.unique(
            np.concatenate(
                (labels[0], labels[-1], labels[1:-1, 0], labels[1:-1, -1])
            )
        )
        background_labels = border_labels[border_labels != 0]
        if background_labels.size == 0:
            raise ValueError("Could not identify background connected to the image edges")
        definite_background = np.isin(labels, background_labels)

        hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
        strong_foreground = (
            (color_distance > 65)
            & (
                (lab[:, :, 0] < background_color[0] - 50)
                | (hsv[:, :, 1] >= 65)
            )
        ).astype(np.uint8)
        foreground_count, foreground_labels, foreground_stats, _ = (
            cv2.connectedComponentsWithStats(strong_foreground, connectivity=8)
        )
        if foreground_count <= 1:
            raise ValueError("Product isolation found no foreground subject")
        largest_foreground = 1 + int(np.argmax(
            foreground_stats[1:, cv2.CC_STAT_AREA]
        ))
        strong_product = foreground_labels == largest_foreground

        seed_left = int(foreground_stats[largest_foreground, cv2.CC_STAT_LEFT])
        seed_top = int(foreground_stats[largest_foreground, cv2.CC_STAT_TOP])
        seed_width = int(foreground_stats[largest_foreground, cv2.CC_STAT_WIDTH])
        corridor = np.zeros((height, width), dtype=bool)
        seed_height = int(foreground_stats[largest_foreground, cv2.CC_STAT_HEIGHT])
        if height >= width * 1.15:
            padding = max(8, int(seed_width * 0.1))
            left = max(0, seed_left - padding)
            right = min(width, seed_left + seed_width + padding)
            corridor[:, left:right] = True
        elif width >= height * 1.15:
            padding = max(8, int(seed_height * 0.1))
            top = max(0, seed_top - padding)
            bottom = min(height, seed_top + seed_height + padding)
            corridor[top:bottom, :] = True
        else:
            padding_x = max(8, int(seed_width * 0.1))
            padding_y = max(8, int(seed_height * 0.1))
            left = max(0, seed_left - padding_x)
            right = min(width, seed_left + seed_width + padding_x)
            top = max(0, seed_top - padding_y)
            bottom = min(height, seed_top + seed_height + padding_y)
            corridor[top:bottom, left:right] = True

        strong_product_neighborhood = cv2.dilate(
            strong_product.astype(np.uint8),
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)),
        ).astype(bool)
        chromatic_product = (
            (hsv[:, :, 1] >= 40)
            & (color_distance > 20)
            & corridor
            & strong_product_neighborhood
        )
        foreground_seeds = strong_product | chromatic_product

        grabcut_mask = np.full((height, width), cv2.GC_PR_BGD, dtype=np.uint8)
        grabcut_mask[definite_background] = cv2.GC_BGD
        grabcut_mask[foreground_seeds] = cv2.GC_FGD
        background_model = np.zeros((1, 65), dtype=np.float64)
        foreground_model = np.zeros((1, 65), dtype=np.float64)
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        cv2.grabCut(
            bgr,
            grabcut_mask,
            None,
            background_model,
            foreground_model,
            5,
            cv2.GC_INIT_WITH_MASK,
        )
        foreground = np.isin(
            grabcut_mask, (cv2.GC_FGD, cv2.GC_PR_FGD)
        ).astype(np.uint8)
        component_count, components, _, _ = cv2.connectedComponentsWithStats(
            foreground, connectivity=8
        )
        if component_count <= 1:
            raise ValueError("Product isolation found no foreground subject")
        seed_components = components[strong_product]
        seed_overlap = np.bincount(seed_components, minlength=component_count)
        seed_overlap[0] = 0
        if not np.any(seed_overlap):
            raise ValueError("Product isolation found no foreground subject")
        main_component = int(np.argmax(seed_overlap))
        return (components == main_component).astype(np.uint8) * 255

