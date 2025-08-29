import cv2
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import os
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--input", required=True)
parser.add_argument("--output", required=True)
parser.add_argument("--show_mm2", type=int, default=1)
parser.add_argument("--surface", default="")
parser.add_argument("--lump", default="")
parser.add_argument("--diameter", default="")
parser.add_argument("--diamtext", default="")
parser.add_argument("--avg", default="")
parser.add_argument("--setpoint", default="")
parser.add_argument("--size", default="")
parser.add_argument("--digit_folder", default="digits")
parser.add_argument("--start_x", type=int, default=1101)
parser.add_argument("--start_y", type=int, default=927)
args = parser.parse_args()

img_cv2 = cv2.imread(args.input)
img_pil = Image.fromarray(cv2.cvtColor(img_cv2, cv2.COLOR_BGR2RGB))
draw = ImageDraw.Draw(img_pil)

font_path = "segoeui.ttf"
font_diam = ImageFont.truetype(font_path, 20)
font_path_bold = "segoeuib.ttf"
font_defect = ImageFont.truetype(font_path_bold, 15)

# Setpoint
if args.setpoint.strip() != "":
    setpoint_pos = (1481, 290)
    draw.rectangle([1478, 298, 1538, 319], fill="#202225")
    draw.text(setpoint_pos, args.setpoint, font=ImageFont.truetype(font_path, 21), fill="#6D6D6D")

# Average
if args.avg.strip() != "":
    draw.rectangle([1478, 333, 1588, 378], fill="#35383e")
    draw.text((1479, 329), args.avg, font=ImageFont.truetype(font_path, 33), fill="#F79520")

# Defect counters

defect_counter_values = []
y = 215
if args.surface.strip() != "":
    defect_counter_values.append((args.surface, 1377))
if args.lump.strip() != "":
    defect_counter_values.append((args.lump, 1470))
if args.diameter.strip() != "":
    defect_counter_values.append((args.diameter, 1600))
if all(x.strip().isdigit() for x in [args.surface, args.lump, args.diameter]):
    total = int(args.surface) + int(args.lump) + int(args.diameter)
    defect_counter_values.append((str(total), 1705))

for text, x in defect_counter_values:
    draw.rectangle([x - 5, y, x + 25, y + 29], fill="#35383e")
    draw.text((x, y), text, font=font_defect, fill=(247, 149, 32))

# Digit rendering for size
if args.size.strip() != "":
    digit_path = args.digit_folder + "/"
    start_x, start_y = args.start_x, args.start_y
    char_to_file = {
        "0": "zero.png", "1": "one.png", "2": "two.png", "3": "three.png",
        "4": "four.png", "5": "five.png", "6": "six.png", "7": "seven.png",
        "8": "eight.png", "9": "nine.png", ".": "decimal.png", "*": "space.png"
    }
    digit_images = {c: Image.open(os.path.join(digit_path, f)).convert("RGBA") for c, f in char_to_file.items()}

    added_value = 25
    if start_x == 1101:
        added_value = 17

    draw.rectangle([start_x - 2, start_y - 5, start_x + 150, start_y + added_value], fill="#FFFFFF")
    x = start_x
    for char in args.size:
        if char in digit_images:
            digit_img = digit_images[char]
            img_pil.paste(digit_img, (x, start_y), digit_img)
            x += digit_img.width + 1

    mm_img = Image.open(os.path.join(digit_path, "square.png" if args.show_mm2 else "normal.png")).convert("RGBA")
    img_pil.paste(mm_img, (x+10, start_y), mm_img)

# Diam text
if args.diamtext.strip() != "":
    draw.rectangle([1488, 571, 1564, 598], fill="#35383e")
    draw.text((1492, 575), args.diamtext, font=font_diam, fill="#F79520")

final_img = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
cv2.imwrite(args.output, final_img)
