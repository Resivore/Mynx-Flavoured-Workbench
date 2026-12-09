import ctypes
import logging
import sys
from pathlib import Path

repo = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo))
try:
    from tools.deployment.desktop import main
    main(repo)
except Exception as exc:
    logging.exception("Desktop startup failed")
    ctypes.windll.user32.MessageBoxW(None, str(exc), "Mynx Workbench startup", 16)
