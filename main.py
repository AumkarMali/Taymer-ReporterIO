import pyautogui
import tkinter as tk
from tkinter import messagebox, ttk, simpledialog, filedialog
import os
import subprocess
from PIL import Image, ImageTk, ImageDraw
import random
import math
from areaCalculator import PolygonDrawer, calculate_polygon_area_dialog
import pytesseract
import json
import datetime
import re
from docx import Document

draw_square_mode = False

BASE_DIR = r"Z:\\Engineering\\Vision Systems\\Vision Coops"

screenshot = None
gui_root = None
users = []

# Global variables for zoom and pan
current_zoom = 1.0
original_image = None
canvas_image = None
canvas_photo = None  # Store the photo to prevent garbage collection
pan_start_x = 0
pan_start_y = 0
image_x = 0
image_y = 0
pan_offset_x = 0
pan_offset_y = 0
mouse_pressed = False  # Track if mouse button is pressed
is_dragging = False  # Track if we're actually dragging (not just clicking)

picked_color = (255, 0, 0)  # Default to red
color_selected = False  # Must pick color before drawing a square
square_start = None
square_rect = None
selected_square = None
resize_mode = False
resize_anchor = None
resize_handles = []  # List of handle IDs for the selected square

# Global variables for moving squares
move_anchor = False  # Track if we're moving a square
move_start = None    # Store initial mouse position for move

# Global variables for redraw_canvas
last_zoom = None
last_resized_image = None
last_canvas_image_id = None

# Global variables for zoom quality timer
zoom_quality_timer = None

# Global variables for area calculation
last_calculated_area = None
area_label = None  # Global variable for area label

# Track the last selected file path
global last_selected_file_path
last_selected_file_path = None

# Track if current image is a saved image (not a fresh screenshot)
image_is_saved = False

CONFIG_PATH = os.path.join(os.path.dirname(__file__), 'last_session.json')

# Add at the top, after other globals
last_calibration_value = [0.0]  # Use list for mutability, allow float
last_calibration_source = [""]  # Use list for mutability, allow str
# Add at the top, after other globals
current_image_folder_type = None  # 'after' or 'before'

locked_squares = []      # Not editable, loaded from/saved to JSON
new_squares = []         # Editable, added after last save
square_edit_enabled = True  # Controls if new squares are editable
selected_square = None

# Global variable for camera type selection
color_var = None

# --- DEV TAB: Window Size Sliders ---
def save_window_size(width, height):
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r') as f:
                data = json.load(f)
        else:
            data = {}
        data['window_width'] = width
        data['window_height'] = height
        with open(CONFIG_PATH, 'w') as f:
            json.dump(data, f)
    except Exception:
        pass

def load_window_size():
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r') as f:
                data = json.load(f)
            return data.get('window_width', 1600), data.get('window_height', 870)
    except Exception:
        pass
    return 1600, 870

# --- DEV SETTINGS PERSISTENCE ---
def save_dev_settings(x_offset, y_offset):
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r') as f:
                data = json.load(f)
        else:
            data = {}
        data['dev_image_offset_x'] = x_offset
        data['dev_image_offset_y'] = y_offset
        with open(CONFIG_PATH, 'w') as f:
            json.dump(data, f)
    except Exception:
        pass

def load_dev_settings():
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r') as f:
                data = json.load(f)
            return data.get('dev_image_offset_x', 60), data.get('dev_image_offset_y', 40)
    except Exception:
        pass
    return 60, 40

def save_detection_coordinates(x_coord, y_coord):
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r') as f:
                data = json.load(f)
        else:
            data = {}
        data['detection_coord_x'] = x_coord
        data['detection_coord_y'] = y_coord
        with open(CONFIG_PATH, 'w') as f:
            json.dump(data, f)
    except Exception:
        pass

def load_detection_coordinates():
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r') as f:
                data = json.load(f)
            return data.get('detection_coord_x', 780), data.get('detection_coord_y', 870)
    except Exception:
        pass
    return 780, 870

# After right_frame, preview_canvas, and enable_panning are defined:


def save_last_session(user, project):
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r') as f:
                data = json.load(f)
        else:
            data = {}
        data['user'] = user
        data['project'] = project
        with open(CONFIG_PATH, 'w') as f:
            json.dump(data, f)
    except Exception:
        pass

def load_last_session():
    try:
        with open(CONFIG_PATH, 'r') as f:
            data = json.load(f)
            return data.get('user', ''), data.get('project', '')
    except Exception:
        return '', ''

# Add this at the top level, after global area_label is defined
def update_area_label(area):
    global size_text_entry
    if size_text_entry is not None:
        if area is not None:
            size_text_entry.delete(0, 'end')
            size_text_entry.insert(0, f"{area:.2f}")
        else:
            size_text_entry.delete(0, 'end')

# Global function to draw resize handles (can be called from redraw_canvas)
def draw_resize_handles_global(square_index):
    """Draw resize handles around the selected square (global version)"""
    global resize_handles
    # Clear existing handles
    for handle_id in resize_handles:
        preview_canvas.delete(handle_id)
    resize_handles = []

    all_squares = locked_squares + new_squares
    if square_index is None or square_index >= len(all_squares) or original_image is None:
        return

    x0_img, y0_img, x1_img, y1_img, color = all_squares[square_index]

    # Convert to canvas coordinates
    canvas_width = 1000
    canvas_height = 500
    img_width, img_height = original_image.size
    scale = current_zoom * min(canvas_width/img_width, canvas_height/img_height)

    cx0, cy0 = image_to_canvas_coords(x0_img, y0_img, img_width, img_height, canvas_width, canvas_height, scale)
    cx1, cy1 = image_to_canvas_coords(x1_img, y1_img, img_width, img_height, canvas_width, canvas_height, scale)

    # Draw dashed outline around the selected square
    dashed_outline = preview_canvas.create_rectangle(
        cx0, cy0, cx1, cy1,
        outline="white", width=2, dash=(5, 5)
    )
    resize_handles.append(dashed_outline)

    # Draw handles at corners (small white circles with black outline)
    handle_size = 6
    handles = [
        (cx0, cy0),  # Top-left
        (cx1, cy0),  # Top-right
        (cx0, cy1),  # Bottom-left
        (cx1, cy1)   # Bottom-right
    ]

    for x, y in handles:
        handle_id = preview_canvas.create_oval(
            x - handle_size, y - handle_size,
            x + handle_size, y + handle_size,
            fill="white", outline="black", width=2
        )
        resize_handles.append(handle_id)

    # Draw center dot for moving
    center_x = (cx0 + cx1) // 2
    center_y = (cy0 + cy1) // 2
    center_size = 7
    center_dot = preview_canvas.create_oval(
        center_x - center_size, center_y - center_size,
        center_x + center_size, center_y + center_size,
        fill="#FFA000", outline="black", width=2
    )
    resize_handles.append(center_dot)

# Helper to map image coords to canvas coords (with pan and dev offsets)
def image_to_canvas_coords(x, y, img_width, img_height, canvas_width, canvas_height, scale):
    try:
        x_offset = dev_image_offset_x.get()
        y_offset = dev_image_offset_y.get()
    except Exception:
        x_offset = 60
        y_offset = 40
    new_width = float(img_width) * scale
    new_height = float(img_height) * scale
    img_x = (canvas_width - new_width) / 2 + pan_offset_x + x_offset
    img_y = (canvas_height - new_height) / 2 + pan_offset_y + y_offset
    cx = x * scale + img_x
    cy = y * scale + img_y
    return int(round(cx)), int(round(cy))

def canvas_to_image_coords(x, y, img_width, img_height, canvas_width, canvas_height, scale):
    try:
        x_offset = dev_image_offset_x.get()
        y_offset = dev_image_offset_y.get()
    except Exception:
        x_offset = 60
        y_offset = 40
    new_width = float(img_width) * scale
    new_height = float(img_height) * scale
    img_x = (canvas_width - new_width) / 2 + pan_offset_x + x_offset
    img_y = (canvas_height - new_height) / 2 + pan_offset_y + y_offset
    rel_x = (x - img_x) / scale
    rel_y = (y - img_y) / scale
    return rel_x, rel_y

# Redraw image and all squares (with pan)
def redraw_canvas(quality=Image.Resampling.LANCZOS):
    global canvas_photo, last_zoom, last_resized_image, last_canvas_image_id
    preview_canvas.delete("squares")  # Only delete squares, not the image
    if original_image is None:
        return
    canvas_width = 1000
    canvas_height = 500
    img_width, img_height = original_image.size
    scale = current_zoom * min(canvas_width/img_width, canvas_height/img_height)
    # Only resize image if zoom changed
    if last_zoom != scale or last_resized_image is None:
        new_width = int(img_width * scale)
        new_height = int(img_height * scale)
        last_resized_image = original_image.resize((new_width, new_height), quality)
        canvas_photo = ImageTk.PhotoImage(last_resized_image)
        last_zoom = scale
        # Remove old image
        if last_canvas_image_id is not None:
            preview_canvas.delete(last_canvas_image_id)
        try:
            x_offset = dev_image_offset_x.get()
            y_offset = dev_image_offset_y.get()
        except Exception:
            x_offset = 60
            y_offset = 40
        img_x = (canvas_width - new_width) // 2 + pan_offset_x + x_offset
        img_y = (canvas_height - new_height) // 2 + pan_offset_y + y_offset
        last_canvas_image_id = preview_canvas.create_image(img_x, img_y, image=canvas_photo, anchor="nw", tags="image")
    else:
        # Just move the image
        new_width = int(img_width * scale)
        new_height = int(img_height * scale)
        try:
            x_offset = dev_image_offset_x.get()
            y_offset = dev_image_offset_y.get()
        except Exception:
            x_offset = 60
            y_offset = 40
        img_x = (canvas_width - new_width) // 2 + pan_offset_x + x_offset
        img_y = (canvas_height - new_height) // 2 + pan_offset_y + y_offset
        if last_canvas_image_id is not None:
            preview_canvas.coords(last_canvas_image_id, img_x, img_y)
    # Draw all squares
    # Draw all squares (locked and new)
    all_squares = locked_squares + new_squares
    for i, (x0_img, y0_img, x1_img, y1_img, color) in enumerate(all_squares):
        cx0, cy0 = image_to_canvas_coords(x0_img, y0_img, img_width, img_height, canvas_width, canvas_height, scale)
        cx1, cy1 = image_to_canvas_coords(x1_img, y1_img, img_width, img_height, canvas_width, canvas_height, scale)
        color_hex = '#%02x%02x%02x' % color
        preview_canvas.create_rectangle(cx0, cy0, cx1, cy1, outline=color_hex, fill=color_hex, width=2, tags="squares")
    # Redraw resize handles if a square is selected
    if selected_square is not None and selected_square < len(all_squares):
        draw_resize_handles_global(selected_square)

