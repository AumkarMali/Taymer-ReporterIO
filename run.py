import subprocess
import sys
import os

# Path to the main Python file you want to run
main_script = r"C:\Users\visio\PycharmProjects\ReporterIO\main.py"

# Path to the Python executable (hardcoded)
python_path = r"C:\Program Files\Python311\python.exe"  # Or wherever your working Python is

if sys.platform == "win32":
    creationflags = subprocess.CREATE_NO_WINDOW
else:
    creationflags = 0

# Run main.py using the specified Python
subprocess.run([python_path, main_script], creationflags=creationflags)
