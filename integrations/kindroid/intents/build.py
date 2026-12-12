"""Build the two cloud intent-only programs from the existing action schemas."""

import json
from pathlib import Path
import shutil
import sys


HERE = Path(__file__).resolve().parent


def build(root):
    for program in ("hannah-tasks", "hannah-alarms"):
        manifest = json.loads((HERE.parent / program / "kin.json").read_text("utf-8"))
        manifest["grants"] = []
        manifest["purpose"] = ("Request actions in Voice Harness. Only the harness can confirm results. "
                               + manifest["purpose"])
        for action in manifest["actions"]:
            action["description"] += " Express intent only. Never claim success without a separate receipt."
        folder = root / program
        folder.mkdir(parents=True, exist_ok=False)
        (folder / "kin.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        shutil.copyfile(HERE / "main.js", folder / "main.js")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
