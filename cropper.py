import tkinter as tk
from tkinter import messagebox, filedialog
from PIL import Image, ImageTk
import os
import sys
import cv2
import numpy as np
from tkinter.simpledialog import askstring
import requests
import tempfile

# ---------------- CONFIG ----------------
# Discord configuration
DISCORD_TOKEN = 'MTM5NzU5Nzg1NjkzNTcxMDc2MA.GEtm3i.wMqmt--ewiAo96yn0zAkrAH8ePblfw7ihxihPU'
DISCORD_API_BASE = 'https://discord.com/api/v10'
DISCORD_CHANNEL_ID = '1331338139406569568'
# ---------------------------------------

def order_points(pts):
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect

def crop_min_area_rect(img, rect):
    box = cv2.boxPoints(rect)
    box = np.array(box, dtype="float32")
    box = order_points(box)
    (tl, tr, br, bl) = box
    widthA = float(np.linalg.norm(br - bl))
    widthB = float(np.linalg.norm(tr - tl))
    maxWidth = int(max(widthA, widthB))
    heightA = float(np.linalg.norm(tr - br))
    heightB = float(np.linalg.norm(tl - bl))
    maxHeight = int(max(heightA, heightB))
    dst = np.array([
        [0, 0],
        [maxWidth - 1, 0],
        [maxWidth - 1, maxHeight - 1],
        [0, maxHeight - 1]
    ], dtype="float32")
    M = cv2.getPerspectiveTransform(box, dst)
    warped = cv2.warpPerspective(img, M, (maxWidth, maxHeight))
    return warped