# --- ZOOM ---
def zoom_image(event):
    global current_zoom
    if original_image is None:
        return
    zoom_factor = 1.05 if event.delta > 0 else 0.95
    current_zoom *= zoom_factor
    current_zoom = max(0.1, min(current_zoom, 5.0))
    redraw_canvas()

# --- PAN ---
def on_mouse_down(event):
    global pan_start_x, pan_start_y, mouse_pressed, is_dragging
    pan_start_x = event.x
    pan_start_y = event.y
    mouse_pressed = True
    is_dragging = False

def on_mouse_move(event):
    global pan_offset_x, pan_offset_y, pan_start_x, pan_start_y, mouse_pressed, is_dragging
    if not mouse_pressed:
        return
    # Check if we've moved enough to consider it a drag
    dx = event.x - pan_start_x
    dy = event.y - pan_start_y
    if abs(dx) > 3 or abs(dy) > 3:  # Threshold for drag detection
        is_dragging = True
    if is_dragging:
        pan_offset_x += dx
        pan_offset_y += dy
        pan_start_x = event.x
        pan_start_y = event.y
        redraw_canvas()

def on_mouse_release(event):
    global mouse_pressed, is_dragging
    mouse_pressed = False
    is_dragging = False

# --- IMAGE DISPLAY ---
def display_image(image, preview_canvas, keep_squares=False):
    global current_zoom, original_image, pan_offset_x, pan_offset_y, canvas_photo, last_zoom, last_resized_image, last_canvas_image_id, color_selected, image_is_saved
    if image:
        # Clear dev JSON overlay if present
        try:
            preview_canvas.delete("json_text")
            preview_canvas.delete("back_btn")
        except Exception:
            pass
        # Reset color requirement on new image load
        color_selected = False
        current_zoom = 1.0
        original_image = image.copy()
        if not keep_squares:
            locked_squares.clear()
            new_squares.clear()
        pan_offset_x = 0  # Center horizontally
        pan_offset_y = 0  # Center vertically
        last_zoom = None
        last_resized_image = None
        last_canvas_image_id = None
        
        # Automatically detect image type and set radio buttons
        try:
            detected_type = detect_image_type(image)
            global color_var
            if color_var is not None:
                color_var.set(detected_type)
                print(f"Auto-detected image type: {detected_type}")
        except Exception as e:
            print(f"Error auto-detecting image type: {e}")
        
        redraw_canvas()
        preview_canvas.update_idletasks()
        preview_canvas.update()
        update_square_controls()

def load_users():
    try:
        return [f for f in os.listdir(BASE_DIR) if os.path.isdir(os.path.join(BASE_DIR, f))]
    except Exception as e:
        return []


def add_user():
    pass


def load_projects(user):
    user_dir = os.path.join(BASE_DIR, user)
    todo_dir = None
    for d in os.listdir(user_dir):
        if d.lower().replace(' ', '') == 'todo':
            todo_dir = os.path.join(user_dir, d)
            break
    if todo_dir and os.path.exists(todo_dir):
        folders = [f for f in os.listdir(todo_dir) if os.path.isdir(os.path.join(todo_dir, f))]
    else:
        folders = []
    if isinstance(project_dropdown, ttk.Combobox):
        project_dropdown['values'] = folders
        if folders:
            project_dropdown.set(folders[0])
        else:
            project_dropdown.set("")




def capture_and_close(overlay):
    global screenshot, current_image_folder_type, image_is_saved
    full_screenshot = pyautogui.screenshot()
    width, height = full_screenshot.size
    screenshot = full_screenshot.crop((0, 0, width, height - 40))
    current_image_folder_type = None
    image_is_saved = False  # Fresh screenshot, not saved yet
    overlay.destroy()
    display_image(screenshot, preview_canvas)


def select_image_from_file():
    global screenshot, last_selected_file_path, current_image_folder_type, image_is_saved
    user = user_dropdown.get().strip() if isinstance(user_dropdown, ttk.Combobox) else ""
    project = project_dropdown.get().strip() if isinstance(project_dropdown, ttk.Combobox) else ""
    initial_dir = os.path.join(BASE_DIR, user, "Todo", project, "Images", "After Correction") if user and project else ""
    file_path = filedialog.askopenfilename(
        title="Select Image",
        filetypes=[
            ("Image files", "*.png *.jpg *.jpeg *.bmp *.gif"),
            ("All files", "*.*")
        ],
        initialdir=initial_dir
    )
    if file_path:
        try:
            # Clear dev JSON overlay if present
            try:
                preview_canvas.delete("json_text")
                preview_canvas.delete("back_btn")
            except Exception:
                pass
            base_name = os.path.splitext(os.path.basename(file_path))[0]
            base_image_dir = os.path.dirname(os.path.dirname(os.path.dirname(file_path)))
            is_after = os.path.normpath(file_path).lower().find(os.path.normpath('after correction').lower()) != -1
            is_before = os.path.normpath(file_path).lower().find(os.path.normpath('before correction').lower()) != -1
            if is_after:
                current_image_folder_type = 'after'
                screenshot = Image.open(file_path)
                image_is_saved = True  # This is a saved image from file
                # Load existing squares for After Correction mode
                locked_squares.clear()
                new_squares.clear()
                import re
                import json
                sample_key = None
                image_number = None
                match = re.search(r'sample[ _](\d+)', base_name.lower())
                img_match = re.search(r'image[ _](\d+)', base_name.lower())
                if match:
                    sample_key = f"sample_{match.group(1)}"
                if img_match:
                    image_number = img_match.group(1)
                if sample_key and image_number:
                    sample_info_path = os.path.join(BASE_DIR, user, "Todo", project, "Reports", "sample_info.json")
                    if os.path.exists(sample_info_path):
                        try:
                            with open(sample_info_path, 'r', encoding='utf-8') as f:
                                sample_info = json.load(f)
                            if sample_key in sample_info:
                                images = sample_info[sample_key].get("images", {})
                                if image_number in images and "squares" in images[image_number]:
                                    for sq in images[image_number]["squares"]:
                                        color = tuple(sq["color"]) if isinstance(sq["color"], list) else tuple(sq["color"])
                                        locked_squares.append((sq["x0"], sq["y0"], sq["x1"], sq["y1"], color))
                        except Exception:
                            pass
                display_image(screenshot, preview_canvas, keep_squares=True)
                last_selected_file_path = file_path
                name_entry.delete(0, 'end')
                name_entry.insert(0, base_name)
                redraw_canvas()
                update_square_controls()
                return
            # Otherwise, treat as Before Correction (load squares)
            before_path = os.path.join(base_image_dir, "Before Correction", f"{base_name}.png")
            if os.path.exists(before_path):
                current_image_folder_type = 'before'
                screenshot = Image.open(before_path)
                image_is_saved = True  # This is a saved image from file
            else:
                current_image_folder_type = 'before'
                screenshot = Image.open(file_path)
                image_is_saved = True  # This is a saved image from file
            display_image(screenshot, preview_canvas, keep_squares=False)
            last_selected_file_path = file_path
            name_entry.delete(0, 'end')
            name_entry.insert(0, base_name)
            user = user_dropdown.get().strip() if isinstance(user_dropdown, ttk.Combobox) else ""
            project = project_dropdown.get().strip() if isinstance(project_dropdown, ttk.Combobox) else ""
            sample_info_path = os.path.join(BASE_DIR, user, "Todo", project, "Reports", "sample_info.json")

            locked_squares.clear()
            new_squares.clear()
            import re
            import json
            sample_key = None
            image_number = None
            match = re.search(r'sample[ _](\d+)', base_name.lower())
            img_match = re.search(r'image[ _](\d+)', base_name.lower())
            if match:
                sample_key = f"sample_{match.group(1)}"
            if img_match:
                image_number = img_match.group(1)
            if os.path.exists(sample_info_path) and sample_key and image_number:
                with open(sample_info_path, 'r', encoding='utf-8') as f:
                    sample_info = json.load(f)
                if sample_key in sample_info:
                    images = sample_info[sample_key].get("images", {})
                    if image_number in images and "squares" in images[image_number]:
                        for sq in images[image_number]["squares"]:
                            color = tuple(sq["color"]) if isinstance(sq["color"], list) else tuple(sq["color"])
                            locked_squares.append((sq["x0"], sq["y0"], sq["x1"], sq["y1"], color))

            redraw_canvas()
            update_square_controls()
        except Exception:
            pass

def interactive_screenshot():
    global screenshot
    # Clear dev JSON overlay if present
    try:
        preview_canvas.delete("json_text")
        preview_canvas.delete("back_btn")
    except Exception:
        pass
    overlay = tk.Toplevel()
    overlay.attributes("-fullscreen", True)
    overlay.attributes("-alpha", 0.01)
    overlay.configure(bg='black')
    overlay.bind("<Button-1>", lambda e: capture_and_close(overlay))
    overlay.mainloop()


