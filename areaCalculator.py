from PIL import Image, ImageTk
import pytesseract
import tkinter as tk
from tkinter import messagebox
import os
import tkinter.ttk as ttk

last_area_value = None

def configure_styles():
    style = ttk.Style()
    style.theme_use('clam')
    primary_color = "#007ACC"
    accent_color = "#FFA000"
    bg_color = "#1E1E1E"
    surface_color = "#252526"
    input_bg = "#333333"
    text_color = "#FFFFFF"
    text_secondary = "#CCCCCC"
    style.configure(".", background=bg_color, foreground=text_color)
    style.configure("Primary.TButton", background=primary_color, foreground=text_color, borderwidth=0, focuscolor=primary_color, padding=(20, 10))
    style.map("Primary.TButton", background=[('active', '#005999'), ('pressed', '#004880')])
    style.configure("Secondary.TButton", background=accent_color, foreground=text_color, borderwidth=0, focuscolor=accent_color, padding=(15, 8))
    style.map("Secondary.TButton", background=[('active', '#CC8000'), ('pressed', '#995F00')])
    style.configure("Modern.TEntry", fieldbackground=input_bg, foreground=text_color, bordercolor=primary_color, lightcolor=primary_color, darkcolor=primary_color, borderwidth=1, padding=8)
    style.configure("Modern.TCombobox", fieldbackground=input_bg, background=input_bg, foreground=text_color, selectbackground=primary_color, selectforeground=text_color, arrowcolor=text_color, borderwidth=1, padding=8)
    style.map("Modern.TCombobox", fieldbackground=[('readonly', input_bg)], selectbackground=[('readonly', primary_color)], selectforeground=[('readonly', text_color)])
    style.configure("Heading.TLabel", background=bg_color, foreground=accent_color, font=('Segoe UI', 16, 'bold'))
    style.configure("Modern.TLabel", background=bg_color, foreground=text_color, font=('Segoe UI', 10))
    style.configure("Card.TFrame", background=surface_color, relief="solid", borderwidth=1)
    style.configure("TCheckbutton", background=bg_color, foreground=text_color)
    style.map("TCheckbutton", background=[('active', bg_color)], foreground=[('active', accent_color)])

