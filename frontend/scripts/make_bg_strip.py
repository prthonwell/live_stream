from pathlib import Path

from PIL import Image

SRC = Path(__file__).resolve().parents[1] / "public" / "bg"
NAMES = [
    "wonder_earth.jpg",
    "avenger.jpg",
    "rick&mordy.jpg",
    "LYJ.jpg",
    "lucid.jpg",
]
TARGET_H = 500
GAP = 10
ROWS = 5
ROW_OFFSET = 200


def build_row(imgs: list[Image.Image]) -> Image.Image:
    total_w = sum(im.width for im in imgs) + GAP * len(imgs)
    row = Image.new("RGB", (total_w, TARGET_H), (0, 0, 0))
    x = 0
    for im in imgs:
        row.paste(im, (x, 0))
        x += im.width + GAP
    return row


def paste_shifted(canvas: Image.Image, row: Image.Image, y: int, offset: int) -> None:
    """Shift row right by offset with wrap, so all rows share the same width."""
    w = row.width
    ox = offset % w
    left = row.crop((ox, 0, w, TARGET_H))
    right = row.crop((0, 0, ox, TARGET_H))
    canvas.paste(left, (0, y))
    if right.width:
        canvas.paste(right, (left.width, y))


def main() -> None:
    imgs: list[Image.Image] = []
    for name in NAMES:
        path = SRC / name
        im = Image.open(path).convert("RGB")
        w, h = im.size
        new_w = max(1, int(round(w * (TARGET_H / h))))
        im = im.resize((new_w, TARGET_H), Image.Resampling.LANCZOS)
        imgs.append(im)
        print(f"{name}: {w}x{h} -> {new_w}x{TARGET_H}")

    row = build_row(imgs)
    wall_h = TARGET_H * ROWS + GAP * (ROWS - 1)
    wall = Image.new("RGB", (row.width, wall_h), (0, 0, 0))

    for i in range(ROWS):
        y = i * (TARGET_H + GAP)
        paste_shifted(wall, row, y, i * ROW_OFFSET)
        print(f"row {i}: offset={i * ROW_OFFSET}px y={y}")

    out = SRC / "strip.jpg"
    wall.save(out, "JPEG", quality=85, optimize=True)
    print(f"wall: {wall.size} -> {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