def save_image():
    global defect_type_var, screenshot, current_image_folder_type, image_is_saved
    if screenshot is None:
        return

    name = name_entry.get().strip()
    user = user_dropdown.get().strip()
    project = project_dropdown.get().strip()
    defect_type = defect_type_var.get().strip()

    # --- Prevent saving if no defect type selected ---
    if defect_type not in ("Defect", "Lump", "Neckdown"):
        messagebox.showerror("Type Not Selected", "Please select an image type (Defect, Lump, or Neckdown) before saving.")
        return

    # --- Prevent saving if no camera type selected ---
    if color_var.get() not in ("color", "mono"):
        messagebox.showerror("Camera Type Not Selected", "Please select either Color or Mono before saving.")
        return

    base_image_dir = os.path.join(BASE_DIR, user, "Todo", project, "Images")
    before_path = os.path.join(base_image_dir, "Before Correction")
    after_path = os.path.join(base_image_dir, "After Correction")
    os.makedirs(before_path, exist_ok=True)
    os.makedirs(after_path, exist_ok=True)
    before_full_path = os.path.join(before_path, f"{name}.png")
    after_full_path = os.path.join(after_path, f"{name}.png")

    # --- Check for file existence and prompt for overwrite ---
    exists_in = []
    if os.path.exists(before_full_path):
        exists_in.append("Before Correction")
    if os.path.exists(after_full_path):
        exists_in.append("After Correction")
    if exists_in:
        folders = ", ".join(exists_in)
        result = messagebox.askyesno("File Exists", f"A file named '{name}.png' already exists in: {folders}. Overwrite?")
        if not result:
            return

    # Combine locked and new squares for saving
    all_squares = locked_squares + new_squares
    default_rect = (
        934.7870077864637,
        32.54881720496518,
        1338.1948832030441,
        144.95674082364778,
        (32, 34, 37)
    )
    if default_rect not in all_squares:
        all_squares.append(default_rect)

    show_mm2 = not mm2_var.get()  # Reversed: when checkbox is checked, hide mm² (so show_mm2 = False)
    surface = surface_entry.get().strip()
    lump = lump_entry.get().strip()
    diameter = diameter_entry.get().strip()
    diam_text = diam_text_entry.get().strip()
    avg_text = avg_text_entry.get().strip()
    setpoint = setpoint_entry.get().strip()
    size_text = size_text_entry.get().strip()

    if not all([name, user, project]):
        return

    import re
    sample_key = None
    image_number = None
    match = re.search(r'sample[ _](\d+)', name.lower())
    img_match = re.search(r'image[ _](\d+)', name.lower())
    if match:
        sample_key = f"sample_{match.group(1)}"
    if img_match:
        image_number = img_match.group(1)

    original_path = os.path.join(base_image_dir, "Original Images", f"{name}.png")
    os.makedirs(os.path.dirname(original_path), exist_ok=True)
    screenshot.save(original_path)

    # --- Call edit.py to process the image ---
    processed_img_path = os.path.join(base_image_dir, "Processed", f"{name}.png")
    os.makedirs(os.path.dirname(processed_img_path), exist_ok=True)
    
    # Determine digit folder and coordinates based on radio button selection
    if color_var.get() == "mono":
        digit_folder = "digits (mono)"
        start_x, start_y = 1101, 927  # Default coordinates for mono
    elif color_var.get() == "color":
        digit_folder = "digits (color)"
        start_x, start_y = 1108, 899  # Color coordinates
    else:
        digit_folder = "digits"  # Fallback to default
        start_x, start_y = 1101, 927  # Default coordinates
    
    try:
        subprocess.run([
            "python", "edit.py",
            "--input", original_path,
            "--output", processed_img_path,
            "--show_mm2", str(int(show_mm2)),  # 1 = show mm², 0 = hide mm²
            "--surface", surface,
            "--lump", lump,
            "--diameter", diameter,
            "--diamtext", diam_text,
            "--avg", avg_text,
            "--setpoint", setpoint,
            "--size", size_text,
            "--digit_folder", digit_folder,
            "--start_x", str(start_x),
            "--start_y", str(start_y)
        ], check=True)
    except Exception as e:
        print(f"[ERROR] edit.py failed: {e}")
        return

    # Load the processed image
    try:
        processed_img = Image.open(processed_img_path)
    except Exception as e:
        messagebox.showerror("Error", f"Failed to load processed image: {e}")
        return

    # --- Save processed image to Before Correction ---
    processed_img.save(before_full_path)

    # --- For After Correction, draw squares if needed ---
    if all_squares:
        after_img = processed_img.copy()
        draw = ImageDraw.Draw(after_img)
        for x0_img, y0_img, x1_img, y1_img, color in all_squares:
            x0 = max(0, min(x0_img, after_img.width))
            y0 = max(0, min(y0_img, after_img.height))
            x1 = max(0, min(x1_img, after_img.width))
            y1 = max(0, min(y1_img, after_img.height))
            left, right = sorted([x0, x1])
            top, bottom = sorted([y0, y1])
            draw.rectangle([left, top, right, bottom], outline=color, fill=color, width=2)
        after_img.save(after_full_path)
    else:
        processed_img.save(after_full_path)

    # --- Update JSON for squares and diameter ---
    sample_info_path = os.path.join(BASE_DIR, user, "Todo", project, "Reports", "sample_info.json")
    try:
        if os.path.exists(sample_info_path):
            with open(sample_info_path, 'r', encoding='utf-8') as f:
                sample_info = json.load(f)
        else:
            sample_info = {}
    except Exception:
        sample_info = {}
    squares_data = [
        {
            "x0": float(x0), "y0": float(y0), "x1": float(x1), "y1": float(y1),
            "color": list(color) if isinstance(color, tuple) else color
        }
        for (x0, y0, x1, y1, color) in all_squares
    ]
    if sample_key and image_number:
        if sample_key not in sample_info:
            sample_info[sample_key] = {"images": {}}
        if "images" not in sample_info[sample_key]:
            sample_info[sample_key]["images"] = {}
        if image_number not in sample_info[sample_key]["images"]:
            sample_info[sample_key]["images"][image_number] = {"type": defect_type}
        if all_squares:
            sample_info[sample_key]["images"][image_number]["squares"] = squares_data
        elif "squares" in sample_info[sample_key]["images"][image_number]:
            del sample_info[sample_key]["images"][image_number]["squares"]
        sample_info[sample_key]["images"][image_number]["type"] = defect_type
        try:
            diameter_val = float(diameter)
            sample_info[sample_key]["diameter"] = diameter_val
        except Exception:
            pass
        try:
            with open(sample_info_path, 'w', encoding='utf-8') as f:
                json.dump(sample_info, f, indent=2)
        except Exception:
            pass
    # Always reload After Correction image from disk after saving
    locked_squares.clear()
    locked_squares.extend(all_squares)
    new_squares.clear()

    display_image(Image.open(after_full_path), preview_canvas, keep_squares=True)
    current_image_folder_type = 'after'
    image_is_saved = True  # Image has been saved, now allow box features
    redraw_canvas()
    update_square_controls()
    return


def configure_styles():
    """Configure modern ttk styles with dark theme"""
    style = ttk.Style()
    style.theme_use('clam')

    # Theme colors
    primary_color = "#007ACC"  # Blue
    accent_color = "#FFA000"  # Dark Yellow
    bg_color = "#1E1E1E"  # Dark background
    surface_color = "#252526"  # Slightly lighter dark
    input_bg = "#333333"  # Input background
    text_color = "#FFFFFF"  # White text
    text_secondary = "#CCCCCC"  # Light gray text

    # Configure general background
    style.configure(".", background=bg_color, foreground=text_color)

    # Configure button styles
    style.configure("Primary.TButton",
                    background=primary_color,
                    foreground=text_color,
                    borderwidth=0,
                    focuscolor=primary_color,
                    padding=(20, 10))
    style.map("Primary.TButton",
              background=[('active', '#005999'),
                          ('pressed', '#004880')])

    style.configure("Secondary.TButton",
                    background=accent_color,
                    foreground=text_color,
                    borderwidth=0,
                    focuscolor=accent_color,
                    padding=(15, 8))
    style.map("Secondary.TButton",
              background=[('active', '#CC8000'),
                          ('pressed', '#995F00')])

    # Configure entry and combobox styles
    style.configure("Modern.TEntry",
                    fieldbackground=input_bg,
                    foreground=text_color,
                    bordercolor=primary_color,
                    lightcolor=primary_color,
                    darkcolor=primary_color,
                    borderwidth=1,
                    padding=8)

    style.configure("Modern.TCombobox",
                    fieldbackground=input_bg,
                    background=input_bg,
                    foreground=text_color,
                    selectbackground=primary_color,
                    selectforeground=text_color,
                    arrowcolor=text_color,
                    borderwidth=1,
                    padding=8)
    style.map("Modern.TCombobox",
              fieldbackground=[('readonly', input_bg)],
              selectbackground=[('readonly', primary_color)],
              selectforeground=[('readonly', text_color)])

    # Configure label styles
    style.configure("Heading.TLabel",
                    background=bg_color,
                    foreground=accent_color,
                    font=('Segoe UI', 16, 'bold'))

    style.configure("Modern.TLabel",
                    background=bg_color,
                    foreground=text_color,
                    font=('Segoe UI', 10))

    # Configure frame styles
    style.configure("Card.TFrame",
                    background=surface_color,
                    relief="solid",
                    borderwidth=1)

    # Configure checkbutton
    style.configure("TCheckbutton",
                    background=bg_color,
                    foreground=text_color)
    style.map("TCheckbutton",
              background=[('active', bg_color)],
              foreground=[('active', accent_color)])


def create_input_group(parent, label_text, widget_type="entry", **kwargs):
    """Create a modern input group with label and input field"""
    frame = ttk.Frame(parent, style="Card.TFrame", padding=15)

    label = ttk.Label(frame, text=label_text, style="Modern.TLabel")
    label.pack(anchor="w", pady=(0, 5))

    if widget_type == "entry":
        widget = ttk.Entry(frame, style="Modern.TEntry", **kwargs)
    elif widget_type == "combobox":
        widget = ttk.Combobox(frame, style="Modern.TCombobox", **kwargs)
    else:
        raise ValueError(f"Unknown widget_type: {widget_type}")

    widget.pack(fill="x", pady=(0, 5))

    return frame, widget


def ensure_drive_ready(path):
    try:
        os.listdir(path)
    except Exception:
        pass  # Just trying to wake up the drive

