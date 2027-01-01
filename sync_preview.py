"""Build only the GitHub Pages preview, from LabHub's anonymous export."""

import base64
import hashlib
import json
import os
import re
import tempfile
import time
from html import escape
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit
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


OLD_SITE = "https://vision-and-learning-lab-ualberta.github.io/"
DOWNLOAD = "https://drive.google.com/uc?export=download&id="


def legacy_links(raw):
    """Only the original static files may become redirect pages."""
    files = json.loads(raw)
    if not isinstance(files, dict) or not files:
        raise ValueError("Missing legacy downloads")
    links = {}
    for path, file_id in files.items():
        if not re.fullmatch(r"(?:files|talk_slides)/[\w][\w .-]*\.(?:pptx|pdf|html|key)", path, re.ASCII):
            raise ValueError("Invalid legacy path")
        if not isinstance(file_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", file_id):
            raise ValueError("Invalid Drive file ID")
        links[path] = DOWNLOAD + file_id
    return links


def update_talk_links(site, links):
    # Also handles a sync from an older LabHub export during cutover.
    for talk in site["talks"]:
        for link in talk["links"]:
            url = link["url"]
            if url.startswith(OLD_SITE):
                path = unquote(urlsplit(url).path[1:])
                if path in links:
                    link["url"] = links[path]


def write_download_pages(out, links):
    # Pages redirects /old.pdf to /old.pdf/ and serves HTML with the correct MIME type.
    for path, url in links.items():
        folder = out / path
        folder.mkdir(parents=True)
        target = escape(url)
        page = f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<meta name="referrer" content="no-referrer">
<title>Download {escape(folder.name)}</title>
<meta http-equiv="refresh" content="0;url={target}">
<p>If the download does not start, <a href="{target}">download {escape(folder.name)}</a>.</p>
</html>
"""
        (folder / "index.html").write_text(page, encoding="utf-8")


def render(snapshot, previous, out, links=None):
    site = snapshot["site"]
    counts = validate_counts(site, previous)
    if links:
        update_talk_links(site, links)
    with tempfile.TemporaryDirectory() as temp:
        images = Path(temp)
        write_images(site, snapshot["images"], images)
        build.check(site, images)
        out.mkdir()
        build.Site(site, out, PREVIEW, noindex=True).build(images)
    if links:
        write_download_pages(out, links)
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
    links = legacy_links(os.environ["LEGACY_DOWNLOADS"])
    if len(links) != 117 or len(set(links.values())) != 117:
        raise ValueError("Incomplete legacy download mapping")
    previous = last_release()
    changed = render(download(FEED, 48 * 1024 * 1024), previous, Path("_site"), links)
    print("Ready to publish" if changed else "Already up to date")
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print(f"changed={str(changed).lower()}", file=output)


if __name__ == "__main__":
    main()