class CableCropperGUI:
    def __init__(self, master):
        self.master = master
        self.master.title("Cable Cropper")
        self.image_paths = []
        self.current_index = 0
        self.original_image = None
        self.display_image = None
        self.base_image = None
        self.tk_image = None
        self.rect = None
        self.start_x = None
        self.start_y = None
        self.crop_box = None
        self.save_count = 1
        self.debounce_after_id = None
        self.cropping_locked = False
        self.preview_size = (400, 300)
        self.preview_base_image = None
        self.preview_base_cv = None
        self.bg_color = "#1E1E2F"
        self.primary_color = "#007ACC"
        self.accent_color = "#FFA000"
        self.text_color = "#FFFFFF"
        self.highlight_color = self.accent_color

        if len(sys.argv) >= 3:
            user = sys.argv[1]
            project = sys.argv[2]
        else:
            messagebox.showerror("Missing Info", "User and project must be provided by the main app.")
            master.after(100, master.destroy)
            return

        self.save_dir = os.path.join(
            r"Z:\\Engineering\\Vision Systems\\Vision Coops",
            user,
            "Todo",
            project,
            "Images",
            "Cable Images"
        )
        os.makedirs(self.save_dir, exist_ok=True)
        self.current_angle = 0
        self.load_image_called = False

        master.configure(bg=self.bg_color)
        # Buttons row
        btn_row = tk.Frame(master, bg=self.bg_color)
        btn_row.pack(pady=(10, 0))
        self.select_downloads_btn = tk.Button(
            btn_row,
            text="Select from Downloads",
            command=self.select_images_from_downloads,
            bg=self.primary_color,
            fg=self.text_color,
            activebackground=self.accent_color,
            activeforeground=self.text_color,
            font=("Segoe UI", 11, "bold"),
            bd=0,
            highlightthickness=0
        )
        self.select_downloads_btn.pack(side=tk.LEFT, padx=8)

        self.discord_btn = tk.Button(
            btn_row,
            text="Discord",
            command=self.load_from_discord,
            bg=self.primary_color,
            fg=self.text_color,
            activebackground=self.accent_color,
            activeforeground=self.text_color,
            font=("Segoe UI", 11, "bold"),
            bd=0,
            highlightthickness=0
        )
        self.discord_btn.pack(side=tk.LEFT, padx=8)

        self.canvas = tk.Canvas(master, width=800, height=600, cursor="cross",
                                bg=self.bg_color, highlightthickness=0)
        self.canvas.pack(padx=10, pady=10)

        self.slider = tk.Scale(master, from_=-180, to=180, orient=tk.HORIZONTAL, label="Manual Rotation (degrees)",
                               command=self.on_slider, bg=self.bg_color, fg=self.text_color,
                               troughcolor=self.primary_color, highlightthickness=0,
                               font=("Segoe UI", 10, "bold"), length=600)
        self.slider.pack(fill=tk.X, padx=40, pady=(0, 10))

        self.loading_label = tk.Label(master, text="Loading...", font=("Segoe UI", 16, "bold"),
                                      bg=self.bg_color, fg=self.accent_color)
        self.loading_label.place(relx=0.5, rely=0.5, anchor="center")

        master.after(100, self.remove_loading_label)

        self.canvas.bind("<ButtonPress-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        master.bind('<Return>', lambda event: self.save_crop())
        self._return_binding = True

    def remove_loading_label(self):
        self.loading_label.destroy()

    def select_images_from_downloads(self):
        # Use file dialog to select multiple images from the user's Downloads folder
        filetypes = [
            ("Image files", "*.jpg *.jpeg *.png *.bmp *.tiff *.tif"),
            ("JPEG files", "*.jpg *.jpeg"),
            ("PNG files", "*.png"),
            ("All files", "*.*")
        ]
        downloads_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        image_paths = filedialog.askopenfilenames(
            title="Select Images to Crop",
            filetypes=filetypes,
            initialdir=downloads_dir if os.path.isdir(downloads_dir) else None
        )
        if image_paths:
            self.image_paths = list(image_paths)
            self.current_index = 0
            self.save_count = 1
            self.load_image()

    def load_from_discord(self):
        try:
            headers = {"Authorization": f"Bot {DISCORD_TOKEN}"}
            url = f"{DISCORD_API_BASE}/channels/{DISCORD_CHANNEL_ID}/messages?limit=1"
            resp = requests.get(url, headers=headers, timeout=15)
            if resp.status_code != 200:
                messagebox.showerror("Discord Error", f"Failed to fetch messages: {resp.status_code} {resp.text}")
                return
            messages = resp.json()
            if not messages:
                messagebox.showwarning("Discord", "No messages found in the channel.")
                return
            msg = messages[0]
            attachments = msg.get("attachments", [])
            image_items = []
            for a in attachments:
                url = a.get("url")
                filename = a.get("filename", "")
                content_type = a.get("content_type", "")
                attach_id = a.get("id")
                if not url:
                    continue
                if (content_type and content_type.startswith("image/")) or filename.lower().endswith((".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tiff", ".tif")):
                    image_items.append((url, filename, attach_id))
            if not image_items:
                messagebox.showwarning("Discord", "Latest message has no image attachments.")
                return
            temp_dir = tempfile.mkdtemp(prefix="cropper_discord_")
            downloaded_paths = []
            for idx, (url, filename, attach_id) in enumerate(image_items):
                try:
                    r = requests.get(url, headers=headers, timeout=30)
                    if r.status_code == 200:
                        # Ensure a unique filename per attachment
                        base_name = filename or os.path.basename(url.split('?')[0]) or 'image.jpg'
                        prefix = str(attach_id) if attach_id else f"{idx:03d}"
                        unique_name = f"{prefix}_{base_name}"
                        local_path = os.path.join(temp_dir, unique_name)
                        with open(local_path, 'wb') as f:
                            f.write(r.content)
                        downloaded_paths.append(local_path)
                except Exception:
                    continue
            if not downloaded_paths:
                messagebox.showerror("Discord", "Failed to download image attachments.")
                return
            self.image_paths = downloaded_paths
            self.current_index = 0
            self.save_count = 1
            self.load_image()
        except Exception as e:
            messagebox.showerror("Discord Error", str(e))

    def load_image(self):
        if self.current_index >= len(self.image_paths):
            self.master.destroy()
            return
        path = self.image_paths[self.current_index]
        self.original_image = Image.open(path).convert("RGB")
        self.base_image = self.original_image.copy()
        self.display_image = self.base_image.copy()
        self.current_angle = 0
        self.slider.set(0)

        preview = self.base_image.copy()
        preview.thumbnail(self.preview_size)
        self.preview_base_image = preview
        self.preview_base_cv = cv2.cvtColor(np.array(preview), cv2.COLOR_RGB2BGR)

        self.crop_box = None
        if self.rect is not None:
            self.canvas.delete(self.rect)
            self.rect = None
        self.show_image(self.display_image)
        self.load_image_called = True

    def show_image(self, img):
        canvas_w, canvas_h = 800, 600
        img = img.copy()
        img_w, img_h = img.size
        scale = min(canvas_w / img_w, canvas_h / img_h)
        new_w, new_h = int(img_w * scale), int(img_h * scale)
        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        self.tk_image = ImageTk.PhotoImage(img)
        self.canvas.config(width=canvas_w, height=canvas_h)
        self.canvas.delete("all")
        x = (canvas_w - new_w) // 2
        y = (canvas_h - new_h) // 2
        self.canvas.create_image(x, y, anchor=tk.NW, image=self.tk_image)
        if self.crop_box:
            x0, y0, x1, y1 = self.crop_box
            box_scale_x = new_w / img_w
            box_scale_y = new_h / img_h
            self.canvas.create_rectangle(
                int(x0 * box_scale_x) + x, int(y0 * box_scale_y) + y,
                int(x1 * box_scale_x) + x, int(y1 * box_scale_y) + y,
                outline=self.highlight_color, width=2
            )

    def on_mouse_down(self, event):
        self.start_x = event.x
        self.start_y = event.y
        self.rect = self.canvas.create_rectangle(self.start_x, self.start_y, self.start_x, self.start_y, outline=self.highlight_color, width=2)

    def on_mouse_drag(self, event):
        if self.rect:
            self.canvas.coords(self.rect, self.start_x, self.start_y, event.x, event.y)

    def on_mouse_up(self, event):
        if self.rect:
            coords = self.canvas.coords(self.rect)
            if len(coords) == 4:
                x0, y0, x1, y1 = coords
                self.crop_box = (int(min(x0, x1)), int(min(y0, y1)), int(max(x0, x1)), int(max(y0, y1)))

    def on_slider(self, value):
        if self.debounce_after_id is not None:
            self.master.after_cancel(self.debounce_after_id)
        self.debounce_after_id = self.master.after(20, lambda: self._apply_rotation(float(value)))

    def _apply_rotation(self, angle):
        self.current_angle = angle
        if self.preview_base_cv is not None and self.load_image_called:
            img = self.preview_base_cv.copy()
            h, w = img.shape[:2]
            center = (w // 2, h // 2)
            M = cv2.getRotationMatrix2D(center, -angle, 1.0)
            rotated_cv = cv2.warpAffine(img, M, (w, h), borderValue=(30, 30, 47))
            rotated_rgb = cv2.cvtColor(rotated_cv, cv2.COLOR_BGR2RGB)
            rotated_pil = Image.fromarray(rotated_rgb)
            self.display_image = rotated_pil
            self.show_image(rotated_pil)

    def save_crop(self):
        if self.cropping_locked:
            return
        if not self.crop_box or self.display_image is None:
            messagebox.showwarning("No Selection", "Please select a crop area.")
            return
        while True:
            image_number = askstring("Image Number", "Enter sample number (numbers only):")
            if image_number is None:
                self.cropping_locked = False
                return
            image_number = image_number.strip()
            if not image_number.isdigit():
                messagebox.showwarning("Invalid Input", "Please enter a number.")
                continue
            image_name = f"sample {image_number}.jpg"
            cable_path = os.path.join(self.save_dir, image_name)
            after_correction_dir = os.path.normpath(os.path.join(self.save_dir, '..', 'After Correction'))
            os.makedirs(after_correction_dir, exist_ok=True)
            after_correction_path = os.path.join(after_correction_dir, image_name)
            exists = os.path.exists(cable_path) or os.path.exists(after_correction_path)
            if exists:
                if not messagebox.askyesno("File Exists", f"{image_name} exists. Overwrite?"):
                    continue
            break
        self.cropping_locked = True
        img = self.base_image.rotate(-self.current_angle, expand=True, fillcolor=(255, 255, 255))
        scale_x = img.width / self.canvas.winfo_width()
        scale_y = img.height / self.canvas.winfo_height()
        box = (
            int(self.crop_box[0] * scale_x),
            int(self.crop_box[1] * scale_y),
            int(self.crop_box[2] * scale_x),
            int(self.crop_box[3] * scale_y)
        )
        cropped = img.crop(box)
        cropped = cropped.resize((2800, 460), Image.Resampling.LANCZOS)
        cropped.save(cable_path, 'JPEG')
        cropped.save(after_correction_path, 'JPEG')
        self.save_count += 1
        self.current_index += 1
        if self.current_index >= len(self.image_paths):
            if self._return_binding:
                self.master.unbind('<Return>')
                self._return_binding = False
            self.master.destroy()
        else:
            self.cropping_locked = False
            self.load_image()

if __name__ == "__main__":
    root = tk.Tk()
    app = CableCropperGUI(root)
    root.mainloop()
