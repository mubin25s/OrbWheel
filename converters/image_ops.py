"""Image conversion and PDF bundling operations."""

from pathlib import Path
from typing import Callable, Optional
from PIL import Image

from .utils import unique_output_path

ProgressFn = Optional[Callable[[int, str], None]]


def _emit(progress: ProgressFn, pct: int, msg: str) -> None:
    if progress:
        progress(pct, msg)


def _prepare_rgb(img: Image.Image) -> Image.Image:
    """Flatten transparency onto white background for formats without alpha (JPG/PDF)."""
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[3])
        return bg
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def convert_image(src: Path, target_ext: str, progress: ProgressFn = None) -> Path:
    """Convert an image to JPG, PNG, WEBP, BMP, TIFF, or ICO."""
    ext = target_ext.lower().lstrip(".")
    _emit(progress, 30, f"Converting to {ext.upper()}...")
    with Image.open(src) as img:
        out_path = unique_output_path(src.with_suffix(f".{ext}"))
        if ext in ("jpg", "jpeg"):
            _prepare_rgb(img).save(out_path, format="JPEG", quality=92, optimize=True)
        elif ext == "png":
            img.save(out_path, format="PNG", optimize=True)
        elif ext == "webp":
            img.save(out_path, format="WEBP", quality=90)
        elif ext == "ico":
            ico_img = img.convert("RGBA")
            ico_img.save(
                out_path,
                format="ICO",
                sizes=[(256, 256), (128, 128), (64, 64), (32, 32), (16, 16)],
            )
        elif ext in ("tif", "tiff"):
            img.save(out_path, format="TIFF")
        elif ext == "bmp":
            _prepare_rgb(img).save(out_path, format="BMP")
        else:
            raise ValueError(f"Unsupported image format: {ext}")
    _emit(progress, 100, "Done")
    return out_path


def compress_image(src: Path, progress: ProgressFn = None) -> Path:
    """Create a compressed/optimized version of the image."""
    _emit(progress, 35, "Compressing image...")
    suffix = src.suffix.lower()
    with Image.open(src) as img:
        if suffix in (".jpg", ".jpeg"):
            out_path = unique_output_path(src.parent / f"{src.stem}_compressed.jpg")
            _prepare_rgb(img).save(out_path, format="JPEG", quality=72, optimize=True)
        elif suffix == ".webp":
            out_path = unique_output_path(src.parent / f"{src.stem}_compressed.webp")
            img.save(out_path, format="WEBP", quality=72, method=6)
        else:
            out_path = unique_output_path(src.parent / f"{src.stem}_compressed.png")
            img.save(out_path, format="PNG", optimize=True, compress_level=9)
    _emit(progress, 100, "Done")
    return out_path


def image_to_pdf(src: Path, progress: ProgressFn = None) -> Path:
    """Convert a single image into a PDF."""
    _emit(progress, 40, "Creating PDF...")
    with Image.open(src) as img:
        rgb = _prepare_rgb(img)
        out_path = unique_output_path(src.with_suffix(".pdf"))
        rgb.save(out_path, format="PDF", resolution=150.0)
    _emit(progress, 100, "Done")
    return out_path


def merge_images_to_pdf(
    src: Path,
    extra_files: list[Path],
    progress: ProgressFn = None,
) -> Path:
    """Combine the source image and selected additional images into a multi-page PDF."""
    all_files = [src, *extra_files]
    pages: list[Image.Image] = []
    total = len(all_files)
    try:
        for idx, p in enumerate(all_files):
            _emit(progress, int(((idx + 1) / total) * 85), f"Loading {p.name}...")
            with Image.open(p) as img:
                pages.append(_prepare_rgb(img).copy())

        if not pages:
            raise ValueError("No images to merge.")

        out_path = unique_output_path(src.parent / f"{src.stem}_merged.pdf")
        _emit(progress, 92, "Writing PDF...")
        pages[0].save(
            out_path,
            format="PDF",
            save_all=True,
            append_images=pages[1:],
            resolution=150.0,
        )
    finally:
        for pg in pages:
            pg.close()

    _emit(progress, 100, "Done")
    return out_path
