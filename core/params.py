"""parametros.json: the settings each step was run with, so the report can
say how every result was obtained. One file in the download folder; each
step (download, indices, series) writes its own section."""

import json
import os
from datetime import datetime

NAME = "parametros.json"


def root_of(folder):
    folder = os.path.normpath(folder or "")
    return os.path.dirname(folder) if os.path.basename(folder) == "indices" \
        else folder


def path_for(folder):
    return os.path.join(root_of(folder), NAME)


def load(folder):
    p = path_for(folder)
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_section(folder, section, values):
    """Merge one section into parametros.json. Never raises: a failure
    here must not stop the analysis."""
    try:
        data = load(folder)
        clean = {}
        for k, v in values.items():
            if isinstance(v, (str, int, float, bool)) or v is None:
                clean[k] = v
            elif isinstance(v, (list, tuple, set)):
                clean[k] = [x if isinstance(x, (str, int, float, bool))
                            else str(x) for x in v]
            else:
                clean[k] = str(v)
        clean["run_at"] = datetime.now().isoformat(timespec="seconds")
        data[section] = clean
        os.makedirs(root_of(folder), exist_ok=True)
        with open(path_for(folder), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except (OSError, TypeError, ValueError):
        return False
