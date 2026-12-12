"""Where models and downloads live. Two environment variables, both optional:

    BANGLISH_MODELS_DIR   model weights and the Python environments (default ~/BanglishModels)
    BANGLISH_DATA_DIR     downloaded datasets (default $BANGLISH_MODELS_DIR/.datasets)

The JSON configs write ${BANGLISH_MODELS_DIR} where a path depends on the machine.
"""
import json, os, sys
from pathlib import Path

def _tilde(p):
    """Paths under the home folder keep a leading ~, so saved settings never hold a user name."""
    home = str(Path.home()); p = os.path.expanduser(p).rstrip("/")
    return "~" + p[len(home):] if p == home or p.startswith(home + "/") else p

MODELS = _tilde(os.environ.get("BANGLISH_MODELS_DIR") or "~/BanglishModels")
DATA_DIR = Path(os.environ.get("BANGLISH_DATA_DIR") or MODELS + "/.datasets").expanduser()

def need(path):
    """Stops with a hint when a test set has not been built yet."""
    if not Path(path).exists(): sys.exit(f"Missing {path}. Build the test sets first: see bench/README.md, step 4.")
    return path

def load_config(path):
    return json.loads(Path(path).read_text(encoding="utf-8").replace("${BANGLISH_MODELS_DIR}", MODELS))
