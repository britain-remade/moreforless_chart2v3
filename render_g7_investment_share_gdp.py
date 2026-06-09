from __future__ import annotations

import csv
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


CHART_DIR = Path(__file__).resolve().parent
ENERGY_DIR = CHART_DIR.parents[1]

DATA_PATH = CHART_DIR / "data-sdzNq.csv"
BRM_LOGO_PATH = CHART_DIR / "assets" / "brm-logo.png"
CBP_LOGO_PATH = CHART_DIR / "assets" / "cbp-logo-compact.png"
FONT_DIR = ENERGY_DIR / "brand-assets" / "fonts"

OUTPUT_WITH_LOGOS = CHART_DIR / "g7-investment-share-gdp-with-logos.png"
OUTPUT_NO_LOGOS = CHART_DIR / "g7-investment-share-gdp-no-logos.png"

CANVAS_W = 1800
CANVAS_H_WITH_LOGOS = 690
CANVAS_H_NO_LOGOS = 650

BR_BLUE = "#2161FF"
BR_RED = "#E8000D"
BR_NAVY = "#000032"
BR_BLACK = "#111111"
BR_WHITE = "#FFFFFF"
TEXT_GREY = "#5B5F69"
GRID_GREY = "#D9DDE6"
MUTED_BLUE = "#DCE7FF"

FONT_FILES = {
    "heavy": FONT_DIR / "FSElliot-Heavy.otf",
    "bold": FONT_DIR / "FSElliot-Bold.otf",
    "regular": FONT_DIR / "FSElliot.otf",
    "italic": FONT_DIR / "FSElliot-Italic.otf",
}


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_FILES[weight]), size)


def text_bbox(font_obj: ImageFont.FreeTypeFont, text: str) -> tuple[int, int, int, int]:
    return font_obj.getbbox(text)


def text_size(font_obj: ImageFont.FreeTypeFont, text: str) -> tuple[int, int]:
    bbox = text_bbox(font_obj, text)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def draw_text_from_top(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    text: str,
    font_obj: ImageFont.FreeTypeFont,
    fill: str,
    anchor: str = "la",
) -> None:
    bbox = text_bbox(font_obj, text)
    width = bbox[2] - bbox[0]
    if anchor == "ra":
        x -= width
    elif anchor == "ca":
        x -= width / 2
    draw.text((x - bbox[0], y - bbox[1]), text, font=font_obj, fill=fill)