def open_save_gui():
    global area_label, size_text_entry
    global gui_root, name_entry, user_dropdown, project_dropdown
    global mm2_var, users
    global surface_entry, lump_entry, diameter_entry, diam_text_entry, avg_text_entry
    global setpoint_entry, size_text_entry, preview_canvas
    global picked_color, square_start, square_rect, selected_square, resize_mode, resize_anchor
    global pan_offset_x, pan_offset_y, current_zoom, original_image
    global draw_square_btn
    global defect_type_var
    global logo_photo  # Hold reference to logo image if needed
    global pick_color_btn

    ensure_drive_ready(BASE_DIR)
    users = load_users()
    last_user, last_project = load_last_session()

    win_w, win_h = load_window_size()
    gui_root = tk.Tk()
    gui_root.title("ReporterIO")
    gui_root.geometry(f"{win_w}x{win_h}")
    gui_root.resizable(False, False)
    gui_root.configure(bg="#1E1E1E")  # Dark background
    window_width_var = tk.IntVar(value=win_w)
    window_height_var = tk.IntVar(value=win_h)

    # Set window icon to logo.png
    try:
        import tkinter
        logo_path = os.path.join(os.path.dirname(__file__), "logo.png")
        if os.path.exists(logo_path):
            logo_photo = tkinter.PhotoImage(file=logo_path)
            gui_root.iconphoto(True, logo_photo)
    except Exception:
        pass

    # Configure modern styles
    configure_styles()

    # Animated gradient wave background
    class WaveBackground:
        def __init__(self, parent, width, height, num_waves=4):
            self.canvas = tk.Canvas(parent, width=width, height=height, highlightthickness=0, bg="#1E1E1E")
            self.canvas.place(x=0, y=0, relwidth=1, relheight=1)
            self.width = width
            self.height = height
            self.num_waves = num_waves
            self.colors = ["#222b3a", "#252526", "#2c3e50", "#007ACC"]
            self.offsets = [random.uniform(0, 2*math.pi) for _ in range(num_waves)]
            self.speeds = [random.uniform(0.005, 0.012) for _ in range(num_waves)]
            self.amplitudes = [random.randint(30, 60) for _ in range(num_waves)]
            self.periods = [random.randint(400, 700) for _ in range(num_waves)]
            self.animate()

        def animate(self):
            self.canvas.delete("all")
            for i in range(self.num_waves):
                color = self.colors[i % len(self.colors)]
                offset = self.offsets[i]
                speed = self.speeds[i]
                amplitude = self.amplitudes[i]
                period = self.periods[i]
                points = []
                for x in range(0, self.width+20, 10):
                    y = int(self.height/2 + amplitude * math.sin(2*math.pi*x/period + offset))
                    points.append(x)
                    points.append(y + (i-1)*40)
                # Close the polygon at the bottom
                points += [self.width, self.height, 0, self.height]
                self.canvas.create_polygon(points, fill=color, outline="", smooth=True)
                self.offsets[i] += speed
            # Send the canvas widget to the back (robust for all Tkinter versions)
            self.canvas.master.tk.call('lower', str(self.canvas))
            self.canvas.after(30, self.animate)

    # Create the wave background (behind everything)
    wave_bg = WaveBackground(gui_root, 1600, 700)

    # Main container with padding
    main_container = ttk.Frame(gui_root, padding=20)
    main_container.pack(fill="both", expand=True)

    # Create right frame and preview_canvas first so it's available globally
    right_frame = ttk.Frame(main_container, style="Card.TFrame")
    right_frame.pack(side="right", fill="both", expand=True, padx=(20, 0))

    # --- ACTION BUTTONS AT THE TOP OF RIGHT FRAME ---
    buttons_container = ttk.Frame(right_frame)
    buttons_container.pack(fill="x", pady=(10, 0))

    screenshot_btn = ttk.Button(buttons_container, text="📸 Take Screenshot",
                                style="Primary.TButton", command=interactive_screenshot)
    screenshot_btn.pack(side="left", expand=True, fill="x", padx=(0, 10))

    select_image_btn = ttk.Button(buttons_container, text="📁 Select Image",
                                style="Primary.TButton", command=select_image_from_file)
    select_image_btn.pack(side="left", expand=True, fill="x", padx=(0, 10))

    save_btn = ttk.Button(buttons_container, text="💾 Save Screenshot",
                          style="Secondary.TButton", command=save_image)
    save_btn.pack(side="left", expand=True, fill="x", padx=(0, 0))

    delete_btn = ttk.Button(buttons_container, text="🗑️ Delete Image", style="Secondary.TButton")
    delete_btn.pack(side="left", expand=True, fill="x", padx=(10, 0))

    open_photos_btn = ttk.Button(buttons_container, text="Calculate Size", style="Primary.TButton", command=open_area_calculator)
    open_photos_btn.pack(side="left", expand=True, fill="x", padx=(10, 0))

    def launch_cropper():
        import subprocess
        import sys
        user = user_dropdown.get()
        project = project_dropdown.get()
        python_exe = sys.executable
        subprocess.Popen([python_exe, 'cropper.py', user, project])

    launch_cropper_btn = ttk.Button(buttons_container, text="Launch Cropper", style="Primary.TButton", command=launch_cropper)
    launch_cropper_btn.pack(side="left", expand=True, fill="x", padx=(10, 0))

    # Add Report button next to Launch Cropper
    def on_report():
        import datetime
        import re
        from docx import Document
        user = user_dropdown.get().strip() if isinstance(user_dropdown, ttk.Combobox) else ""
        project = project_dropdown.get().strip() if isinstance(project_dropdown, ttk.Combobox) else ""
        if not user or not project:
            messagebox.showerror("No Project Selected", "Please select a project first.")
            return
        # Prompt for sample description
        sample_desc = simpledialog.askstring("Sample Description", "Enter the sample description:")
        if not sample_desc:
            return
        # Remove everything in parentheses from project name for company name
        project_clean = re.sub(r'\s*\([^)]*\)', '', project).strip()
        company_name = project_clean
        image_folder_path = os.path.join(BASE_DIR, user, "Todo", project, "Images", "After Correction")
        # Launch report.py with arguments
        import subprocess
        subprocess.Popen([
            "python", "report.py",
            sample_desc,
            company_name,
            image_folder_path
        ])
    report_btn = ttk.Button(buttons_container, text="Report", style="Primary.TButton", command=on_report)
    report_btn.pack(side="left", expand=True, fill="x", padx=(10, 0))

    # --- IMAGE PREVIEW ---
    global preview_canvas
    preview_canvas = tk.Canvas(right_frame, bg="#252526", highlightthickness=0, width=1000, height=500)
    preview_canvas.pack(fill="both", expand=True, padx=20, pady=20)

    # Bind mouse events for panning and zooming
    preview_canvas.bind("<MouseWheel>", zoom_image)
    preview_canvas.bind("<Button-1>", on_mouse_down)
    preview_canvas.bind("<B1-Motion>", on_mouse_move)

    # Now create left_frame and tabs
    left_frame = ttk.Frame(main_container)
    left_frame.pack(side="left", fill="both", expand=True, padx=(0, 20))

    # --- TABS: Main and Dev ---
    tab_control = ttk.Notebook(left_frame)
    tab_control.pack(fill="both", expand=True)
    main_tab = ttk.Frame(tab_control)
    dev_tab = ttk.Frame(tab_control)
    main_tab.pack(fill="both", expand=True)
    tab_control.add(main_tab, text="Main")
    tab_control.add(dev_tab, text="Dev")

    # --- MAIN TAB CONTENT ---
    # User selection section
    user_frame, user_dropdown = create_input_group(main_tab, "Select User", "combobox",
                                                   values=users, state="readonly", width=30)
    user_frame.pack(fill="x", pady=(0, 10))

    # Project selection section
    project_frame = ttk.Frame(main_tab, style="Card.TFrame", padding=15)
    project_frame.pack(fill="x", pady=(0, 10))

    project_label = ttk.Label(project_frame, text="Select Project", style="Modern.TLabel")
    project_label.pack(anchor="w", pady=(0, 5))

    project_dropdown = ttk.Combobox(project_frame, style="Modern.TCombobox", values=[], state="readonly", width=30)
    project_dropdown.pack(fill="x", pady=(0, 5))

    def on_project_change(event=None):
        user = user_dropdown.get().strip() if isinstance(user_dropdown, ttk.Combobox) else ""
        project = project_dropdown.get().strip() if isinstance(project_dropdown, ttk.Combobox) else ""
        if user and project:
            save_last_session(user, project)
    project_dropdown.bind("<<ComboboxSelected>>", on_project_change)

    # Add and Delete Project buttons in a row
    project_btn_row = ttk.Frame(project_frame)
    project_btn_row.pack(fill="x", pady=(0, 0))

    def add_project():
        user = user_dropdown.get().strip()
        if not user:
            messagebox.showerror("No User Selected", "Please select a user first.")
            return
        project_name = simpledialog.askstring("Add Project", "Enter new project name:")
        if not project_name:
            return
        # Create folder structure
        todo_dir = os.path.join(BASE_DIR, user, "Todo")
        project_dir = os.path.join(todo_dir, project_name)
        images_dir = os.path.join(project_dir, "Images")
        reports_dir = os.path.join(project_dir, "Reports")
        os.makedirs(os.path.join(images_dir, "After Correction"), exist_ok=True)
        os.makedirs(os.path.join(images_dir, "Before Correction"), exist_ok=True)
        os.makedirs(os.path.join(images_dir, "Cable Images"), exist_ok=True)
        os.makedirs(os.path.join(images_dir, "Original Images"), exist_ok=True)
        os.makedirs(reports_dir, exist_ok=True)
        # Create an empty sample_info.json in Reports folder
        sample_info_path = os.path.join(reports_dir, 'sample_info.json')
        with open(sample_info_path, 'w') as f:
            f.write('{}')
        # Refresh project dropdown
        load_projects(user)
        if isinstance(project_dropdown, ttk.Combobox):
            project_dropdown.set(project_name)
        save_last_session(user, project_name)

    def delete_project():
        user = user_dropdown.get().strip()
        project = project_dropdown.get().strip()
        if not user or not project:
            messagebox.showerror("No Project Selected", "Please select a project to delete.")
            return
        todo_dir = os.path.join(BASE_DIR, user, "Todo")
        project_dir = os.path.join(todo_dir, project)
        if not os.path.exists(project_dir):
            messagebox.showerror("Not Found", f"Project folder not found: {project_dir}")
            return
        confirm = messagebox.askyesno("Delete Project", f"Are you sure you want to delete the project '{project}' and all its contents? This cannot be undone.")
        if confirm:
            import shutil
            try:
                shutil.rmtree(project_dir)
                messagebox.showinfo("Deleted", f"Project '{project}' deleted.")
                load_projects(user)
                if isinstance(project_dropdown, ttk.Combobox):
                    # Set to first project or blank
                    folders = project_dropdown['values']
                    if folders:
                        project_dropdown.set(folders[0])
                    else:
                        project_dropdown.set("")
                save_last_session(user, project_dropdown.get())
            except Exception as e:
                messagebox.showerror("Error", f"Could not delete project: {e}")

    add_btn = ttk.Button(project_btn_row, text="Add Project", style="Primary.TButton", command=add_project)
    add_btn.pack(side="left", padx=(0, 8))
    del_btn = ttk.Button(project_btn_row, text="Delete Project", style="Secondary.TButton", command=delete_project)
    del_btn.pack(side="left")

    # Screenshot name section
    name_frame, name_entry = create_input_group(main_tab, "Screenshot Name", "entry", width=30)
    name_frame.pack(fill="x", pady=(0, 15))

    # --- Defect Type Radiobuttons ---
    defect_type_var = tk.StringVar(value="")
    defect_type_frame = ttk.Frame(main_tab, style="Card.TFrame", padding=10)
    defect_type_frame.pack(fill="x", pady=(0, 10))
    
    # Top row with labels
    label_row = ttk.Frame(defect_type_frame)
    label_row.pack(fill="x", pady=(0, 5))
    
    ttk.Label(label_row, text="Select Type", style="Modern.TLabel").pack(side="left")
    ttk.Label(label_row, text="Camera Type", style="Modern.TLabel").pack(side="right")
    
    # Bottom row with controls
    controls_row = ttk.Frame(defect_type_frame)
    controls_row.pack(fill="x")
    
    # Left side - defect type radiobuttons
    rb_frame = ttk.Frame(controls_row)
    rb_frame.pack(side="left")
    rb_defect = ttk.Radiobutton(rb_frame, text="Defect", variable=defect_type_var, value="Defect")
    rb_lump = ttk.Radiobutton(rb_frame, text="Lump", variable=defect_type_var, value="Lump")
    rb_neckdown = ttk.Radiobutton(rb_frame, text="Neckdown", variable=defect_type_var, value="Neckdown")
    rb_defect.pack(side="left", padx=(0, 10))
    rb_lump.pack(side="left", padx=(0, 10))
    rb_neckdown.pack(side="left", padx=(0, 0))
    
    # Right side - camera type radio buttons
    camera_frame = ttk.Frame(controls_row)
    camera_frame.pack(side="right")
    
    global color_var
    color_var = tk.StringVar(value="")  # Changed to StringVar for radio buttons
    
    color_radio = ttk.Radiobutton(camera_frame, text="Color", variable=color_var, value="color")
    color_radio.pack(side="left", padx=(0, 10))
    
    mono_radio = ttk.Radiobutton(camera_frame, text="Mono", variable=color_var, value="mono")
    mono_radio.pack(side="left")

    # Initially disable save button until a camera type is selected
    save_btn.config(state="disabled")
    
    # Function to check if save button should be enabled
    def update_save_button_state():
        if color_var.get() in ("color", "mono"):
            save_btn.config(state="normal")
        else:
            save_btn.config(state="disabled")
    
    # Bind radio button changes to update save button state
    color_var.trace("w", lambda *args: update_save_button_state())

    # Parameters section
    params_label = ttk.Label(main_tab, text="Image Parameters", style="Heading.TLabel")
    params_label.pack(anchor="w", pady=(10, 10))

    # Parameters card
    params_card = ttk.Frame(main_tab, style="Card.TFrame", padding=15)
    params_card.pack(fill="x", pady=(0, 10))

    # Grid layout for parameters
    params_grid = ttk.Frame(params_card)
    params_grid.pack(fill="x")

    # Row 1
    row1_frame = ttk.Frame(params_grid)
    row1_frame.pack(fill="x", pady=(0, 5))

    # Surface
    surface_label = ttk.Label(row1_frame, text="Surface", style="Modern.TLabel")
    surface_label.grid(row=0, column=0, sticky="w", padx=(0, 5))
    surface_entry = ttk.Entry(row1_frame, style="Modern.TEntry", width=6)
    surface_entry.grid(row=0, column=1, padx=(0, 10))

    # Lump
    lump_label = ttk.Label(row1_frame, text="Lump", style="Modern.TLabel")
    lump_label.grid(row=0, column=2, sticky="w", padx=(0, 5))
    lump_entry = ttk.Entry(row1_frame, style="Modern.TEntry", width=6)
    lump_entry.grid(row=0, column=3, padx=(0, 10))

    # Diameter
    diameter_label = ttk.Label(row1_frame, text="Diameter", style="Modern.TLabel")
    diameter_label.grid(row=0, column=4, sticky="w", padx=(0, 5))
    diameter_entry = ttk.Entry(row1_frame, style="Modern.TEntry", width=6)
    diameter_entry.grid(row=0, column=5)

    # Row 2
    row2_frame = ttk.Frame(params_grid)
    row2_frame.pack(fill="x", pady=(0, 5))

    # Diam Text
    diam_text_label = ttk.Label(row2_frame, text="Diam Text", style="Modern.TLabel")
    diam_text_label.grid(row=0, column=0, sticky="w", padx=(0, 5))
    diam_text_entry = ttk.Entry(row2_frame, style="Modern.TEntry", width=8)
    diam_text_entry.grid(row=0, column=1, padx=(0, 10))

    # Average
    avg_text_label = ttk.Label(row2_frame, text="Average", style="Modern.TLabel")
    avg_text_label.grid(row=0, column=2, sticky="w", padx=(0, 5))
    avg_text_entry = ttk.Entry(row2_frame, style="Modern.TEntry", width=8)
    avg_text_entry.grid(row=0, column=3, padx=(0, 10))

    # Setpoint
    setpoint_label = ttk.Label(row2_frame, text="Setpoint", style="Modern.TLabel")
    setpoint_label.grid(row=0, column=4, sticky="w", padx=(0, 5))
    setpoint_entry = ttk.Entry(row2_frame, style="Modern.TEntry", width=8)
    setpoint_entry.grid(row=0, column=5)

    # Row 3
    row3_frame = ttk.Frame(params_grid)
    row3_frame.pack(fill="x", pady=(0, 5))

    # Size
    size_text_label = ttk.Label(row3_frame, text="Size", style="Modern.TLabel")
    size_text_label.grid(row=0, column=0, sticky="w", padx=(0, 5))
    size_text_entry = ttk.Entry(row3_frame, style="Modern.TEntry", width=8)
    size_text_entry.grid(row=0, column=1, padx=(0, 10))

    # mm² checkbox (reversed logic)
    mm2_var = tk.BooleanVar()
    mm2_check = ttk.Checkbutton(row3_frame, text="Show mm²", variable=mm2_var)
    mm2_check.grid(row=0, column=2, sticky="w")

    # Color picker and square drawing buttons
    color_square_frame = ttk.Frame(main_tab)
    color_square_frame.pack(fill="x", pady=(10, 0))
    pick_color_btn = ttk.Button(color_square_frame, text="Pick Color")
    pick_color_btn.pack(side="left", expand=True, fill="x", padx=(0, 10))

    def update_pick_color_btn_color():
        global picked_color
        # Ensure picked_color is a tuple of 3 ints
        if isinstance(picked_color, (list, tuple)) and len(picked_color) == 3:
            color_hex = '#%02x%02x%02x' % tuple(int(x) for x in picked_color)
        else:
            color_hex = '#FF0000'  # fallback to red if invalid
        pick_color_btn.config(style="PickColor.TButton")
        style = ttk.Style()
        style.configure("PickColor.TButton", background=color_hex)

    # --- Draw Square Mode ---
    square_start = None
    square_rect = None

    def draw_square_start(event):
        global draw_square_mode, square_start, square_rect
        if not draw_square_mode or original_image is None:
            return
        if square_start is not None:
            # Already drawing a square, ignore further clicks
            return
        canvas_width = 1000
        canvas_height = 500
        img_width, img_height = original_image.size
        scale = current_zoom * min(canvas_width / img_width, canvas_height / img_height)
        rel_x, rel_y = canvas_to_image_coords(event.x, event.y, img_width, img_height, canvas_width, canvas_height, scale)
        square_start = (rel_x, rel_y)
        square_rect = preview_canvas.create_rectangle(event.x, event.y, event.x, event.y, outline="#FFA000", width=2, tags="temp_square")


    def draw_square_motion(event):
        global draw_square_mode, square_start, square_rect
        if not draw_square_mode or square_start is None or square_rect is None or original_image is None:
            return
        x0, y0 = square_start
        canvas_width = 1000
        canvas_height = 500
        img_width, img_height = original_image.size
        scale = current_zoom * min(canvas_width / img_width, canvas_height / img_height)
        cx0, cy0 = image_to_canvas_coords(x0, y0, img_width, img_height, canvas_width, canvas_height, scale)
        preview_canvas.coords(square_rect, cx0, cy0, event.x, event.y)


    def draw_square_release(event):
        global draw_square_mode, square_start, square_rect, draw_square_btn
        if not draw_square_mode:
            return
        if original_image is None or square_start is None or square_rect is None:
            return
        # Finalize square
        canvas_width = 1000
        canvas_height = 500
        img_width, img_height = original_image.size
        scale = current_zoom * min(canvas_width / img_width, canvas_height / img_height)
        rel_x0, rel_y0 = square_start
        rel_x1, rel_y1 = canvas_to_image_coords(event.x, event.y, img_width, img_height, canvas_width, canvas_height, scale)
        new_squares.append((rel_x0, rel_y0, rel_x1, rel_y1, picked_color))
        redraw_canvas()
        preview_canvas.delete("temp_square")
        square_start = None
        square_rect = None
        enable_panning()
        draw_square_mode = False
        draw_square_btn.config(state='normal')



    def start_draw_square_gui():
        global draw_square_mode, square_start, square_rect, draw_square_btn
        if draw_square_mode or draw_square_btn['state'] == 'disabled':
            return
        # Require color to be picked first
        global color_selected
        if not color_selected:
            messagebox.showerror("Pick Color First", "Please click 'Pick Color' and select a color from the image before drawing a square.")
            return
        draw_square_mode = True
        square_start = None
        square_rect = None
        draw_square_btn.config(state='disabled')
        # Unbind all mouse events
        preview_canvas.unbind("<Button-1>")
        preview_canvas.unbind("<B1-Motion>")
        preview_canvas.unbind("<ButtonRelease-1>")
        preview_canvas.unbind("<Double-Button-1>")
        preview_canvas.unbind("<Button-3>")
        # Bind drawing handlers
        preview_canvas.bind("<Button-1>", draw_square_start)
        preview_canvas.bind("<B1-Motion>", draw_square_motion)
        preview_canvas.bind("<ButtonRelease-1>", draw_square_release)



    draw_square_btn = ttk.Button(color_square_frame, text="Draw Square", command=start_draw_square_gui)
    draw_square_btn.pack(side="left", expand=True, fill="x", padx=(0, 0))

    def enable_panning():
        preview_canvas.bind("<Button-1>", on_canvas_click)
        preview_canvas.bind("<B1-Motion>", on_canvas_motion)
        preview_canvas.bind("<ButtonRelease-1>", on_canvas_release)
        preview_canvas.bind("<Double-Button-1>", on_square_double_click)
        preview_canvas.bind("<Button-3>", on_canvas_right_click)

    # Call enable_panning to set the initial bindings
    enable_panning()

    # --- Key handler for deleting selected square ---
    def on_delete_selected_square(event=None):
        global selected_square, resize_mode
        if not square_edit_enabled:
            return  # Block editing if not enabled
        if selected_square is not None:
            all_squares = locked_squares + new_squares
            if selected_square < len(all_squares):
                # Check if this square is editable based on current mode
                if current_image_folder_type == 'before':
                    # In Before Correction, can delete any square
                    if selected_square < len(locked_squares):
                        # Delete from locked_squares
                        del locked_squares[selected_square]
                    else:
                        # Delete from new_squares
                        idx = selected_square - len(locked_squares)
                        del new_squares[idx]
                elif current_image_folder_type == 'after':
                    # In After Correction, can only delete the most recent new square
                    if selected_square >= len(locked_squares) and selected_square == len(all_squares) - 1:
                        idx = selected_square - len(locked_squares)
                        del new_squares[idx]
                    # Cannot delete old squares in After Correction mode
                selected_square = None
                resize_mode = False
                redraw_canvas()
                draw_resize_handles_global(None)

    # Bind delete and backspace keys to the canvas
    preview_canvas.bind_all('<Delete>', on_delete_selected_square)
    preview_canvas.bind_all('<BackSpace>', on_delete_selected_square)

    def delete_image():
        global last_selected_file_path, screenshot
        if not last_selected_file_path:
            messagebox.showwarning("No File Selected", "You can only delete an image that was selected from a file.")
            return
        confirm = messagebox.askyesno("Delete Image", f"Are you sure you want to delete the file?\n{last_selected_file_path}")
        if confirm:
            try:
                os.remove(last_selected_file_path)
                messagebox.showinfo("Deleted", f"File deleted:\n{last_selected_file_path}")
                last_selected_file_path = None
                # Clear the main GUI image and preview
                screenshot = None
                preview_canvas.delete("all")
            except Exception as e:
                messagebox.showerror("Error", f"Could not delete file: {e}")

    delete_btn.config(command=delete_image)

    # After creating user_dropdown and project_dropdown
    if users:
        if last_user in users and isinstance(user_dropdown, ttk.Combobox):
            user_dropdown.set(last_user)
            load_projects(last_user)
            # Set project if available
            folders = project_dropdown['values'] if isinstance(project_dropdown, ttk.Combobox) else []
            if last_project in folders and isinstance(project_dropdown, ttk.Combobox):
                project_dropdown.set(last_project)
            elif folders and isinstance(project_dropdown, ttk.Combobox):
                project_dropdown.set(folders[0])
        elif isinstance(user_dropdown, ttk.Combobox):
            user_dropdown.set(users[0])
            load_projects(users[0])
            folders = project_dropdown['values'] if isinstance(project_dropdown, ttk.Combobox) else []
            if folders and isinstance(project_dropdown, ttk.Combobox):
                project_dropdown.set(folders[0])
    else:
        if isinstance(user_dropdown, ttk.Combobox):
            user_dropdown.set("")
        if isinstance(project_dropdown, ttk.Combobox):
            project_dropdown['values'] = []
            project_dropdown.set("")

    # --- Color Picking Mode ---
    def start_color_pick():
        def pick_color_event(event):
            global picked_color, color_selected
            if original_image is None:
                return
            canvas_width = 1000
            canvas_height = 500
            img_width, img_height = original_image.size
            scale = current_zoom * min(canvas_width/img_width, canvas_height/img_height)
            rel_x, rel_y = canvas_to_image_coords(event.x, event.y, img_width, img_height, canvas_width, canvas_height, scale)
            if 0 <= rel_x < img_width and 0 <= rel_y < img_height:
                color = original_image.getpixel((int(rel_x), int(rel_y)))
                if isinstance(color, int):
                    picked_color = (color, color, color)
                elif isinstance(color, (list, tuple)) and len(color) >= 3:
                    picked_color = tuple(int(x) for x in color[:3])
                else:
                    picked_color = (255, 0, 0)
                color_selected = True
                update_pick_color_btn_color()
            # Restore panning after picking
            enable_panning()
        # Temporarily bind color picking
        preview_canvas.bind("<Button-1>", pick_color_event)
        preview_canvas.bind("<B1-Motion>", lambda e: None)
        preview_canvas.bind("<ButtonRelease-1>", lambda e: None)
    pick_color_btn.config(command=start_color_pick)

    # --- Telecentric and Line Speed Section (Horizontal Layout) ---
    tele_frame = ttk.Frame(main_tab, style="Card.TFrame", padding=15)
    tele_frame.pack(fill="x", pady=(0, 10))

    # Input fields row
    input_row = ttk.Frame(tele_frame)
    input_row.pack(fill="x", pady=(0, 5))
    tele_entry = ttk.Entry(input_row, style="Modern.TEntry", width=12)
    tele_entry.pack(side="left", padx=(0, 5), fill="x", expand=True)
    line_speed_entry = ttk.Entry(input_row, style="Modern.TEntry", width=12)
    line_speed_entry.pack(side="left", padx=(0, 5), fill="x", expand=True)
    ftmin_entry = ttk.Entry(input_row, style="Modern.TEntry", width=12)
    ftmin_entry.pack(side="left", fill="x", expand=True)

    calibration_number = [0.0]

    def on_tele_enter(event=None):
        try:
            val = float(tele_entry.get())
            cal = round(val / 0.00345, 4)
            calibration_number[0] = cal
            last_calibration_value[0] = cal
            last_calibration_source[0] = 'tele'
            messagebox.showinfo("Calibration Number", f"Calibration Number: {cal}")
        except Exception:
            messagebox.showerror("Error", "Please enter a valid number for Telecentric.")
    tele_entry.bind('<Return>', on_tele_enter)

    def on_line_speed_enter(event=None):
        try:
            F2 = float(line_speed_entry.get())
            result = 80000 * 60 * (1/F2) * (1/1000)
            last_calibration_value[0] = result
            last_calibration_source[0] = 'lens'
            messagebox.showinfo("Calibration Number", f"Calibration Number: {result}")
        except Exception:
            messagebox.showerror("Error", "Please enter a valid number for Lens.")
    line_speed_entry.bind('<Return>', on_line_speed_enter)

    def on_ftmin_enter(event=None):
        try:
            val = float(ftmin_entry.get())
            mmin = val * 0.3048
            messagebox.showinfo("ft/min to m/min", f"{val} ft/min = {mmin} m/min")
        except Exception:
            messagebox.showerror("Error", "Please enter a valid number for Line Speed (ft/min).")
    ftmin_entry.bind('<Return>', on_ftmin_enter)

    # Buttons row
    btn_row = ttk.Frame(tele_frame)
    btn_row.pack(fill="x", pady=(0, 5))
    tele_btn = ttk.Button(btn_row, text="Calculate Calibration", command=on_tele_enter)
    tele_btn.pack(side="left", expand=True, fill="x", padx=(0, 5))
    line_speed_btn = ttk.Button(btn_row, text="Calculate Calibration", command=on_line_speed_enter)
    line_speed_btn.pack(side="left", expand=True, fill="x", padx=(0, 5))
    ftmin_btn = ttk.Button(btn_row, text="Convert ft/min to m/min", command=on_ftmin_enter)
    ftmin_btn.pack(side="left", expand=True, fill="x")

    # --- DEV TAB: Image Position Sliders ---
    global dev_image_offset_x, dev_image_offset_y
    x_init, y_init = load_dev_settings()
    dev_image_offset_x = tk.IntVar(value=x_init)
    dev_image_offset_y = tk.IntVar(value=y_init)
    dev_slider_frame = ttk.Frame(dev_tab)
    dev_slider_frame.pack(fill="x", pady=(18, 8))
    ttk.Label(dev_slider_frame, text="Image X Offset", style="Modern.TLabel").pack(side="left", padx=(0, 8))
    x_slider = ttk.Scale(dev_slider_frame, from_=-200, to=400, orient="horizontal", variable=dev_image_offset_x, length=180)
    x_slider.pack(side="left", padx=(0, 18))
    ttk.Label(dev_slider_frame, text="Image Y Offset", style="Modern.TLabel").pack(side="left", padx=(0, 8))
    y_slider = ttk.Scale(dev_slider_frame, from_=-100, to=200, orient="horizontal", variable=dev_image_offset_y, length=180)
    y_slider.pack(side="left")

    def on_dev_slider_change(event=None):
        save_dev_settings(dev_image_offset_x.get(), dev_image_offset_y.get())
    x_slider.bind('<ButtonRelease-1>', on_dev_slider_change)
    y_slider.bind('<ButtonRelease-1>', on_dev_slider_change)
    dev_image_offset_x.trace_add('write', lambda *args: save_dev_settings(dev_image_offset_x.get(), dev_image_offset_y.get()))
    dev_image_offset_y.trace_add('write', lambda *args: save_dev_settings(dev_image_offset_x.get(), dev_image_offset_y.get()))

    # --- DEV TAB: Inspect Sample Data Button ---
    def inspect_sample_data():
        user = user_dropdown.get().strip() if isinstance(user_dropdown, ttk.Combobox) else ""
        project = project_dropdown.get().strip() if isinstance(project_dropdown, ttk.Combobox) else ""
        if not user or not project:
            messagebox.showerror("No Project Selected", "Please select a user and project first.")
            return
        json_path = os.path.join(BASE_DIR, user, "Todo", project, "Reports", "sample_info.json")
        if not os.path.exists(json_path):
            messagebox.showerror("Not Found", f"sample_info.json not found for this project.")
            return
        with open(json_path, 'r') as f:
            json_text = f.read()
        preview_canvas.delete("all")
        # Clear any loaded image state so it won't redraw behind the JSON view
        global original_image, last_canvas_image_id, last_resized_image, selected_square, resize_mode
        original_image = None
        last_canvas_image_id = None
        last_resized_image = None
        selected_square = None
        resize_mode = False
        # Create a Text widget for editing JSON
        text_widget = tk.Text(preview_canvas, wrap="none", font=("Consolas", 10), bg="#222b3a", fg="#FFFFFF", insertbackground="#FFFFFF", width=120, height=32, borderwidth=0, highlightthickness=0)
        text_widget.insert("1.0", json_text)
        text_widget_window = preview_canvas.create_window(10, 10, anchor="nw", window=text_widget, tags="json_text")
        # Add a button to return to image view, below the text widget
        def back_to_image():
            import json
            import re
            edited_text = text_widget.get("1.0", "end-1c")
            try:
                parsed = json.loads(edited_text)
                with open(json_path, 'w') as f:
                    f.write(json.dumps(parsed, indent=2))
            except Exception as e:
                messagebox.showerror("Invalid JSON", f"Could not save: {e}")
                return
            preview_canvas.delete("all")
            # Reload the currently loaded image and its squares
            base_name = name_entry.get().strip()
            user = user_dropdown.get().strip() if isinstance(user_dropdown, ttk.Combobox) else ""
            project = project_dropdown.get().strip() if isinstance(project_dropdown, ttk.Combobox) else ""
            base_image_dir = os.path.join(BASE_DIR, user, "Todo", project, "Images")
            before_path = os.path.join(base_image_dir, "Before Correction", f"{base_name}.png")
            if os.path.exists(before_path):
                img = Image.open(before_path)
            else:
                img = None
            if img:
                display_image(img, preview_canvas, keep_squares=False)
            # Reload squares from JSON
            locked_squares.clear()
            new_squares.clear()
            sample_key = None
            image_number = None
            match = re.search(r'sample[ _](\d+)', base_name.lower())
            img_match = re.search(r'image[ _](\d+)', base_name.lower())
            if match:
                sample_key = f"sample_{match.group(1)}"
            if img_match:
                image_number = img_match.group(1)
            if os.path.exists(json_path) and sample_key and image_number:
                try:
                    with open(json_path, 'r', encoding='utf-8') as f:
                        sample_info = json.load(f)
                    if sample_key in sample_info:
                        images = sample_info[sample_key].get("images", {})
                        if image_number in images and "squares" in images[image_number]:
                            for sq in images[image_number]["squares"]:
                                color = tuple(sq["color"]) if isinstance(sq["color"], list) else tuple(sq["color"])
                                locked_squares.append((sq["x0"], sq["y0"], sq["x1"], sq["y1"], color))
                except Exception:
                    pass
            redraw_canvas()
        back_btn = tk.Button(preview_canvas, text="Back to Image", command=back_to_image, bg="#222b3a", fg="#fff", font=("Segoe UI", 10, "bold"))
        # Place the button below the text widget
        preview_canvas.create_window(10, 670, anchor="nw", window=back_btn, tags="back_btn")

    inspect_btn = ttk.Button(dev_tab, text="Inspect Sample Data", command=inspect_sample_data)
    inspect_btn.pack(pady=(12, 0))

    # --- DEV TAB: Detection Coordinates ---
    detection_coord_frame = ttk.Frame(dev_tab)
    detection_coord_frame.pack(fill="x", pady=(18, 8))
    
    # Load saved coordinates
    x_coord_init, y_coord_init = load_detection_coordinates()
    detection_coord_x = tk.IntVar(value=x_coord_init)
    detection_coord_y = tk.IntVar(value=y_coord_init)
    
    ttk.Label(detection_coord_frame, text="Detection X", style="Modern.TLabel").pack(side="left", padx=(0, 8))
    detection_x_entry = ttk.Entry(detection_coord_frame, style="Modern.TEntry", width=8, textvariable=detection_coord_x)
    detection_x_entry.pack(side="left", padx=(0, 18))
    
    ttk.Label(detection_coord_frame, text="Detection Y", style="Modern.TLabel").pack(side="left", padx=(0, 8))
    detection_y_entry = ttk.Entry(detection_coord_frame, style="Modern.TEntry", width=8, textvariable=detection_coord_y)
    detection_y_entry.pack(side="left")
    
    def on_detection_coord_change(event=None):
        try:
            x_val = detection_coord_x.get()
            y_val = detection_coord_y.get()
            save_detection_coordinates(x_val, y_val)
        except Exception:
            pass
    
    detection_x_entry.bind('<KeyRelease>', on_detection_coord_change)
    detection_y_entry.bind('<KeyRelease>', on_detection_coord_change)
    detection_coord_x.trace_add('write', lambda *args: on_detection_coord_change())
    detection_coord_y.trace_add('write', lambda *args: on_detection_coord_change())

    # --- DEV TAB: Window Size Sliders (ensure visible) ---
    def on_window_size_change(event=None, root=gui_root):
        w = window_width_var.get()
        h = window_height_var.get()
        root.geometry(f"{w}x{h}")
        save_window_size(w, h)
    size_slider_frame = ttk.Frame(dev_tab)
    size_slider_frame.pack(fill="x", pady=(18, 8))
    ttk.Label(size_slider_frame, text="Window Width", style="Modern.TLabel").pack(side="left", padx=(0, 8))
    width_slider = ttk.Scale(size_slider_frame, from_=900, to=3000, orient="horizontal", variable=window_width_var, length=180)
    width_slider.pack(side="left", padx=(0, 18))
    ttk.Label(size_slider_frame, text="Window Height", style="Modern.TLabel").pack(side="left", padx=(0, 8))
    height_slider = ttk.Scale(size_slider_frame, from_=600, to=2000, orient="horizontal", variable=window_height_var, length=180)
    height_slider.pack(side="left")
    width_slider.bind('<ButtonRelease-1>', on_window_size_change)
    height_slider.bind('<ButtonRelease-1>', on_window_size_change)
    window_width_var.trace_add('write', lambda *args: on_window_size_change())
    window_height_var.trace_add('write', lambda *args: on_window_size_change())

    # --- DEV TAB: Reset Window Size Button ---
    def reset_window_size(root=gui_root):
        window_width_var.set(1600)
        window_height_var.set(870)
        root.geometry("1600x870")
        save_window_size(1600, 870)
    reset_btn = ttk.Button(dev_tab, text="Reset Window Size", command=reset_window_size)
    reset_btn.pack(pady=(8, 0))

    gui_root.mainloop()


