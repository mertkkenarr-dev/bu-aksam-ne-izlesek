"""Download MovieLens 32M and verify it against the checksum GroupLens publishes."""

import hashlib
import shutil
import urllib.request
import zipfile
from pathlib import Path

URL = "https://files.grouplens.org/datasets/movielens/ml-32m.zip"
EXPECTED_MD5 = "d472be332d4daa821edc399621853b57"
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw" / "ml-32m"
WANTED = ("README.txt", "checksums.txt", "links.csv", "movies.csv", "ratings.csv", "tags.csv")


def md5(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "md5").hexdigest()


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    archive = RAW_DIR / "ml-32m.zip"
    if not archive.exists():
        partial = archive.with_suffix(".part")
        with urllib.request.urlopen(URL, timeout=60) as response, partial.open("wb") as out:
            shutil.copyfileobj(response, out)
        partial.rename(archive)
    if md5(archive) != EXPECTED_MD5:
        raise SystemExit(f"Checksum mismatch, delete {archive} and retry")

    # Extract by name so an unexpected archive path can never be written to disk.
    with zipfile.ZipFile(archive) as zipped:
        for name in WANTED:
            with zipped.open(f"ml-32m/{name}") as source, (RAW_DIR / name).open("wb") as target:
                shutil.copyfileobj(source, target)
    print("Verified and extracted:", ", ".join(WANTED))


if __name__ == "__main__":
    main()
