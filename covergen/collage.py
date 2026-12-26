"""Generate book cover collage images."""

from __future__ import annotations

import math
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from PIL import Image, ImageDraw, ImageFont

if TYPE_CHECKING:
    from covergen.csv_parser import Book


@dataclass
class CollageConfig:
    """Configuration for collage generation."""
    width: int = 1440
    height: Optional[int] = None  # Auto-calculate if None
    columns: int = 7
    padding: int = 20
    margin: int = 40
    background: str = "#ffffff"
    title: Optional[str] = None
    title_color: str = "#000000"
    title_position: str = "top"  # "top" or "bottom"
    title_size: int = 48
    layout: str = "grid"  # "grid", "rows" or "pages"
    rows: Optional[int] = None  # For "rows" and "pages"; chosen automatically if None


# Standard book cover aspect ratio (width:height)
BOOK_ASPECT_RATIO = 2 / 3

# Shape to aim for when the number of rows is chosen automatically
BANNER_ASPECT_RATIO = 1.75


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Convert hex color to RGB tuple."""
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))


def create_placeholder(
    book: Book,
    width: int,
    height: int,
    bg_color: tuple[int, int, int]
) -> Image.Image:
    """
    Create a placeholder image for a missing book cover.

    Shows the book title and author on a slightly darker background.
    """
    # Create a slightly darker shade for the placeholder
    darker = tuple(max(0, c - 30) for c in bg_color)
    placeholder = Image.new('RGB', (width, height), darker)
    draw = ImageDraw.Draw(placeholder)

    # Try to load a font, with fallbacks
    font_size = max(12, width // 10)
    small_font_size = max(10, width // 14)
    try:
        font = ImageFont.truetype("arial.ttf", font_size)
        small_font = ImageFont.truetype("arial.ttf", small_font_size)
    except OSError:
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", font_size)
            small_font = ImageFont.truetype("DejaVuSans.ttf", small_font_size)
        except OSError:
            font = ImageFont.load_default()
            small_font = font

    # Choose text color (light if background is dark, dark if light)
    luminance = (0.299 * bg_color[0] + 0.587 * bg_color[1] + 0.114 * bg_color[2])
    text_color = (60, 60, 60) if luminance > 128 else (200, 200, 200)

    # Wrap title text to fit
    max_chars = max(10, width // (font_size // 2))
    wrapped_title = textwrap.fill(book.title, width=max_chars)
    wrapped_author = textwrap.fill(book.author, width=max_chars)

    # Calculate text positioning
    padding = width // 10

    # Draw title
    title_bbox = draw.multiline_textbbox((0, 0), wrapped_title, font=font)
    title_height = title_bbox[3] - title_bbox[1]

    author_bbox = draw.multiline_textbbox((0, 0), wrapped_author, font=small_font)
    author_height = author_bbox[3] - author_bbox[1]

    total_text_height = title_height + author_height + padding
    start_y = (height - total_text_height) // 2

    # Draw title centered
    draw.multiline_text(
        (padding, start_y),
        wrapped_title,
        fill=text_color,
        font=font
    )

    # Draw author below title
    draw.multiline_text(
        (padding, start_y + title_height + padding),
        wrapped_author,
        fill=text_color,
        font=small_font
    )

    return placeholder


Box = tuple[int, int, int, int]  # x, y, width, height


def grid_layout(count: int, width: int, columns: int, padding: int) -> list[Box]:
    """Equal 2:3 boxes in columns. Covers of another shape are cropped to fit."""
    cover_width = (width - (columns - 1) * padding) // columns
    cover_height = int(cover_width / BOOK_ASPECT_RATIO)
    return [
        ((i % columns) * (cover_width + padding), (i // columns) * (cover_height + padding), cover_width, cover_height)
        for i in range(count)
    ]


def split_evenly(weights: list[float], rows: int) -> list[range]:
    """Split a sequence into runs, keeping its order, so that the heaviest run is as light as possible."""
    count = len(weights)
    sums = [0.0]
    for weight in weights:
        sums.append(sums[-1] + weight)
    # best[r][n]: (sum of squared run weights, start of the last run) for the first n items in r runs
    best = [[(math.inf, 0)] * (count + 1) for _ in range(rows + 1)]
    best[0][0] = (0.0, 0)
    for r in range(1, rows + 1):
        for n in range(r, count + 1):
            best[r][n] = min((best[r - 1][start][0] + (sums[n] - sums[start]) ** 2, start) for start in range(r - 1, n))
    runs, end = [], count
    for r in range(rows, 0, -1):
        start = best[r][end][1]
        runs.append(range(start, end))
        end = start
    return runs[::-1]


def rows_layout(sizes: list[tuple[int, int]], width: int, padding: int, rows: Optional[int] = None) -> list[Box]:
    """Rows that all fill the width, with every cover whole and in its own shape."""
    ratios = [w / h for w, h in sizes]

    def layout(row_count: int) -> list[Box]:
        boxes: list[Box] = []
        y = 0
        for run in split_evenly(ratios, row_count):
            height = (width - (len(run) - 1) * padding) / sum(ratios[i] for i in run)
            x = 0.0
            for i in run:
                # Round the edges rather than the widths, so the last cover ends exactly at the margin
                left, right = round(x), round(x + ratios[i] * height)
                boxes.append((left, y, right - left, round(height)))
                x += ratios[i] * height + padding
            y += round(height) + padding
        return boxes

    return layout(min(rows, len(sizes))) if rows else _nearest_to_banner(layout, len(sizes), width)


def pages_layout(
    sizes: list[tuple[int, int]],
    pages: list[Optional[int]],
    width: int,
    padding: int,
    rows: Optional[int] = None
) -> list[Box]:
    """
    Covers standing on shelves, each with an area in proportion to its page count.

    A book without a page count is drawn at the median size.
    """
    known = sorted(p for p in pages if p)
    median = known[len(known) // 2] if known else 1
    ratios = [w / h for w, h in sizes]
    # area = w * h = page count, so h = sqrt(pages / ratio), before scaling to fit
    heights = [math.sqrt((p or median) / ratio) for p, ratio in zip(pages, ratios)]
    widths = [h * ratio for h, ratio in zip(heights, ratios)]

    def layout(row_count: int) -> list[Box]:
        runs = split_evenly(widths, row_count)
        # One scale for every shelf, or areas could not be compared; the fullest shelf sets it
        scale = min((width - (len(run) - 1) * padding) / sum(widths[i] for i in run) for run in runs)
        boxes: list[Box] = []
        y = 0
        for run in runs:
            shelf = round(max(heights[i] for i in run) * scale)
            spare = width - sum(widths[i] for i in run) * scale
            gap = spare / (len(run) - 1) if len(run) > 1 else 0
            x = 0.0 if len(run) > 1 else spare / 2
            for i in run:
                w, h = round(widths[i] * scale), round(heights[i] * scale)
                boxes.append((round(x), y + shelf - h, w, h))
                x += widths[i] * scale + gap
            y += shelf + padding
        return boxes

    return layout(min(rows, len(sizes))) if rows else _nearest_to_banner(layout, len(sizes), width)


def _nearest_to_banner(layout, count: int, width: int) -> list[Box]:
    """The layout, over all row counts, whose shape is closest to a blog's wide feature image."""
    def distance(boxes: list[Box]) -> float:
        return abs(math.log(width / max(y + h for _, y, _, h in boxes) / BANNER_ASPECT_RATIO))

    return min((layout(rows) for rows in range(1, count + 1)), key=distance)