def open_area_calculator():
    global screenshot
    if screenshot is None:
        messagebox.showerror("No Image", "Please take or select an image first.")
        return
    # Use the current screenshot for OCR
    ocr_source_image = screenshot
    
    # Use different crop coordinates based on image type
    if color_var.get() == "color":
        crop_box = (772, 787, 1272, 826)  # Color image coordinates
    else:
        crop_box = (774, 862, 1244, 886)  # Mono image coordinates (default)
    
    cropped_img = ocr_source_image.crop(crop_box)
    text = pytesseract.image_to_string(cropped_img).strip()
    if ':' in text:
        filename = text.split(':', 1)[-1].strip()
    else:
        filename = text.strip()
    # Always cut off the last 4 characters and add .jpg to avoid OCR misreading issues
    if len(filename) > 4:
        filename = filename[:-4] + '.jpg'
    folder = filename[0:13]
    full_path = os.path.join(r"D:\Cable Images", folder, "Defect", "Surface defect", filename)
    try:
        pil_img = Image.open(full_path)
    except FileNotFoundError:
        messagebox.showerror("File Not Found", f"File not found: {full_path}")
        return
    from areaCalculator import calculate_polygon_area_dialog, PolygonDrawer
    def on_area_mm2(area_mm2, size_entry):
        if area_mm2 is not None and size_entry is not None:
            size_entry.delete(0, 'end')
            size_entry.insert(0, f"{area_mm2:.4f}")
    # Custom dialog to set calibration value after creation
    def custom_area_dialog(pil_image, on_area=None, size_entry=None, calibration_value=None):
        max_w, max_h = 900, 700
        scale = min(max_w / pil_image.width, max_h / pil_image.height)
        resized_img = pil_image.resize((int(pil_image.width * scale), int(pil_image.height * scale)))
        result = {'area': None, 'mm2': None}
        def on_finish(area):
            result['area'] = area
        def on_area_mm2(mm2):
            result['mm2'] = mm2
            if on_area:
                on_area(mm2, size_entry)
        root = tk.Toplevel()
        root.title("Manual Defect Outliner - Area Calculator")
        app = PolygonDrawer(root, resized_img, scale, on_finish=on_finish, on_area_mm2=on_area_mm2, initial_calibration=calibration_value)
        root.grab_set()
        root.mainloop()
        return result['area']
    custom_area_dialog(pil_img, on_area=on_area_mm2, size_entry=size_text_entry, calibration_value=last_calibration_value[0])


