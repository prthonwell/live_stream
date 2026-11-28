from pathlib import Path

from PIL import Image

SRC = Path(__file__).resolve().parents[1] / "public" / "bg"

# 3 rows × 5 images
ROW_NAMES = [
    ["1.jpg", "2.jpg", "3.jpg", "4.jpg", "5.jpg"],
    ["6.jpg", "7.jpg", "8.jpg", "9.jpg", "10.jpg"],
    ["wonder_earth.jpg", "avenger.jpg", "rick&mordy.jpg", "LYJ.jpg", "lucid.jpg"],
]

TARGET_H = 500
TILE_W = 340  # crop/pad so every cell same width → rows align
GAP = 10
ROW_OFFSET = 200
# second block (rows 3–5) reuses first three rows with an extra stagger
SECOND_BLOCK_EXTRA = 100


# If source aspect is within this ratio of the tile, stretch instead of heavy crop
STRETCH_ASPECT_SLACK = 0.12


def fit_tile(im: Image.Image, name: str) -> Image.Image:
    """Fill TILE_W×TARGET_H: cover + center-crop; mild stretch when aspect is close.

    Portrait/tall images → crop top/bottom. Landscape → crop left/right.
    Avoid letterboxing black bars.
    """
    w, h = im.size
    tile_aspect = TILE_W / TARGET_H
    src_aspect = w / h
    aspect_diff = abs(src_aspect - tile_aspect) / tile_aspect

    if aspect_diff <= STRETCH_ASPECT_SLACK:
        # Close enough: stretch to exact cell size
        out = im.resize((TILE_W, TARGET_H), Image.Resampling.LANCZOS)
        mode = "stretch"
    else:
        # Cover: scale so both sides >= tile, then center-crop
        scale = max(TILE_W / w, TARGET_H / h)
        nw = max(TILE_W, int(round(w * scale)))
        nh = max(TARGET_H, int(round(h * scale)))
        scaled = im.resize((nw, nh), Image.Resampling.LANCZOS)
        left = (nw - TILE_W) // 2
        top = (nh - TARGET_H) // 2
        out = scaled.crop((left, top, left + TILE_W, top + TARGET_H))
        mode = "crop-TB" if nh > TARGET_H and nw == TILE_W else ("crop-LR" if nw > TILE_W else "crop")

    print(f"{name}: {w}x{h} -> {TILE_W}x{TARGET_H} ({mode})")
    return out


def build_row(tiles: list[Image.Image]) -> Image.Image:
    total_w = TILE_W * len(tiles) + GAP * len(tiles)
    row = Image.new("RGB", (total_w, TARGET_H), (0, 0, 0))
    x = 0
    for tile in tiles:
        row.paste(tile, (x, 0))
        x += TILE_W + GAP
    return row


def paste_shifted(canvas: Image.Image, row: Image.Image, y: int, offset: int) -> None:
    w = row.width
    ox = offset % w
    left = row.crop((ox, 0, w, TARGET_H))
    right = row.crop((0, 0, ox, TARGET_H))
    canvas.paste(left, (0, y))
    if right.width:
        canvas.paste(right, (left.width, y))


def main() -> None:
    base_rows: list[Image.Image] = []
    for names in ROW_NAMES:
        tiles = [fit_tile(Image.open(SRC / n).convert("RGB"), n) for n in names]
        base_rows.append(build_row(tiles))

    row_w = base_rows[0].width
    assert all(r.width == row_w for r in base_rows)

    # 6 rows: [0,1,2] then [0,1,2] again with extra offset
    layout = [
        (0, 0 * ROW_OFFSET),
        (1, 1 * ROW_OFFSET),
        (2, 2 * ROW_OFFSET),
        (0, 0 * ROW_OFFSET + SECOND_BLOCK_EXTRA),
        (1, 1 * ROW_OFFSET + SECOND_BLOCK_EXTRA),
        (2, 2 * ROW_OFFSET + SECOND_BLOCK_EXTRA),
    ]

    rows_n = len(layout)
    wall_h = TARGET_H * rows_n + GAP * (rows_n - 1)
    wall = Image.new("RGB", (row_w, wall_h), (0, 0, 0))

    for i, (src_i, offset) in enumerate(layout):
        y = i * (TARGET_H + GAP)
        paste_shifted(wall, base_rows[src_i], y, offset)
        print(f"row {i}: content=row{src_i} offset={offset}px y={y}")

    out = SRC / "strip.jpg"
    wall.save(out, "JPEG", quality=85, optimize=True)
    print(f"wall: {wall.size} -> {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