class PolygonDrawer:
    def __init__(self, root, pil_image, scale_factor, on_finish=None, on_area_mm2=None, initial_calibration=None):
        self.root = root
        self.base_scale = scale_factor
        self.current_zoom = 1.0
        self.pan_x = 0
        self.pan_y = 0
        self.pan_start = None
        self.points = []  # image coordinates (float)
        self.original_points = []  # for area calculation (int)
        self.selected_points = set()  # indices of selected points
        self.pil_image = pil_image
        self.tk_image = ImageTk.PhotoImage(pil_image)
        self.on_finish = on_finish
        self.on_area_mm2 = on_area_mm2
        self.last_mm2 = None
        self.initial_calibration = initial_calibration

        self.canvas = tk.Canvas(root, width=pil_image.width, height=pil_image.height)
        self.canvas.pack()
        self.image_id = self.canvas.create_image(0, 0, anchor="nw", image=self.tk_image)
        self.canvas.focus_set()

        self.label = tk.Label(root, text="Click to outline. Press Enter to calculate area.", font=("Arial", 12))
        self.label.pack(pady=10)

        self.area_label = tk.Label(root, text="", font=("Arial", 12, "bold"))
        self.area_label.pack(pady=(5, 0))
        self.calib_frame = tk.Frame(root)
        self.calib_frame.pack_forget()
        self.calib_label = tk.Label(self.calib_frame, text="Calibration (pixels per mm):", font=("Arial", 11))
        self.calib_label.pack(side="left")
        self.calib_entry = tk.Entry(self.calib_frame, width=10)
        self.calib_entry.pack(side="left", padx=(5, 0))
        self.mm2_label = tk.Label(root, text="", font=("Arial", 12, "bold"))
        self.mm2_label.pack_forget()

        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<Return>", self.finish_polygon)
        self.canvas.bind("<MouseWheel>", self.on_zoom)
        self.canvas.bind("<ButtonPress-3>", self.start_pan)
        self.canvas.bind("<B3-Motion>", self.do_pan)
        self.canvas.bind("<ButtonRelease-3>", self.end_pan)
        self.root.bind("<BackSpace>", self.delete_selected_points)
        self.root.bind("<Control-z>", self.undo_last_point)
        self.area_px2 = None
        self.polygon_closed = False

        self.done_btn = tk.Button(root, text="Done", font=("Arial", 11, "bold"), command=self.send_to_main_gui)
        self.done_btn.pack(pady=(10, 0))
        self.done_btn.pack_forget()

    def to_canvas(self, x, y):
        scale = self.base_scale * self.current_zoom
        return x * scale + self.pan_x, y * scale + self.pan_y

    def from_canvas(self, x, y):
        scale = self.base_scale * self.current_zoom
        return (x - self.pan_x) / scale, (y - self.pan_y) / scale

    def redraw(self):
        # Redraw image
        scale = self.base_scale * self.current_zoom
        w, h = int(self.pil_image.width * scale), int(self.pil_image.height * scale)
        resized = self.pil_image.resize((w, h), Image.Resampling.LANCZOS)
        self.tk_image = ImageTk.PhotoImage(resized)
        self.canvas.itemconfig(self.image_id, image=self.tk_image)
        self.canvas.coords(self.image_id, self.pan_x, self.pan_y)
        # Redraw points and lines
        self.canvas.delete("point")
        self.canvas.delete("polyline")
        canvas_points = [self.to_canvas(x, y) for (x, y) in self.points]
        for i, (cx, cy) in enumerate(canvas_points):
            color = 'yellow' if i in self.selected_points else 'red'
            self.canvas.create_oval(cx-4, cy-4, cx+4, cy+4, fill=color, tags="point")
            if i > 0:
                prev_cx, prev_cy = canvas_points[i-1]
                self.canvas.create_line(prev_cx, prev_cy, cx, cy, fill='blue', tags="polyline")
        # If polygon is closed, draw closing line
        if len(canvas_points) > 2 and self.polygon_closed:
            cx0, cy0 = canvas_points[0]
            cx1, cy1 = canvas_points[-1]
            self.canvas.create_line(cx1, cy1, cx0, cy0, fill='blue', tags="polyline")

    def on_canvas_click(self, event):
        # Try to select/deselect a point if near, else add a new point
        x, y = self.from_canvas(event.x, event.y)
        canvas_points = [self.to_canvas(px, py) for (px, py) in self.points]
        for i, (cx, cy) in enumerate(canvas_points):
            dist = ((cx - event.x) ** 2 + (cy - event.y) ** 2) ** 0.5
            if dist < 10:
                if i in self.selected_points:
                    self.selected_points.remove(i)
                else:
                    self.selected_points.add(i)
                self.redraw()
                return
        # Not near any point, add a new point only if inside image bounds
        if 0 <= x < self.pil_image.width and 0 <= y < self.pil_image.height:
            self.points.append((x, y))
            ox, oy = int(x / self.base_scale), int(y / self.base_scale)
            self.original_points.append((ox, oy))
            self.polygon_closed = False
            self.selected_points.clear()
            self.redraw()

    def delete_selected_points(self, event=None):
        if not self.selected_points:
            return
        # Remove from both points and original_points
        indices = sorted(self.selected_points, reverse=True)
        for idx in indices:
            del self.points[idx]
            del self.original_points[idx]
        self.selected_points.clear()
        self.polygon_closed = False
        self.redraw()

    def finish_polygon(self, event=None):
        if self.polygon_closed:
            self.root.destroy()
            return
        if len(self.points) > 2:
            self.polygon_closed = True
            self.redraw()
            area_px2 = self.calculate_area()
            self.area_px2 = area_px2
            self.label.config(text=f"Polygon area (px²): {area_px2:.2f}")
            self.area_label.config(text=f"Area: {area_px2:.2f} px²")
            self.calib_frame.pack(pady=(5, 0))
            self.mm2_label.pack(pady=(5, 0))
            self.done_btn.pack(pady=(10, 0))
            self.calib_entry.delete(0, 'end')
            if self.initial_calibration is not None:
                self.calib_entry.insert(0, str(self.initial_calibration))
            self.calib_entry.focus_set()
            self.calib_entry.bind('<KeyRelease>', self.update_mm2)
            self.update_mm2()
            global last_area_value
            last_area_value = area_px2
            if self.on_finish:
                self.on_finish(area_px2)
            # Rebind Enter to close window after polygon is finished
            self.canvas.unbind('<Return>')
            self.root.bind('<Return>', lambda e: self.root.destroy())
        else:
            messagebox.showwarning("Not enough points", "You need at least 3 points to form a polygon.")

    def on_zoom(self, event):
        # Zoom in/out centered on mouse
        old_zoom = self.current_zoom
        if event.delta > 0:
            self.current_zoom *= 1.1
        else:
            self.current_zoom /= 1.1
        # Clamp zoom
        self.current_zoom = max(0.1, min(self.current_zoom, 10.0))
        # Adjust pan so zoom is centered on mouse
        scale = self.base_scale * old_zoom
        new_scale = self.base_scale * self.current_zoom
        mouse_x, mouse_y = event.x, event.y
        rel_x = (mouse_x - self.pan_x) / scale
        rel_y = (mouse_y - self.pan_y) / scale
        self.pan_x = mouse_x - rel_x * new_scale
        self.pan_y = mouse_y - rel_y * new_scale
        # Do NOT update self.points here!
        self.redraw()

    def start_pan(self, event):
        self.pan_start = (event.x, event.y)

    def do_pan(self, event):
        if self.pan_start:
            dx = event.x - self.pan_start[0]
            dy = event.y - self.pan_start[1]
            self.pan_x += dx
            self.pan_y += dy
            self.pan_start = (event.x, event.y)
            self.redraw()

    def end_pan(self, event):
        self.pan_start = None

    def update_mm2(self, event=None):
        try:
            calibration = float(self.calib_entry.get())
            if calibration > 0 and self.area_px2 is not None:
                area_mm2 = self.area_px2 / (calibration ** 2)
                self.mm2_label.config(text=f"Area: {area_mm2:.4f} mm²")
                self.last_mm2 = area_mm2
                # Do not close the window here
                if self.on_area_mm2:
                    self.on_area_mm2(area_mm2)
            else:
                self.mm2_label.config(text="")
                self.last_mm2 = None
        except Exception:
            self.mm2_label.config(text="")
            self.last_mm2 = None

    def calculate_area(self):
        x_y = self.original_points
        n = len(x_y)
        area = 0.5 * abs(sum(x_y[i][0] * x_y[(i + 1) % n][1] - x_y[(i + 1) % n][0] * x_y[i][1] for i in range(n)))
        return area

    def send_to_main_gui(self):
        # Only send if calibration and area are valid
        try:
            calibration = float(self.calib_entry.get())
            if calibration > 0 and self.area_px2 is not None:
                area_mm2 = self.area_px2 / (calibration ** 2)
                if self.on_area_mm2:
                    self.on_area_mm2(area_mm2)
                self.root.destroy()
        except Exception:
            pass

    def undo_last_point(self, event=None):
        if self.points:
            self.points.pop()
            if self.original_points:
                self.original_points.pop()
            self.selected_points.clear()
            self.polygon_closed = False
            self.redraw()

def calculate_polygon_area_dialog(pil_image, on_area=None, size_entry=None):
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
    app = PolygonDrawer(root, resized_img, scale, on_finish=on_finish, on_area_mm2=on_area_mm2)
    root.grab_set()
    root.mainloop()
    # Do not call on_area here; it is called by the button in the dialog.
    return result['area']