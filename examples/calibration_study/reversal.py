"""Build a post-selection reversal experiment from the display-name calibration."""
import argparse
import json
from pathlib import Path
import shutil

from build import variants

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "studies/fixtures/display-reversal")
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise SystemExit("Refusing to overwrite " + str(out))
    shutil.copytree(ROOT / "studies/fixtures/calibration/display_name", out)
    texts = variants()
    for name in ("baseline", "aa"):
        (out / "instructions" / (name + ".md")).write_text(texts["reordered"], encoding="utf-8", newline="\n")
    (out / "instructions/reverted.md").write_text(texts["baseline"], encoding="utf-8", newline="\n")
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    manifest["candidate"] = "instructions/reverted.md"
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Built", out)


if __name__ == "__main__":
    main()
