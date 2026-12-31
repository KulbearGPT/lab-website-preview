"""Build only the GitHub Pages preview, from LabHub's anonymous export."""

import base64
import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import build

FEED = "https://uavllab.up.railway.app/api/public/website/v1/"
PREVIEW = "https://kulbeargpt.github.io/lab-website-preview"
# The last preview before automatic sync did not have a manifest.
INITIAL = {"people": 33, "publications": 60, "talks": 120, "news": 65}


def download(url, limit):
    with urlopen(url, timeout=45) as response:
        if response.status != 200 or response.headers.get_content_type() != "application/json":
            raise ValueError("Expected a JSON response")
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Response exceeds the preview size limit")
    return json.loads(raw)


def last_release():
    try:
        return download(f"{PREVIEW}/sync.json?t={time.time_ns()}", 4096)
    except HTTPError as exc:
        if exc.code != 404:
            raise
        return {"counts": INITIAL}


def validate_counts(data, previous):
    counts = {key: len(data[key]) for key in INITIAL}
    for key, count in counts.items():
        before = previous["counts"][key]
        if type(before) is not int or before <= 0 or count * 5 < before * 4:
            raise ValueError(f"Check {key} before publishing: {before} to {count}")
    return counts


def write_images(site, encoded, folder):
    paths = {p["portrait"] for p in site["people"] if p["portrait"]}
    paths.update(p["image"] for p in site["publications"] if p["image"])
    if paths != set(encoded):
        raise ValueError("Image list does not match the public records")
    for path in paths:
        if not build.IMAGE.fullmatch(path) or not path.endswith(".jpg"):
            raise ValueError("Unexpected image path")
        image = base64.b64decode(encoded[path], validate=True)
        if not image.startswith(b"\xff\xd8\xff") or not image.endswith(b"\xff\xd9"):
            raise ValueError("Invalid JPEG data")
        target = folder / path
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(image)


def render(snapshot, previous, out):
    site = snapshot["site"]
    counts = validate_counts(site, previous)
    with tempfile.TemporaryDirectory() as temp:
        images = Path(temp)
        write_images(site, snapshot["images"], images)
        build.check(site, images)
        out.mkdir()
        build.Site(site, out, PREVIEW, "blue", switcher=True, noindex=True).build(images)
    # Compare the output, so a template or image edit also triggers a deployment.
    digest = hashlib.sha256()
    for path in sorted(out.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(out).as_posix().encode() + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    release = {"counts": counts, "digest": digest.hexdigest()}
    (out / "sync.json").write_text(json.dumps(release) + "\n", encoding="utf-8")
    print("Public preview:", counts, "images:", len(snapshot["images"]))
    return release != previous


def main():
    previous = last_release()
    changed = render(download(FEED, 48 * 1024 * 1024), previous, Path("_site"))
    print("Ready to publish" if changed else "Already up to date")
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print(f"changed={str(changed).lower()}", file=output)


if __name__ == "__main__":
    main()