def generate_collage(
    books_with_covers: list[tuple[Book, Optional[Path]]],
    config: CollageConfig,
    output_path: Path
) -> tuple[Path, list[Book]]:
    """
    Generate a collage image from book cover images.

    Args:
        books_with_covers: List of (Book, cover_path) tuples. Path is None for missing covers.
        config: Collage configuration
        output_path: Where to save the output image

    Returns:
        Tuple of (output_path, failed_books) where failed_books is a list of
        books whose cover images existed but failed to load.
    """
    if not books_with_covers:
        raise ValueError("No books provided")

    bg_color = hex_to_rgb(config.background)

    # Load the covers. A placeholder stands in for one that is missing or broken.
    failed_to_load: list[Book] = []
    images: list[Image.Image] = []
    for book, cover_path in books_with_covers:
        image = None
        if cover_path is not None:
            try:
                with Image.open(cover_path) as cover:
                    image = cover.convert('RGB')
            except Exception:
                # Track books where image file exists but failed to load
                failed_to_load.append(book)
        images.append(image or create_placeholder(book, 400, 600, bg_color))

    # Work out where each cover goes, as (x, y, width, height) from the top left of the first
    sizes = [image.size for image in images]
    inner_width = config.width - (2 * config.margin)
    if config.layout == "grid":
        boxes = grid_layout(len(images), inner_width, config.columns, config.padding)
    elif config.layout == "rows":
        boxes = rows_layout(sizes, inner_width, config.padding, config.rows)
    elif config.layout == "pages":
        pages = [book.pages for book, _ in books_with_covers]
        boxes = pages_layout(sizes, pages, inner_width, config.padding, config.rows)
    else:
        raise ValueError(f"Unknown layout: {config.layout}")

    # Calculate title space if needed
    title_space = config.title_size + config.margin if config.title else 0

    if config.height:
        total_height = config.height
    else:
        content_height = max(y + height for _, y, _, height in boxes)
        total_height = content_height + (2 * config.margin) + title_space

    canvas = Image.new('RGB', (config.width, total_height), bg_color)

    top = config.margin + (title_space if config.title_position == "top" else 0)
    for image, (x, y, width, height) in zip(images, boxes):
        # Only the grid makes covers a shape that isn't their own
        canvas.paste(resize_and_crop(image, width, height), (config.margin + x, top + y))

    if config.layout == "pages":
        # A line under each row, so that covers of different heights look like books on a shelf
        light = sum(bg_color) > 382
        shelf_color = tuple(max(0, c - 50) if light else min(255, c + 50) for c in bg_color)
        draw = ImageDraw.Draw(canvas)
        for shelf in {y + height for _, y, _, height in boxes}:
            draw.rectangle((config.margin, top + shelf, config.width - config.margin - 1, top + shelf + 3), fill=shelf_color)

    # Add title if specified
    if config.title:
        draw = ImageDraw.Draw(canvas)

        # Try to use a nice font, fall back to default
        try:
            font = ImageFont.truetype("arial.ttf", config.title_size)
        except OSError:
            try:
                font = ImageFont.truetype("DejaVuSans.ttf", config.title_size)
            except OSError:
                font = ImageFont.load_default()

        title_color = hex_to_rgb(config.title_color)

        # Calculate title position
        bbox = draw.textbbox((0, 0), config.title, font=font)
        text_width = bbox[2] - bbox[0]
        text_x = (config.width - text_width) // 2

        if config.title_position == "top":
            text_y = config.margin
        else:
            text_y = total_height - config.margin - config.title_size

        draw.text((text_x, text_y), config.title, fill=title_color, font=font)

    # Save output - auto-detect format from extension
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.suffix.lower() in ('.jpg', '.jpeg'):
        canvas.save(output_path, 'JPEG', quality=90)
    else:
        canvas.save(output_path, 'PNG')

    return output_path, failed_to_load


