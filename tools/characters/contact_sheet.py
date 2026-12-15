"""Labelled contact sheet: contact_sheet.py OUT.png "image.png|label" ... (needs Pillow)."""
import sys

from PIL import Image, ImageDraw, ImageFont

COLS, W, H, LABEL = 5, 256, 384, 34  # H is recomputed from the first image


def main():
    global W, H
    out, items = sys.argv[1], [a.split("|", 1) for a in sys.argv[2:]]
    with Image.open(items[0][0]) as first:  # cells follow the images' aspect (portrait or landscape)
        H = round(W * first.height / first.width)
    rows = (len(items) + COLS - 1) // COLS
    sheet = Image.new("RGB", (COLS * W, rows * (H + LABEL)), "white")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=18)
    for i, (path, label) in enumerate(items):
        x, y = (i % COLS) * W, (i // COLS) * (H + LABEL)
        sheet.paste(Image.open(path).convert("RGB").resize((W, H), Image.LANCZOS), (x, y))
        while draw.textlength(label, font=font) > W - 12:  # keep long titles inside their cell
            label = label[:-2] + "…"
        draw.text((x + 8, y + H + 7), label, fill="black", font=font)
    sheet.save(out)


if __name__ == "__main__":
    main()
