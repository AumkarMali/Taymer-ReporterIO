# ReporterIO

## Functions

- **Take and Edit Screenshots:**  
  Capture screenshots or select images, then annotate digits, add colored rectangles, and adjust them as needed.

- **Draw and Measure Defects:**  
  Draw polygons on accurate sized images to outline defects. The program calculates the area in pixels then converts to mm², using calibration values you provide (or calculated).

- **Image Cropping Tool:**  
  Launch a dedicated cropper to manually crop and rotate cable images before saving.

- **Image Annotation:**  
  Add defect counts, diameter, setpoints, and other information directly onto images. Special digit images (for size number) are used for clear, consistent labeling.

- **Project and Sample Management:**  
  Organize work by user and project. Each project keeps its own images, a `sample_info.json` file with all sample data (the defect type for the specific image and the cable diameter), and (once reported) a word document report.

- **Automatic Diameter Extraction:**  
  The program can automatically read and extract sample diameters from images using OCR, and then save those values in the `sample_info.json` file (this occurs when report button is clicked).

- **Report Generation:**  
  Automatically fills out a Word report template with sample and image data, including company, city, and country (looked up online), and launches the report for you.

- **Settings and Customization:**  
  Window size, image offsets, and other settings are saved between sessions. Advanced controls are available in a "Dev" tab.

- **Easy Launch:**  
  Download libraries using command `pip install -r requirements.txt`

  Run through command line with `py main.py`

  Or use `run.exe` to start the main app with one click, no console window. To set this .exe up...
  1. Go to terminal in project directory and enter `pyinstaller --onefile --windowed --icon=logo.ico run.py`
  2. Drag run.exe out of the dist folder and into the project directory where main.py is located.
  3. Create a shortcut of run.exe and put it in desktop or taskbar

## Additional Details

- **Data Files:**  
  - `sample_info.json`: Stores all sample and image info for each project.
  - `last_session.json`: Remembers your last-used user, project, and window settings.
  - `digits/`: Contains digit images for labeling measurements on photos.
  - `logo.png`/`logo.ico`: Used as the app icon.

- **Main Scripts:**  
  - `main.py`: The main GUI for all image and project management.
  - `cropper.py`: The cable image cropper tool.
  - `edit.py`: Handles image annotation and digit rendering.
  - `report.py`: Automates Word report creation.
  - `getSampleDiam.py`: Extracts diameters from images.
  - `countryAddress.py`: Looks up company city and country online.

## Changes for usage
run.py: change `main_script` to the file location of main.py, change `python_path` to file location of python.exe

main.py: change BASE_DIR to location of users


