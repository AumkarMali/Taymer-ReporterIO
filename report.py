import pyautogui
import subprocess
import time
import os
import re
from datetime import datetime
import json
import sys
import shutil

# === CONFIG ===
# Accept arguments: sample_desc, company_name, image_folder_path
sample_desc = sys.argv[1]
company_name = sys.argv[2]
image_folder_path = sys.argv[3]


# Determine reports folder path from image_folder_path
reports_folder_path = os.path.normpath(os.path.join(image_folder_path, '..', '..', 'Reports'))
# Set doc_path to the Reports folder for the current project, using company name without parentheses/month-year
script_dir = os.path.dirname(os.path.abspath(__file__))
doc_template = os.path.join(script_dir, 'Surface Inspection Feasibility Study.docm')
# Remove parentheses and their contents from company_name
company_name_clean = re.sub(r'\s*\([^)]*\)', '', company_name).strip()
doc_filename = f"{company_name_clean} Surface Inspection Feasibility Study.docm"
doc_path = os.path.join(reports_folder_path, doc_filename)
if os.path.exists(doc_path):
    os.remove(doc_path)
shutil.copyfile(doc_template, doc_path)

#Get city and country
#RUN TO GET COUNTRY AND CITY
process = subprocess.Popen(
    ['python', 'countryAddress.py', company_name],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True
)

# Capture output and errors
stdout, stderr = process.communicate()

# Optional: Show full output
print("Full Script Output:\n", stdout)

# Extract city and country from the printed output
city, country = None, None
for line in stdout.splitlines():
    if line.startswith("City:"):
        city = line.replace("City:", "").strip()
    elif line.startswith("Country:"):
        country = line.replace("Country:", "").strip()

# Show final result
print("\nExtracted Data:")
print("City:", city)
print("Country:", country)

# Show any error if occurred
if stderr:
    print("\nErrors:\n", stderr)

city = city or ""
country = country or ""

# UPDATE THE JSON FILE WITH DIAMETERS
subprocess.run(["python", "getSampleDiam.py", image_folder_path, reports_folder_path])

# Load sample_info.json from the Reports folder
sample_info_path = os.path.join(reports_folder_path, 'sample_info.json')
try:
    with open(sample_info_path, "r") as f:
        sample_info = json.load(f)
except Exception:
    sample_info = {}

# === STEP 1: Open Word Document ===
subprocess.Popen(['start', '', doc_path], shell=True)
time.sleep(8)


# === STEP 2: Go to Page 2 ===
pyautogui.hotkey('ctrl', 'g')
pyautogui.typewrite('2')
pyautogui.press('enter')
pyautogui.press('esc')

pyautogui.press('down', presses=15, interval=0.05)

# === STEP 3: Run Macro ===
pyautogui.hotkey('alt', 'f8')

pyautogui.press('down', presses=3, interval=0.1)
pyautogui.press('enter')

pyautogui.typewrite(image_folder_path)
pyautogui.press('enter')


# === STEP 4: Build Sample Image Count Map ===
max_samples = 0
images_per_sample = {}

for file_name in os.listdir(image_folder_path):
    if file_name.lower().endswith(('.png', '.jpg', '.jpeg')):
        match = re.search(r'sample\s*(\d+).*image\s*(\d+)', file_name.lower())
        if match:
            sample_num = int(match.group(1))
            image_num = int(match.group(2))
            if sample_num > max_samples:
                max_samples = sample_num
            sample_key = f"sample_{sample_num}"
            # Get type from sample_info if available (new structure)
            image_type = sample_info.get(sample_key, {}).get("images", {}).get(str(image_num), {}).get("type", "Defect")
            if sample_num not in images_per_sample:
                images_per_sample[sample_num] = (0, {})
            current_count = images_per_sample[sample_num][0]
            image_types = images_per_sample[sample_num][1]
            image_types[image_num] = image_type
            images_per_sample[sample_num] = (max(current_count, image_num), image_types)


# === STEP 5: Type Sample Count ===
pyautogui.typewrite(str(max_samples))
pyautogui.press('enter')

# === STEP 6: Loop through Samples and Type Info ===
for x in range(1, max_samples + 1):
    sample_key = f"sample_{x}"
    diameter = sample_info.get(sample_key, {}).get("diameter", "")
    diameter_str = str(diameter) if diameter != "" else "?"

    pyautogui.typewrite(f"{sample_desc}, ~{diameter_str} mm")
    pyautogui.press('enter')

    pyautogui.press('right')
    pyautogui.press('enter')

    num_images = images_per_sample.get(x, (0, {}))[0]
    pyautogui.typewrite(str(num_images))
    pyautogui.press('enter')

    image_types = images_per_sample.get(x, (0, {}))[1]
    for img_num in range(1, num_images + 1):
        img_type = image_types.get(img_num, "Defect")
        pyautogui.typewrite(img_type)
        pyautogui.press('enter')

#THIS IS THE CODE FOR PAGE BREAKS

for sample in images_per_sample:
    if images_per_sample[sample][0] > 1:
        time.sleep(1)
        pyautogui.hotkey('ctrl', 'f')

        for j in range(2, int(images_per_sample[sample][0]) + 1):
            type = "Sample " + str(sample) + ", Image " + str(j)
            print(type)

            pyautogui.hotkey('ctrl', 'f')
            pyautogui.typewrite(type)

            pyautogui.press('enter')
            pyautogui.press('esc')

            if not (sample == max_samples and j == images_per_sample[sample][0]):
                pyautogui.press('down')

                pyautogui.hotkey('ctrl', 'up')

                pyautogui.hotkey('ctrl', 'enter')

pyautogui.hotkey('ctrl', 'f')
pyautogui.typewrite('Table of Contents')
pyautogui.press('enter')
pyautogui.press('esc')
pyautogui.press('up')
pyautogui.press('down', presses=2, interval=0.1)
pyautogui.press('right', presses=2, interval=0.1)
pyautogui.hotkey('alt', 'shift', 'u')
pyautogui.press('down')
pyautogui.press('enter')
pyautogui.press('down')
pyautogui.press('enter')


pyautogui.hotkey('ctrl', 'g')
pyautogui.typewrite('0')
pyautogui.press('enter')
pyautogui.press('esc')
pyautogui.press('down', presses=8)
pyautogui.press('backspace', presses=7)
pyautogui.typewrite(company_name)
pyautogui.press('left', presses=len(company_name))
pyautogui.press('down', presses=1)
pyautogui.press('right', presses=13)
pyautogui.press('backspace', presses=13)
pyautogui.typewrite(city + ", " + country)

pyautogui.press('left', presses=len(city + ", " + country))


pyautogui.press('down', presses=2)
pyautogui.press('right', presses=11)
pyautogui.press('backspace', presses=11)

today = datetime.today().strftime("%Y%m%d")
pyautogui.typewrite(str(today) + "-00") 


print("✅ Done — sent all sample data")

