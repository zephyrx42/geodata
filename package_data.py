"""组装 GitHub Release 和 release 分支，后者遵守 jsDelivr 容量。"""
from __future__ import annotations

import gzip
import shutil
import tarfile
from pathlib import Path

from sources import digest

CORE_LAYOUT = {
    "geoip-lite.metadb": "geoip",
    "geosite.dat": "geosite",
    "geoads.dat": "geosite",
}
FULL = "geoip-full.metadb"
BINARY_FILES = (*CORE_LAYOUT, FULL)
RULE_ARCHIVES = {"srs": "geosite-srs.tar.gz", "clash": "geosite-clash.tar.gz"}
MAX_MIRROR_FILE = 19_900_000
MAX_MIRROR_TOTAL = 149_000_000


def _compress(path: Path) -> None:
    with path.open("rb") as data, path.with_name(path.name + ".gz").open("wb") as target:
        with gzip.GzipFile(filename="", fileobj=target, mode="wb", mtime=0, compresslevel=6) as output:
            shutil.copyfileobj(data, output, 1024 * 1024)


def _archive(directory: Path, target: Path) -> None:
    with target.open("wb") as compressed:
        with gzip.GzipFile(filename="", fileobj=compressed, mode="wb", mtime=0, compresslevel=6) as stream:
            with tarfile.open(fileobj=stream, mode="w|", format=tarfile.PAX_FORMAT) as archive:
                for path in sorted(directory.iterdir()):
                    info = tarfile.TarInfo(path.name)
                    info.size = path.stat().st_size
                    info.mode = 0o644
                    with path.open("rb") as data:
                        archive.addfile(info, data)


def _checksum(path: Path) -> str:
    return f"{digest(path)}  {path.name}\n"


def package(release: Path, mirror: Path, rules: Path | None, *,
            max_file: int = MAX_MIRROR_FILE, max_total: int = MAX_MIRROR_TOTAL) -> list[str]:
    for binary in BINARY_FILES:
        _compress(release / binary)
    if rules is not None:
        for category, output in RULE_ARCHIVES.items():
            _archive(rules / category, release / output)

    mirror.mkdir()
    asset_checksums: dict[Path, str] = {}
    for asset in sorted(release.iterdir()):
        checksum = _checksum(asset)
        asset_checksums[asset] = checksum
        asset.with_name(asset.name + ".sha256sum").write_text(checksum, encoding="ascii", newline="\n")

    kept: list[str] = []
    remaining = max_total

    def include(source: Path, directory: str, *, priority: bool = False) -> None:
        nonlocal remaining
        relative = Path(directory) / source.name
        size = source.stat().st_size
        if size > max_file or size + 68 + len(source.name) > remaining:
            if priority:
                print(f"超过镜像预算，仅随 Release 提供：{relative.as_posix()}", flush=True)
            return
        checksum = asset_checksums.get(source) or _checksum(source)
        dest = mirror / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        dest.with_name(dest.name + ".sha256sum").write_text(checksum, encoding="ascii", newline="\n")
        remaining -= size + len(checksum)
        kept.append(relative.as_posix())

    include(release / "SOURCES", "", priority=True)
    for binary, directory in CORE_LAYOUT.items():
        for suffix in ("", ".gz"):
            include(release / (binary + suffix), directory, priority=True)
    # Full 总是只进 GitHub Release；单类别规则先放广告类，再放其余条目。
    if rules is not None:
        ads = {"srs": "category-ads-all.srs", "clash": "category-ads-all.yaml"}
        for directory, filename in ads.items():
            include(rules / directory / filename, f"geosite/{directory}", priority=True)
        for directory, filename in ads.items():
            for entry in sorted((rules / directory).iterdir()):
                if entry.name != filename:
                    include(entry, f"geosite/{directory}")
    return kept
