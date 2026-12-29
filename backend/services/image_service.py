import cv2
import numpy as np


MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10 MB
MAX_IMAGE_PIXELS = 40_000_000
MAX_DIMENSION = 1280
JPEG_QUALITY = 85


def process_image(image_bytes: bytes) -> dict:
    """
    Validate an uploaded image and prepare it for vision-model processing.

    Supported input formats: JPEG, PNG, WebP.
    Output format: optimized JPEG.
    """

    if not isinstance(image_bytes, bytes) or not image_bytes:
        raise ValueError("Image data is empty or invalid.")

    if len(image_bytes) > MAX_IMAGE_SIZE:
        raise ValueError("Image exceeds the 10 MB upload limit.")

    # Verify the actual file signature instead of trusting its filename.
    is_jpeg = image_bytes.startswith(b"\xff\xd8\xff")
    is_png = image_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    is_webp = (
        len(image_bytes) >= 12
        and image_bytes.startswith(b"RIFF")
        and image_bytes[8:12] == b"WEBP"
    )

    if not (is_jpeg or is_png or is_webp):
        raise ValueError("Unsupported image format. Use JPEG, PNG, or WebP.")

    # Decode image bytes into an OpenCV image.
    image_array = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

    if image is None:
        raise ValueError("The uploaded image could not be decoded.")

    original_height, original_width = image.shape[:2]

    if original_width <= 0 or original_height <= 0:
        raise ValueError("Invalid image dimensions.")

    if original_width * original_height > MAX_IMAGE_PIXELS:
        raise ValueError("Image dimensions are too large to process.")

    # Resize while preserving the original aspect ratio.
    scale = min(
        MAX_DIMENSION / original_width,
        MAX_DIMENSION / original_height,
        1.0
    )

    if scale < 1.0:
        new_width = max(1, int(original_width * scale))
        new_height = max(1, int(original_height * scale))

        image = cv2.resize(
            image,
            (new_width, new_height),
            interpolation=cv2.INTER_AREA
        )

    processed_height, processed_width = image.shape[:2]

    # Encode the processed image as optimized JPEG.
    success, encoded_image = cv2.imencode(
        ".jpg",
        image,
        [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]
    )

    if not success:
        raise ValueError("Could not encode the processed image.")

    processed_bytes = encoded_image.tobytes()

    return {
        "image_bytes": processed_bytes,
        "metadata": {
            "original_width": original_width,
            "original_height": original_height,
            "width": processed_width,
            "height": processed_height,
            "format": "JPEG",
            "content_type": "image/jpeg",
            "original_size_bytes": len(image_bytes),
            "processed_size_bytes": len(processed_bytes)
        }
    }