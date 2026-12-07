import cv2


def probe_video(path: str) -> dict:
    capture = cv2.VideoCapture(path)
    if not capture.isOpened():
        raise ValueError("File content is not a valid or readable video")

    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0)
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    duration = frame_count / fps if fps > 0 else 0
    capture.release()
    if width <= 0 or height <= 0 or duration <= 0:
        raise ValueError("Video metadata could not be validated")
    return {
        "duration_seconds": duration,
        "width": width,
        "height": height,
        "fps": fps,
    }
