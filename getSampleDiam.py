import os
import re
import json
import sys
from PIL import Image
import pytesseract
import threading
import tkinter as tk
from tkinter import ttk

# === Get image folder path from command-line argument ===
if len(sys.argv) < 2:
    print("Usage: python getSampleDiam.py <image_folder_path>")
    sys.exit(1)

image_folder_path = sys.argv[1]
# Always use sample_info.json in the Reports folder next to the image folder
reports_folder = os.path.join(os.path.dirname(os.path.dirname(image_folder_path)), 'Reports')
os.makedirs(reports_folder, exist_ok=True)
json_path = os.path.join(reports_folder, 'sample_info.json')
crop_box = (1480, 296, 1528, 318)

# === Load JSON ===
if os.path.exists(json_path):
    with open(json_path, "r") as f:
        try:
            sample_data = json.load(f)
        except Exception:
            sample_data = {}
else:
    sample_data = {}

# === Track samples found in the folder ===
found_samples = set()
updated = False

# === Tkinter Progress Window ===
class ProgressWindow:
    def __init__(self, total):
        self.root = tk.Tk()
        self.root.title("Processing Images...")
        self.root.geometry("400x300")
        self.progress = ttk.Progressbar(self.root, length=350, mode='determinate', maximum=total)
        self.progress.pack(pady=20)
        self.text = tk.Text(self.root, height=10, width=45, state='disabled')
        self.text.pack(pady=10)
        self.status = tk.Label(self.root, text="Starting...")
        self.status.pack(pady=5)
        self.root.protocol("WM_DELETE_WINDOW", lambda: None)  # Disable close button

    def update(self, idx, filename, diameter):
        self.progress['value'] = idx + 1
        self.status.config(text=f"Processing: {filename}")
        self.text.config(state='normal')
        self.text.insert('end', f"{filename}: {diameter}\n")
        self.text.see('end')
        self.text.config(state='disabled')
        self.root.update_idletasks()

    def finish(self):
        self.status.config(text="Done!")
        self.root.after(1000, self.root.destroy)

# === Process images with progress window ===
image_files = [f for f in os.listdir(image_folder_path) if re.match(r"sample \d+ image \d+\.png", f.lower())]
progress_win = ProgressWindow(len(image_files))

def process_images():
    global updated
    idx = 0
    for filename in image_files:
        match = re.search(r"sample (\d+)", filename.lower())
        if not match:
            continue
        sample_id = f"sample_{match.group(1)}"
        found_samples.add(sample_id)
        full_path = os.path.join(image_folder_path, filename)
        img = Image.open(full_path)
        cropped = img.crop(crop_box)
        text = pytesseract.image_to_string(cropped, config='--psm 7')
        match_diameter = re.search(r"\d+\.\d+|\d+", text)
        if not match_diameter:
            progress_win.update(idx, filename, "No diameter found")
            idx += 1
            continue
        diameter = float(match_diameter.group())
        # --- Merge with existing sample data, only update diameter ---
        if sample_id not in sample_data:
            sample_data[sample_id] = {"diameter": diameter, "images": {}}
        else:
            sample_data[sample_id]["diameter"] = diameter
            # Preserve all other fields (like images, squares, type, etc.)
        updated = True
        progress_win.update(idx, filename, diameter)
        idx += 1
    # === Remove samples that don't exist in folder ===
    existing_samples = set(sample_data.keys())
    missing_samples = existing_samples - found_samples
    for sample_id in missing_samples:
        del sample_data[sample_id]
        updated = True
    # === Save JSON ===
    if updated:
        with open(json_path, "w") as f:
            json.dump(sample_data, f, indent=2)
    progress_win.finish()

thread = threading.Thread(target=process_images)
thread.start()
progress_win.root.mainloop()
