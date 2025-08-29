import sys
import pyautogui
import subprocess
import time
import pyperclip

# === CONFIG ===
url = "https://qbuild.ca/ERP/CRMTaymer/Blank.aspx"
password = "TaymerCoop1!"
company_name = sys.argv[1] if len(sys.argv) > 1 else "Default Company"
city = ''
country = ''

# === STEP 1: Open Chrome (or bring to front if already open) ===
subprocess.Popen(['start', 'chrome'], shell=True)
time.sleep(2)  # Wait for Chrome to open

# === STEP 3: Type URL and press Enter ===
pyperclip.copy(url)
pyautogui.hotkey('ctrl', 'v')
pyautogui.press('enter')
time.sleep(1)
pyperclip.copy(password)
pyautogui.hotkey('ctrl', 'v')
pyautogui.press('enter')
time.sleep(2)
pyautogui.hotkey('ctrl', 'f')
pyautogui.typewrite('Customer')
time.sleep(0.5)
pyautogui.press('enter')
pyautogui.press('esc')
pyautogui.press('enter')
pyautogui.press('enter')
time.sleep(0.5)
pyperclip.copy(company_name)
time.sleep(0.5)
pyautogui.hotkey('ctrl', 'v')
time.sleep(0.5)
pyautogui.press('enter')


time.sleep(1)
pyautogui.hotkey('ctrl', 'shift', 'i')
time.sleep(2)
pyautogui.hotkey('ctrl', 'f')
pyautogui.typewrite('k-hierarchy-cell')
time.sleep(0.5)
pyautogui.press('enter')
time.sleep(0.5)
pyautogui.press('enter')
time.sleep(0.5)
pyautogui.press('esc')
pyautogui.press('down', presses=9, interval=0.1)


# === Copy city ===
pyautogui.hotkey('ctrl', 'c')
city_html = pyperclip.paste()
city = city_html.split('>')[1].split('<')[0] if '>' in city_html and '<' in city_html else city_html


# === Copy country ===
pyautogui.press('down', presses=1, interval=0.1)
pyautogui.hotkey('ctrl', 'c')
country_html = pyperclip.paste()
country = country_html.split('>')[1].split('<')[0] if '>' in country_html and '<' in country_html else country_html


pyautogui.hotkey('ctrl', 'w')
print(f"City:{city}")
print(f"Country:{country}")