def resize_to_max_height(image: Image.Image, max_height: int) -> Image.Image:
    """
    Resize image to fit within max_height while maintaining aspect ratio.

    Only resizes if the image is taller than max_height.
    Returns the image at original size if already smaller.
    """
    if image.mode != 'RGB':
        image = image.convert('RGB')

    width, height = image.size
    if height <= max_height:
        return image

    ratio = max_height / height
    new_width = int(width * ratio)

    return image.resize((new_width, max_height), Image.Resampling.LANCZOS)


def resize_and_crop(image: Image.Image, target_width: int, target_height: int) -> Image.Image:
    """
    Resize and crop an image to fit exact dimensions.
    Centers the crop to keep the most important part of the cover.
    """
    # Convert to RGB if necessary
    if image.mode != 'RGB':
        image = image.convert('RGB')

    img_width, img_height = image.size
    img_ratio = img_width / img_height
    target_ratio = target_width / target_height

    if img_ratio > target_ratio:
        # Image is wider than target - resize by height, crop width
        new_height = target_height
        new_width = int(new_height * img_ratio)
    else:
        # Image is taller than target - resize by width, crop height
        new_width = target_width
        new_height = int(new_width / img_ratio)

    # Resize
    resized = image.resize((new_width, new_height), Image.Resampling.LANCZOS)

    # Crop to center
    left = (new_width - target_width) // 2
    top = (new_height - target_height) // 2
    right = left + target_width
    bottom = top + target_height

    return resized.crop((left, top, right, bottom))
