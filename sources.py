"""解析上游快照，按固定版本下载并验证数据。"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

XRAY = "XTLS/Xray-rules-dat"
AWA = "TG-Twilight/AWAvenue-Ads-Rule"
AWA_PATH = "Filters/AWAvenue-Ads-Rule-Geosite.txt"
AWA_FILE = "AWAvenue-Ads-Rule-Geosite.txt"
DAT_FILES = ("geoip-lite.dat", "geoip-full.dat", "geosite.dat")
SHA = re.compile(r"[0-9a-f]{40}")
TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")


@dataclass(frozen=True)
class Snapshot:
    xray_tag: str
    awa_commit: str
    source_revision: str

    @property
    def key(self) -> str:
        return hashlib.sha256("\n".join((self.xray_tag, self.awa_commit, self.source_revision)).encode()).hexdigest()


@dataclass(frozen=True)
class Input:
    url: str
    path: Path
    sha256: str


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as data:
        for chunk in iter(lambda: data.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def _fetch(url: str, destination: Path | None = None) -> bytes:
    request = Request(url, headers={"User-Agent": "geodata-builder"})
    if url.startswith("https://api.github.com/"):
        request.add_header("Accept", "application/vnd.github+json")
        if token := os.environ.get("GH_TOKEN"):
            request.add_unredirected_header("Authorization", f"Bearer {token}")
    for attempt in range(3):
        try:
            with urlopen(request, timeout=60) as response:
                if destination is None:
                    return response.read()
                with destination.open("wb") as output:
                    shutil.copyfileobj(response, output, 1024 * 1024)
                return b""
        except (OSError, URLError) as err:
            if attempt == 2 or (isinstance(err, HTTPError) and err.code < 500 and err.code != 429):
                raise
            time.sleep(2 ** attempt)
    raise AssertionError("未执行下载")


def resolve(xray_tag: str | None, awa_commit: str | None, source_revision: str) -> Snapshot:
    if xray_tag is None:
        xray_tag = json.loads(_fetch(f"https://api.github.com/repos/{XRAY}/releases/latest"))["tag_name"]
    if awa_commit is None:
        query = urlencode({"sha": "main", "path": AWA_PATH, "per_page": 1})
        commits = json.loads(_fetch(f"https://api.github.com/repos/{AWA}/commits?{query}"))
        if not commits:
            raise ValueError("找不到 AWAvenue 规则文件的提交")
        awa_commit = commits[0]["sha"]
    if not TAG.fullmatch(xray_tag) or not SHA.fullmatch(awa_commit):
        raise ValueError("需要有效的 Xray 发布 tag 和完整的 AWAvenue 提交 SHA")
    return Snapshot(xray_tag, awa_commit, source_revision)


def _verify_checksum(sidecar: bytes, file: Path) -> str:
    columns = sidecar.decode("ascii").split()
    if (len(columns) != 2 or not re.fullmatch(r"[0-9a-fA-F]{64}", columns[0])
            or columns[1].removeprefix("*") != file.name):
        raise ValueError(f"{file.name} 的上游校验文件格式不符")
    actual = digest(file)
    if columns[0].lower() != actual:
        raise ValueError(f"{file.name} 与上游 SHA-256 不符")
    return actual


def downloads(snapshot: Snapshot, work: Path) -> dict[str, Input]:
    files: dict[str, Input] = {}
    base = f"https://github.com/{XRAY}/releases/download/{quote(snapshot.xray_tag, safe='')}"
    for name in DAT_FILES:
        path = work / name
        packed = work / (name + ".gz")
        url = f"{base}/{packed.name}"
        _fetch(url, packed)
        _verify_checksum(_fetch(url + ".sha256sum"), packed)
        with gzip.open(packed, "rb") as source, path.open("wb") as output:
            shutil.copyfileobj(source, output, 1024 * 1024)
        files[name] = Input(url, path, _verify_checksum(_fetch(f"{base}/{name}.sha256sum"), path))

    path = work / AWA_FILE
    url = f"https://raw.githubusercontent.com/{AWA}/{snapshot.awa_commit}/{AWA_PATH}"
    try:
        _fetch(url, path)
    except URLError:
        url = f"https://cdn.jsdelivr.net/gh/{AWA}@{snapshot.awa_commit}/{AWA_PATH}"
        _fetch(url, path)
    files[AWA_FILE] = Input(url, path, digest(path))
    return files


def local_inputs(directory: Path) -> dict[str, Input]:
    files: dict[str, Input] = {}
    for name in (*DAT_FILES, AWA_FILE):
        path = directory / name
        files[name] = Input(f"local:{name}", path, digest(path))
    return files