def wrap_text(text: str, font_obj: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        if text_size(font_obj, trial)[0] <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def clean_country(raw: str) -> str:
    return re.sub(r"<[^>]+>", "", raw).strip()


def load_rows() -> list[dict[str, float | str | bool]]:
    rows: list[dict[str, float | str | bool]] = []
    with DATA_PATH.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            country = clean_country(row["Country"])
            rows.append(
                {
                    "country": country,
                    "value": float(row["Total GFCF % GDP"]),
                    "is_oecd": "OECD" in country,
                }
            )
    return sorted(rows, key=lambda item: float(item["value"]), reverse=True)


def non_white_bbox(image: Image.Image) -> tuple[int, int, int, int] | None:
    pixels = image.convert("RGBA")
    xs: list[int] = []
    ys: list[int] = []
    for y in range(pixels.height):
        for x in range(pixels.width):
            r, g, b, alpha = pixels.getpixel((x, y))
            if alpha > 0 and min(r, g, b) < 245:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def paste_logos(canvas: Image.Image, logo_center_y: int) -> None:
    cbp_logo = Image.open(CBP_LOGO_PATH).convert("RGBA")
    brm_logo = Image.open(BRM_LOGO_PATH).convert("RGBA")

    cbp_bbox = non_white_bbox(cbp_logo)
    if cbp_bbox:
        cbp_logo = cbp_logo.crop(cbp_bbox)

    cbp_target_w = 230
    cbp_scale = cbp_target_w / cbp_logo.width
    cbp_resized = cbp_logo.resize((cbp_target_w, int(cbp_logo.height * cbp_scale)), Image.LANCZOS)

    brm_target_w = 205
    brm_scale = brm_target_w / brm_logo.width
    brm_resized = brm_logo.resize((brm_target_w, int(brm_logo.height * brm_scale)), Image.LANCZOS)

    brm_x = CANVAS_W - brm_resized.width - 72
    brm_y = int(logo_center_y - brm_resized.height / 2)
    cbp_x = brm_x - cbp_resized.width - 56
    cbp_y = int(logo_center_y - cbp_resized.height / 2)
    canvas.alpha_composite(cbp_resized, (cbp_x, cbp_y))
    canvas.alpha_composite(brm_resized, (brm_x, brm_y))


def render(include_logos: bool, output_path: Path) -> None:
    rows = load_rows()
    g7_values = [float(row["value"]) for row in rows if not bool(row["is_oecd"])]
    g7_average = sum(g7_values) / len(g7_values)

    canvas_h = CANVAS_H_WITH_LOGOS if include_logos else CANVAS_H_NO_LOGOS
    canvas = Image.new("RGBA", (CANVAS_W, canvas_h), BR_WHITE)
    draw = ImageDraw.Draw(canvas)

    fonts = {
        "title": font("heavy", 44),
        "subtitle": font("regular", 22),
        "tick": font("regular", 16),
        "label": font("regular", 18),
        "label_bold": font("bold", 18),
        "value": font("bold", 17),
        "note": font("italic", 16),
        "source": font("regular", 15),
        "average": font("regular", 15),
    }

    title = "UK ranks last among G7 economies on total investment"
    subtitle = "Total gross fixed capital formation as a share of GDP (2015 to 2023 average)"
    note = (
        "G7 average is the mean of the seven G7 economies; OECD average is the simple mean across "
        "37 OECD members (Iceland excluded for data availability)"
    )
    source = "Source: OECD national accounts (total economy GFCF, sector S1, asset N11G) via OECD gfcf_sector dataset."

    draw_text_from_top(draw, 72, 50, title, fonts["title"], BR_BLACK)
    draw_text_from_top(draw, 72, 105, subtitle, fonts["subtitle"], BR_BLACK)

    plot_left = 260
    plot_right = 1690
    plot_top = 178
    bar_h = 28
    row_gap = 12
    plot_h = len(rows) * bar_h + (len(rows) - 1) * row_gap
    plot_bottom = plot_top + plot_h
    plot_w = plot_right - plot_left
    x_max = 27.0

    def map_x(value: float) -> float:
        return plot_left + (value / x_max) * plot_w

    for tick in range(0, 28):
        x = map_x(float(tick))
        draw.line((x, plot_top - 8, x, plot_bottom + 5), fill=GRID_GREY, width=1)
        if tick % 2 == 0:
            anchor = "la" if tick == 0 else "ca"
            draw_text_from_top(draw, x, plot_top - 34, f"{tick:.1f}%", fonts["tick"], TEXT_GREY, anchor=anchor)

    g7_x = map_x(g7_average)
    dash_y = plot_top - 8
    while dash_y < plot_bottom + 5:
        draw.line((g7_x, dash_y, g7_x, min(dash_y + 10, plot_bottom + 5)), fill=BR_NAVY, width=2)
        dash_y += 17
    draw_text_from_top(draw, g7_x + 8, plot_bottom + 12, "G7 average", fonts["average"], BR_NAVY)

    for index, row in enumerate(rows):
        country = str(row["country"])
        value = float(row["value"])
        is_uk = country == "United Kingdom"
        is_oecd = bool(row["is_oecd"])
        y = plot_top + index * (bar_h + row_gap)
        x1 = map_x(value)

        if is_uk:
            bar_color = BR_BLUE
            label_font = fonts["label_bold"]
            label_color = BR_BLUE
            value_color = BR_WHITE
        else:
            bar_color = MUTED_BLUE
            label_font = fonts["label_bold"] if is_oecd else fonts["label"]
            label_color = BR_NAVY
            value_color = BR_NAVY

        label_y = y + (bar_h - text_size(label_font, country)[1]) / 2
        draw_text_from_top(draw, plot_left - 20, label_y, country, label_font, label_color, anchor="ra")
        draw.rectangle((plot_left, y, x1, y + bar_h), fill=bar_color)

        value_label = f"{value:.1f}%"
        value_w = text_size(fonts["value"], value_label)[0]
        if x1 - plot_left > value_w + 20:
            value_x = x1 - 9
            anchor = "ra"
        else:
            value_x = x1 + 8
            anchor = "la"
            value_color = BR_NAVY
        draw_text_from_top(
            draw,
            value_x,
            y + (bar_h - text_size(fonts["value"], value_label)[1]) / 2,
            value_label,
            fonts["value"],
            value_color,
            anchor=anchor,
        )

    footer_y = plot_bottom + 46
    note_max_w = 1160 if include_logos else 1540
    for line_index, line in enumerate(wrap_text(note, fonts["note"], note_max_w)):
        draw_text_from_top(draw, 72, footer_y + line_index * 21, line, fonts["note"], TEXT_GREY)
    source_y = footer_y + 48
    source_max_w = 1160 if include_logos else 1540
    for line_index, line in enumerate(wrap_text(source, fonts["source"], source_max_w)):
        draw_text_from_top(draw, 72, source_y + line_index * 20, line, fonts["source"], TEXT_GREY)

    if include_logos:
        paste_logos(canvas, logo_center_y=source_y + 20)

    canvas.convert("RGB").save(output_path, quality=95)


if __name__ == "__main__":
    render(include_logos=True, output_path=OUTPUT_WITH_LOGOS)
    render(include_logos=False, output_path=OUTPUT_NO_LOGOS)
