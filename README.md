# Book Cover Collage Generator

Generate a collage image of book covers from your Goodreads library export.

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Basic Usage

```bash
# Generate collage for books read in 2024
python -m covergen generate goodreads_library_export.csv --year 2024 -o 2024-reading.png
```

### With Styling Options

```bash
python -m covergen generate goodreads_library_export.csv --year 2024 -o 2024-reading.png \
  --background "#1a1a2e" \
  --columns 7 \
  --padding 20
```

### With Title Overlay

```bash
python -m covergen generate goodreads_library_export.csv --year 2024 -o 2024-reading.png \
  --title "2024: My Year in Reading" \
  --title-color "#ffffff" \
  --background "#1a1a2e"
```

### Layouts

| `--layout` | What it does |
|------------|--------------|
| `grid` | Equal 2:3 boxes in `--columns` columns. Covers of another shape are cropped to fit. |
| `rows` | Every cover whole, in rows that all fill the width, so there is no gap at the end. |
| `pages` | Every cover whole, standing on shelves, with an area in proportion to its page count. |

Covers are in the order the books were finished. `rows` and `pages` choose how many rows make a wide feature image; `--rows` overrides that.

```bash
python -m covergen generate goodreads_library_export.csv --year 2025 -o 2025-reading.jpg --layout pages --padding 40
```

### All Options

| Option | Description | Default |
|--------|-------------|---------|
| `--year` | Filter to books finished in this year | (all books) |
| `-o, --output` | Output image path | `collage.png` |
| `--width` | Image width in pixels | `1440` |
| `--height` | Image height (auto if omitted) | auto |
| `--layout` | `grid`, `rows` or `pages` | `grid` |
| `--columns` | Number of columns (`grid`) | `7` |
| `--rows` | Number of rows (`rows`, `pages`) | automatic |
| `--padding` | Padding between covers (px) | `20` |
| `--margin` | Outer margin (px) | `40` |
| `--background` | Background color (hex) | `#ffffff` |
| `--title` | Title text overlay | (none) |
| `--title-color` | Title text color | `#000000` |
| `--title-position` | `top` or `bottom` | `top` |
| `--title-size` | Font size | `48` |

### Output Format

The output format is auto-detected from the file extension:

- **`.jpg` / `.jpeg`** - Saves as JPEG (quality 90). Recommended for web use—produces files 10-20x smaller than PNG with no visible quality loss.
- **`.png`** - Saves as PNG (lossless). Use if you need transparency support or lossless quality.

```bash
# Recommended: Use JPG for smaller file sizes (typically 200-500KB vs 3-5MB)
python -m covergen generate books.csv --year 2024 -o 2024-reading.jpg

# PNG if you need lossless
python -m covergen generate books.csv --year 2024 -o 2024-reading.png
```

## Exporting from Goodreads

1. Go to [Goodreads](https://www.goodreads.com) and sign in
2. Navigate to **My Books**
3. Click **Import and Export** (in the left sidebar)
4. Click **Export Library**
5. Download the CSV file

## Manually Adding Missing Covers

Some books may not have covers available through Open Library or Google Books APIs (e.g., Audible Originals, very new releases, or obscure titles). Missing covers appear as placeholders showing the book title and author.

Use the `cache-add` command to manually add covers:

```bash
# Add from a URL
python -m covergen cache-add \
  --title "The Debutante" \
  --author "Jon Ronson" \
  --url "https://example.com/cover.jpg"

# Add from a local file
python -m covergen cache-add \
  --title "The Debutante" \
  --author "Jon Ronson" \
  --file ~/Downloads/cover.jpg

# If the book has an ISBN (uses ISBN as cache key)
python -m covergen cache-add \
  --title "Some Book" \
  --author "Some Author" \
  --isbn "9780593446591" \
  --url "https://example.com/cover.jpg"
```

**Important:** The `--title` and `--author` values must match exactly how they appear in your Goodreads CSV export.

The command will:
- Download/copy the image to the cache with the correct filename
- Validate that it's a valid image file
- Warn if the image is smaller than 200x200px

After adding the cover, re-run the `generate` command and it will use your manually added cover.

## Exporting Individual Thumbnails

For blog posts where you want individual book cover images alongside your reviews, use the `export-thumbnails` command:

```bash
# Export thumbnails for 2024 books (default max height: 600px)
python -m covergen export-thumbnails goodreads.csv --year 2024 -o covers-2024/

# Custom max height
python -m covergen export-thumbnails goodreads.csv --year 2024 --max-height 400

# PNG format instead of JPEG
python -m covergen export-thumbnails goodreads.csv --year 2024 --format png
```

### Thumbnail Options

| Option | Description | Default |
|--------|-------------|---------|
| `-o, --output-dir` | Output directory | `thumbnails` |
| `--year` | Filter to books finished in this year | (all books) |
| `--max-height` | Maximum height in pixels (width scales proportionally) | `600` |
| `--format` | Output format (`jpg` or `png`) | `jpg` |
| `--quality` | JPEG quality (1-100) | `90` |

Thumbnails are named using the format `{isbn}-{title}.jpg` (e.g., `9780593135204-the-great-gatsby.jpg`) for easy browsing.

## How It Works

The tool tries multiple sources to find book covers:

1. **Open Library** - Uses ISBN to fetch covers (free, no API key)
2. **Google Books** - Falls back to ISBN search, then title+author search

Covers are cached in `covers_cache/` to avoid re-downloading on subsequent runs. Both `generate` and `export-thumbnails` share the same cache, so running both commands only downloads each cover once.
