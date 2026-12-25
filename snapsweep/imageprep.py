"""Make any photo model-ready: HEIC -> JPEG, EXIF rotation, and a size cap.

A 12-megapixel phone photo can turn into thousands of image tokens. Capping the
long side at 1920 px keeps text readable but makes each model call much cheaper.
Small PNG/JPEG screenshots are passed through untouched.
"""
from __future__ import annotations

import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

MAX_SIDE = int(os.environ.get("SNAPSWEEP_MAX_SIDE", "1920"))
PASS_THROUGH = {".png", ".jpg", ".jpeg"}

try:  # iPhone photos
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:  # pragma: no cover
    pass


@contextmanager
def prepared(path: str | Path, max_side: int = MAX_SIDE):
    """Yield a path the model and OpenCV can read. Temporary copies are deleted afterwards."""
    from PIL import Image, ImageOps

    path = Path(path)
    with Image.open(path) as im:
        needs_convert = path.suffix.lower() not in PASS_THROUGH
        needs_resize = max(im.size) > max_side
        rotated = im.getexif().get(0x0112, 1) not in (1, None)
        if not (needs_convert or needs_resize or rotated):
            yield path
            return
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((max_side, max_side), Image.LANCZOS)
        fd, tmp = tempfile.mkstemp(prefix="snapsweep_", suffix=".jpg")
        os.close(fd)
        try:
            im.save(tmp, "JPEG", quality=90)
            yield Path(tmp)
        finally:
            os.unlink(tmp)
