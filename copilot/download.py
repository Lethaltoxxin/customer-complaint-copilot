"""Download the CFPB narrative archive files (public data, free).

Run:  python -m copilot.download
A file that is already complete is skipped, so it is safe to run twice.
"""
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

from copilot.config import RAW_DIR

BASE_URL = "https://files.consumerfinance.gov/f/documents/"
FILES = [
    "CCDB_Export_18_May_2026.zip",
    "CCDB_Export_19_June_2026.zip",
    "CCDB_Export_20_July_2026.zip",
]


def download(name: str) -> str:
    target = RAW_DIR / name
    if target.exists() and zipfile.is_zipfile(target):
        return f"already here: {name}"
    partial = target.with_suffix(".part")
    with urllib.request.urlopen(BASE_URL + name, timeout=60) as response:
        expected = int(response.headers["Content-Length"])
        with open(partial, "wb") as out:
            while chunk := response.read(1024 * 1024):
                out.write(chunk)
    actual = partial.stat().st_size
    if actual != expected:
        raise RuntimeError(f"{name}: expected {expected} bytes but got {actual}")
    with zipfile.ZipFile(partial) as archive:
        broken = archive.testzip()  # checks every byte against the zip's checksum
    if broken:
        raise RuntimeError(f"{name}: damaged file inside the zip: {broken}")
    partial.replace(target)
    return f"downloaded: {name} ({actual / 1e6:.1f} MB)"


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for message in pool.map(download, FILES):
            print(message)


if __name__ == "__main__":
    main()
