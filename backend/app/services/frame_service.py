import logging

import cv2
import numpy as np

from app.models.frame import Frame
from app.models.video import Video
from app.services.storage_service import StorageService
from app.services.product_isolation_service import ProductIsolationService

logger = logging.getLogger(__name__)
MIN_PRODUCT_FRAME_MARGIN = 0.02


class FrameService:
    @staticmethod
    def extract_frames(video: Video, frame_count: int = 12) -> list[Frame]:
        storage = StorageService()
        source = storage.resolve(video.storage_key)
        capture = cv2.VideoCapture(str(source))
        if not capture.isOpened():
            raise RuntimeError("Could not open video")

        total = max(1, int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 1))
        indexes = np.linspace(0, total - 1, num=min(frame_count, total), dtype=int)
        frames: list[Frame] = []

        for output_index, frame_index in enumerate(indexes):
            capture.set(cv2.CAP_PROP_POS_FRAMES, int(frame_index))
            success, image = capture.read()
            if not success:
                continue

            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            brightness = float(np.mean(gray))
            laplace = float(np.std(gray))
            sharpness_normalized = min(sharpness / 1000.0, 1.0)
            brightness_normalized = 1.0 - abs(brightness - 128.0) / 128.0
            clarity_normalized = min(laplace / 80.0, 1.0)
            quality = (
                sharpness_normalized * 0.45
                + brightness_normalized * 0.25
                + clarity_normalized * 0.30
            )
            key = f"frames/{video.owner_id}/{video.id}/{output_index}.jpg"
            visibility_score = 0.0
            try:
                foreground = ProductIsolationService.foreground_mask(
                    cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
                )
                x, y, subject_width, subject_height = cv2.boundingRect(foreground)
                visibility_score = max(
                    0.0,
                    min(
                        x / image.shape[1],
                        y / image.shape[0],
                        (image.shape[1] - x - subject_width) / image.shape[1],
                        (image.shape[0] - y - subject_height) / image.shape[0],
                    ),
                )
            except ValueError as exc:
                logger.warning(
                    "Could not assess product visibility for frame %s: %s",
                    key,
                    exc,
                )

            frame_path = storage.resolve(key)
            frame_path.parent.mkdir(parents=True, exist_ok=True)
            if not cv2.imwrite(str(frame_path), image):
                capture.release()
                raise RuntimeError("Could not save an extracted frame")

            timestamp = frame_index / max(float(video.fps or 1), 1.0)
            frames.append(Frame(
                video_id=video.id,
                owner_id=video.owner_id,
                storage_key=key,
                frame_index=int(frame_index),
                timestamp_seconds=float(timestamp),
                sharpness_score=sharpness_normalized,
                brightness_score=max(brightness_normalized, 0.0),
                clarity_score=clarity_normalized,
                product_visibility_score=visibility_score,
                quality_score=quality,
                selected=False,
            ))

        capture.release()
        if not frames:
            raise RuntimeError("No frames could be extracted")
        frames.sort(key=lambda item: item.quality_score, reverse=True)
        selected = FrameService._select_best_frame(frames)
        selected.selected = True
        return frames

    @staticmethod
    def _select_best_frame(frames: list[Frame]) -> Frame:
        complete_frames = [
            frame
            for frame in frames
            if frame.product_visibility_score >= MIN_PRODUCT_FRAME_MARGIN
        ]
        if complete_frames:
            return max(complete_frames, key=lambda frame: frame.quality_score)
        return max(
            frames,
            key=lambda frame: (
                frame.product_visibility_score,
                frame.quality_score,
            )
        )