# --- Main event handlers for square drawing, selection, resizing, and moving ---
def on_canvas_click(event):
    global square_start, square_rect, selected_square, resize_mode, move_anchor, move_start, resize_anchor, mouse_pressed, is_dragging
    if draw_square_mode:
        # Ignore normal click handler if in draw mode
        return
    if original_image is None:
        return
    canvas_width = 1000
    canvas_height = 500
    img_width, img_height = original_image.size
    scale = current_zoom * min(canvas_width/img_width, canvas_height/img_height)
    x, y = event.x, event.y
    rel_x, rel_y = canvas_to_image_coords(x, y, img_width, img_height, canvas_width, canvas_height, scale)
    mouse_pressed = True
    is_dragging = False
    # Only allow square editing if enabled
    if square_edit_enabled:
        # Check if clicking on a resize handle
        all_squares = locked_squares + new_squares
        if selected_square is not None and selected_square < len(all_squares):
            x0_img, y0_img, x1_img, y1_img, color = all_squares[selected_square]
            cx0, cy0 = image_to_canvas_coords(x0_img, y0_img, img_width, img_height, canvas_width, canvas_height, scale)
            cx1, cy1 = image_to_canvas_coords(x1_img, y1_img, img_width, img_height, canvas_width, canvas_height, scale)
            handle_size = 8
            handles = [
                (cx0, cy0), (cx1, cy0), (cx0, cy1), (cx1, cy1)
            ]
            for idx, (hx, hy) in enumerate(handles):
                if abs(x - hx) <= handle_size and abs(y - hy) <= handle_size:
                    resize_mode = True
                    resize_anchor = idx
                    move_anchor = False
                    move_start = None
                    return
            # Center dot for moving
            center_x = (cx0 + cx1) // 2
            center_y = (cy0 + cy1) // 2
            center_size = 10
            if abs(x - center_x) <= center_size and abs(y - center_y) <= center_size:
                move_anchor = True
                move_start = (rel_x, rel_y)
                resize_mode = False
                resize_anchor = None
                return
        # Check if clicking inside any square (for selection)
        found = False
        all_squares = locked_squares + new_squares
        for i, (x0_img, y0_img, x1_img, y1_img, color) in enumerate(all_squares):
            left, right = sorted([x0_img, x1_img])
            top, bottom = sorted([y0_img, y1_img])
            if left <= rel_x <= right and top <= rel_y <= bottom:
                # Check if this square is editable based on current mode
                if current_image_folder_type == 'before':
                    # In Before Correction, all squares are editable
                    selected_square = i
                    draw_resize_handles_global(selected_square)
                    found = True
                    break
                elif current_image_folder_type == 'after':
                    # In After Correction, only the most recent new square is editable
                    if i >= len(locked_squares) and i == len(all_squares) - 1:
                        selected_square = i
                        draw_resize_handles_global(selected_square)
                        found = True
                        break
                    # Old squares are not selectable in After Correction
                else:
                    # Default case - allow selection
                    selected_square = i
                    draw_resize_handles_global(selected_square)
                    found = True
                    break
        if found:
            return
        # Otherwise, just deselect any selected square and start panning
        selected_square = None
        resize_mode = False
        move_anchor = False
        resize_anchor = None
        move_start = None
        draw_resize_handles_global(None)
        redraw_canvas()
    # Always allow panning
    on_mouse_down(event)

