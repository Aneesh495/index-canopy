"""Generate and check the exact asset set, including source, wheel and screenshots."""

from hashlib import sha256
from pathlib import Path
import sys

MANIFEST = "SHA256SUMS"


def files(directory):
    return sorted(
        p
        for p in directory.iterdir()
        if p.is_file() and p.name != MANIFEST and not p.name.startswith(".")
    )


def manifest(directory):
    return "".join(
        f"{sha256(path.read_bytes()).hexdigest()}  {path.name}\n" for path in files(directory)
    )


def main():
    if len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help"):
        print("Usage: manifest.py write|verify DIRECTORY")
        return
    if len(sys.argv) != 3 or sys.argv[1] in ("-h", "--help") or sys.argv[1].startswith("-"):
        raise SystemExit("Usage: manifest.py write|verify DIRECTORY")
    mode, directory = sys.argv[1:]
    directory = Path(directory)
    key = directory / MANIFEST
    names = {p.name for p in files(directory)}
    required = {
        "evidence.json",
        "report.html",
        "overview.png",
        "changes.png",
        "mobile.png",
        "exposure.png",
        "RELEASE.md",
        "changes.json",
        "portfolio.json",
        "portfolio.html",
        "owned-site.json",
        "owned-site.html",
        "owned-site.png",
        "portfolio.png",
    }
    if (
        not required <= names
        or len(names) != len(required) + 1
        or len(list(directory.glob("*.whl"))) != 1
    ):
        raise SystemExit("missing release assets")
    if mode == "write":
        with key.open("x") as file:
            file.write(manifest(directory))
    elif mode != "verify" or key.read_text() != manifest(directory):
        raise SystemExit("manifest mismatch")
    print(f"Verified asset list for {len(names)} files")


if __name__ == "__main__":
    main()
