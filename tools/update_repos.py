#!/usr/bin/env python3
import datetime
import datetime
import email.utils
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

REPO = "pbuzdin/velta"
UA = "velta-packages-apt-updater"
TAG_RE = re.compile(r"cli-v(\d+)\.(\d+)\.(\d+)")

TARGETS = [
    ("linux", "amd64"),
    ("termux", "aarch64"),
]


def api_headers():
    h = {"User-Agent": UA, "Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    return h


def latest_stable():
    url = f"https://api.github.com/repos/{REPO}/releases?per_page=30"
    with urllib.request.urlopen(urllib.request.Request(url, headers=api_headers()), timeout=30) as r:
        releases = json.load(r)
    best = None
    for rel in releases:
        if rel.get("draft"):
            continue
        m = TAG_RE.fullmatch(rel.get("tag_name", ""))
        if not m:
            continue
        key = tuple(int(g) for g in m.groups())
        if best is None or key > best[0]:
            best = (key, rel)
    return best[1] if best else None


rel = latest_stable()
if not rel:
    sys.exit("no stable cli-vX.Y.Z release found")

tag = rel["tag_name"]
ver = tag[len("cli-v"):]
assets = {a["name"]: a["browser_download_url"] for a in rel["assets"]}

needed = {arch: f"velta-cli_{ver}_{arch}.deb" for _, arch in TARGETS}
missing = [fn for fn in needed.values() if fn not in assets]
if missing:
    print(f"{tag} is missing .deb assets ({', '.join(missing)}); retry next run")
    sys.exit(0)

digest_fns = [("MD5sum", "md5"), ("SHA1", "sha1"), ("SHA256", "sha256"), ("SHA512", "sha512")]


pub_dt = datetime.datetime.fromisoformat(rel["published_at"].replace("Z", "+00:00"))
pub_date = email.utils.format_datetime(pub_dt, usegmt=True)


def build_repo_dir(subdir, arch, deb_path, filename):
    d = Path(subdir)
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("velta-cli_*.deb"):
        old.unlink()
    dest = d / filename
    shutil.copyfile(deb_path, dest)

    info = subprocess.run(
        ["dpkg-deb", "-f", str(dest)], capture_output=True, text=True, check=True
    ).stdout.strip("\n")
    fields = dict(line.split(": ", 1) for line in info.splitlines() if ": " in line)
    if fields.get("Architecture") != arch:
        sys.exit(f"{filename}: Architecture {fields.get('Architecture')} != {arch}")

    data = dest.read_bytes()
    extra = [
        f"Filename: ./{filename}",
        f"Size: {len(data)}",
    ]
    for label, algo in digest_fns:
        h = hashlib.new(algo)
        h.update(data)
        extra.append(f"{label}: {h.hexdigest()}")
    packages_text = info + "\n" + "\n".join(extra) + "\n\n"
    p_bytes = packages_text.encode("utf-8")
    (d / "Packages").write_bytes(p_bytes)
    (d / "Packages.gz").write_bytes(gzip.compress(p_bytes, mtime=0))

    sha256_lines = []
    for name, blob in (("Packages", p_bytes), ("Packages.gz", (d / "Packages.gz").read_bytes())):
        sha256_lines.append(f" {hashlib.sha256(blob).hexdigest()} {len(blob)} {name}")
    release = (
        "Origin: Velta\n"
        "Label: Velta CLI\n"
        "Suite: stable\n"
        f"Date: {email.utils.format_datetime(datetime.datetime.fromisoformat(rel['published_at'].replace('Z', '+00:00')), usegmt=True)}\n"
        "SHA256:\n"
        + "\n".join(sha256_lines)
        + "\n"
    )
    (d / "Release").write_bytes(release.encode("utf-8"))
    print(f"built {subdir}: {filename} ({fields.get('Version')}, {arch})")


with tempfile.TemporaryDirectory() as tmp:
    for subdir, arch in TARGETS:
        fn = needed[arch]
        local = Path(tmp) / fn
        with urllib.request.urlopen(
            urllib.request.Request(assets[fn], headers={"User-Agent": UA}), timeout=120
        ) as resp, open(local, "wb") as out:
            shutil.copyfileobj(resp, out)
        build_repo_dir(subdir, arch, local, fn)