def on_canvas_motion(event):
    global square_start, square_rect, selected_square, resize_mode, move_anchor, move_start, resize_anchor, mouse_pressed, is_dragging
    if original_image is None:
        return
    if not mouse_pressed:
        return
    # Only allow square editing if enabled
    if square_edit_enabled:
        # If no square is selected and not resizing/moving, pan the image
        if selected_square is None and not resize_mode and not move_anchor:
            on_mouse_move(event)
            return
        is_dragging = True
        canvas_width = 1000
        canvas_height = 500
        img_width, img_height = original_image.size
        scale = current_zoom * min(canvas_width/img_width, canvas_height/img_height,)
        x, y = event.x, event.y
        rel_x, rel_y = canvas_to_image_coords(x, y, img_width, img_height, canvas_width, canvas_height, scale)
        if square_start is not None and square_rect is not None:
            # Drawing a new square
            x0, y0 = square_start
            cx0, cy0 = image_to_canvas_coords(x0, y0, img_width, img_height, canvas_width, canvas_height, scale)
            preview_canvas.coords(square_rect, cx0, cy0, x, y)
        elif resize_mode and selected_square is not None and resize_anchor is not None:
            # Resizing selected square
            all_squares = locked_squares + new_squares
            if selected_square < len(all_squares):
                x0_img, y0_img, x1_img, y1_img, color = all_squares[selected_square]
                # Check if this square is editable
                if current_image_folder_type == 'before' or (current_image_folder_type == 'after' and selected_square >= len(locked_squares) and selected_square == len(all_squares) - 1):
                    coords = [x0_img, y0_img, x1_img, y1_img]
                    if resize_anchor == 0:
                        coords[0], coords[1] = rel_x, rel_y
                    elif resize_anchor == 1:
                        coords[2], coords[1] = rel_x, rel_y
                    elif resize_anchor == 2:
                        coords[0], coords[3] = rel_x, rel_y
                    elif resize_anchor == 3:
                        coords[2], coords[3] = rel_x, rel_y
                    # Update the appropriate list based on which square was selected
                    if selected_square < len(locked_squares):
                        # Updating a locked square in Before Correction mode
                        locked_squares[selected_square] = (*coords, color)
                    else:
                        # Updating a new square
                        new_idx = selected_square - len(locked_squares)
                        new_squares[new_idx] = (*coords, color)
                    redraw_canvas()
        elif move_anchor and selected_square is not None and move_start is not None:
            # Moving selected square
            all_squares = locked_squares + new_squares
            if selected_square < len(all_squares):
                x0_img, y0_img, x1_img, y1_img, color = all_squares[selected_square]
                # Check if this square is editable
                if current_image_folder_type == 'before' or (current_image_folder_type == 'after' and selected_square >= len(locked_squares) and selected_square == len(all_squares) - 1):
                    dx = rel_x - move_start[0]
                    dy = rel_y - move_start[1]
                    # Update the appropriate list based on which square was selected
                    if selected_square < len(locked_squares):
                        # Moving a locked square in Before Correction mode
                        locked_squares[selected_square] = (x0_img + dx, y0_img + dy, x1_img + dx, y1_img + dy, color)
                    else:
                        # Moving a new square
                        new_idx = selected_square - len(locked_squares)
                        new_squares[new_idx] = (x0_img + dx, y0_img + dy, x1_img + dx, y1_img + dy, color)
            move_start = (rel_x, rel_y)
            redraw_canvas()
    else:
        # Always allow panning
        on_mouse_move(event)

