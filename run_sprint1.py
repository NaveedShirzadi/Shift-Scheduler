"""Run our original Sprint 1 scheduler without changing its files."""
import subprocess
import sys
from pathlib import Path

folder = Path(__file__).parent / 'sprint1'
subprocess.run([sys.executable, 'run_scheduleTest.py'], cwd=folder, check=True)
