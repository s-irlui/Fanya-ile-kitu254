"""Run backend checks using the project environment when installed."""
import subprocess
import sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
python=root/".venv/bin/python"
raise SystemExit(subprocess.call([str(python) if python.is_file() else sys.executable,"-m","unittest","discover","-s","backend","-v"],cwd=root))