def on_canvas_release(event):
    global square_start, square_rect, selected_square, resize_mode, move_anchor, move_start, resize_anchor, mouse_pressed, is_dragging
    if original_image is None:
        return
    # Only allow square editing if enabled
    if square_edit_enabled:
        # If no square is selected and not resizing/moving, finish panning
        if selected_square is None and not resize_mode and not move_anchor:
            on_mouse_release(event)
            return
        mouse_pressed = False
        is_dragging = False
        canvas_width = 1000
        canvas_height = 500
        img_width, img_height = original_image.size
        scale = current_zoom * min(canvas_width/img_width, canvas_height/img_height)
        x, y = event.x, event.y
        rel_x, rel_y = canvas_to_image_coords(x, y, img_width, img_height, canvas_width, canvas_height, scale)
        if square_start is not None and square_rect is not None:
            # Finish drawing new square
            rel_x0, rel_y0 = square_start
            rel_x1, rel_y1 = rel_x, rel_y
            new_squares.append((rel_x0, rel_y0, rel_x1, rel_y1, picked_color))
            preview_canvas.delete("temp_square")
            square_start = None
            square_rect = None
            redraw_canvas()
        elif resize_mode or move_anchor:
            resize_mode = False
            resize_anchor = None
            move_anchor = False
            move_start = None
            redraw_canvas()
    else:
        # Always allow panning
        on_mouse_release(event)

def on_square_double_click(event):
    global selected_square
    if original_image is None:
        return
    if not square_edit_enabled:
        return  # Block editing if not Before Correction
    canvas_width = 1000
    canvas_height = 500
    img_width, img_height = original_image.size
    scale = current_zoom * min(canvas_width/img_width, canvas_height/img_height)
    x, y = event.x, event.y
    rel_x, rel_y = canvas_to_image_coords(x, y, img_width, img_height, canvas_width, canvas_height, scale)
    all_squares = locked_squares + new_squares
    for i, (x0_img, y0_img, x1_img, y1_img, color) in enumerate(all_squares):
        left, right = sorted([x0_img, x1_img])
        top, bottom = sorted([y0_img, y1_img])
        if left <= rel_x <= right and top <= rel_y <= bottom:
            # Check if this square is editable based on current mode
            if current_image_folder_type == 'before':
                # In Before Correction, all squares are editable
                selected_square = i
                draw_resize_handles_global(selected_square)
                redraw_canvas()
                return
            elif current_image_folder_type == 'after':
                # In After Correction, only the most recent new square is editable
                if i >= len(locked_squares) and i == len(all_squares) - 1:
                    selected_square = i
                    draw_resize_handles_global(selected_square)
                    redraw_canvas()
                    return
                # Old squares are not selectable in After Correction
            else:
                # Default case - allow selection
                selected_square = i
                draw_resize_handles_global(selected_square)
                redraw_canvas()
                return
    selected_square = None
    draw_resize_handles_global(None)
    redraw_canvas()

def on_canvas_right_click(event):
    global selected_square
    # Deselect any selected square
    selected_square = None
    redraw_canvas()

def replace_text_preserve_format(doc, replacements):
    for para in doc.paragraphs:
        for run in para.runs:
            for old_text, new_text in replacements.items():
                if old_text in run.text:
                    run.text = run.text.replace(old_text, new_text)

def update_square_controls():
    global pick_color_btn, image_is_saved
    # Only allow color picking and drawing squares if After Correction AND image is saved
    if current_image_folder_type == 'after' and image_is_saved:
        pick_color_btn.config(state='normal')
        draw_square_btn.config(state='normal')
    else:
        pick_color_btn.config(state='disabled')
        draw_square_btn.config(state='disabled')
    # Allow editing squares in both After and Before Correction, but only if image is saved
    global square_edit_enabled
    square_edit_enabled = (current_image_folder_type in ['before', 'after'] and image_is_saved)

# Add this function after the imports and before the other functions
def detect_image_type(image):
    """
    Automatically detect if an image is color or mono using the saved detection coordinates.
    Returns 'color' or 'mono' based on pixel brightness at that location.
    """
    try:
        # Convert to RGB if it's not already
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Get saved detection coordinates
        x_coord, y_coord = load_detection_coordinates()
        
        # Get image dimensions
        width, height = image.size
        
        # Check if coordinates are within image bounds
        if width <= x_coord or height <= y_coord:
            print(f"Image too small for detection: {width}x{height}, need at least {x_coord}x{y_coord}")
            return 'mono'  # Default to mono if image is too small
        
        # Get pixel at saved coordinates
        pixel = image.getpixel((x_coord, y_coord))
        
        # Extract RGB values
        if len(pixel) >= 3:
            r, g, b = pixel[:3]
        else:
            r = g = b = pixel[0] if isinstance(pixel, (int, float)) else 0
        
        print(f"Pixel at ({x_coord}, {y_coord}): RGB({r}, {g}, {b})")
        
        # Check brightness using your exact logic
        if r < 50 and g < 50 and b < 50:  # black
            return "mono"
        elif r > 200 and g > 200 and b > 200:  # white
            return "color"
        else:
            return "mono"  # Default to mono for unknown cases
            
    except Exception as e:
        print(f"Error detecting image type: {e}")
        return 'mono'  # Default to mono on error

if __name__ == "__main__":
    open_save_gui()