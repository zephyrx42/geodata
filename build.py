"""构建 Xray-rules-dat 的衍生数据并生成发布目录。"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

from convert import convert_ip, export_rules, merge_ads
from package_data import package
from sources import AWA_FILE, Input, Snapshot, digest, downloads, local_inputs, resolve


def _resolve_tool(executable: str) -> Path:
    tool = shutil.which(executable)
    if tool is None:
        raise ValueError(f"找不到转换工具：{executable}")
    return Path(tool).resolve()


def _record(snapshot: Snapshot, inputs: dict[str, Input], tools: dict[str, Path]) -> str:
    return json.dumps({
        "xray_tag": snapshot.xray_tag,
        "awavenue_commit": snapshot.awa_commit,
        "source_revision": snapshot.source_revision,
        "source_key": snapshot.key,
        "inputs": {name: {"url": source.url, "sha256": source.sha256,
                         "bytes": source.path.stat().st_size} for name, source in inputs.items()},
        "converter_sha256": {name: digest(path) for name, path in tools.items()},
    }, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def build(args: argparse.Namespace) -> None:
    output = args.out_dir.resolve()
    if output.exists():
        raise ValueError(f"输出目录已存在，请换一个路径：{output}")
    if args.jobs < 1:
        raise ValueError("--jobs 必须为正数")
    geo = _resolve_tool(args.geo)
    sing_box = None if args.dat_only else _resolve_tool(args.sing_box)
    tools = {"geo": geo}
    if sing_box is not None:
        tools["sing-box"] = sing_box

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".geodata-", dir=output.parent) as tmp:
        temp = Path(tmp)
        result = temp / "result"
        release = result / "release"
        release.mkdir(parents=True)
        if args.input_dir:
            snapshot = Snapshot(args.xray_tag or "local", args.awa_commit or "local", args.source_revision)
            inputs = local_inputs(args.input_dir)
        else:
            snapshot = resolve(args.xray_tag, args.awa_commit, args.source_revision)
            inputs = downloads(snapshot, temp)
        print(f"Xray: {snapshot.xray_tag}；AWAvenue: {snapshot.awa_commit}", flush=True)
        for edition in ("lite", "full"):
            name = f"geoip-{edition}"
            convert_ip(inputs[name + ".dat"].path, release / (name + ".metadb"), geo)

        merged, ads, text = merge_ads(inputs["geosite.dat"].path.read_bytes(),
                                      inputs[AWA_FILE].path.read_text(encoding="utf-8-sig"))
        (release / "geosite.dat").write_bytes(merged)
        (release / "geoads.dat").write_bytes(ads)
        (release / "geoads.txt").write_text(text, encoding="utf-8", newline="\n")
        (release / "SOURCES").write_text(_record(snapshot, inputs, tools), encoding="utf-8", newline="\n")

        rules = temp / "rules" if sing_box is not None else None
        if rules is not None and sing_box is not None:
            export_rules(merged, sing_box, temp, rules, args.jobs)
        mirrored = package(release, result / "mirror", rules)
        print(f"Release: {sum(1 for _ in release.iterdir())} 个附件；镜像: {len(mirrored)} 个文件（不含校验和）", flush=True)
        result.rename(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--xray-tag")
    common.add_argument("--awa-commit")
    common.add_argument("--source-revision", default="unknown")
    commands = parser.add_subparsers(dest="command", required=True)
    resolve_parser = commands.add_parser("resolve", parents=[common], help="解析发布快照")
    resolve_parser.add_argument("--github-output", type=Path)
    build_parser = commands.add_parser("build", parents=[common], help="生成发布和镜像文件")
    build_parser.add_argument("--out-dir", type=Path, default=Path("dist"))
    build_parser.add_argument("--input-dir", type=Path, help="离线构建，用目录中的三个 DAT 与 AWAvenue 明文")
    build_parser.add_argument("--geo", default="geo")
    build_parser.add_argument("--sing-box", default="sing-box")
    build_parser.add_argument("--jobs", type=int, default=4)
    build_parser.add_argument("--dat-only", action="store_true", help="仅构建 DAT 和 MetaDB")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    if args.command == "build":
        build(args)
    else:
        snapshot = resolve(args.xray_tag, args.awa_commit, args.source_revision)
        values = {"xray_tag": snapshot.xray_tag, "awa_commit": snapshot.awa_commit, "source_key": snapshot.key}
        if args.github_output:
            with args.github_output.open("a", encoding="utf-8", newline="\n") as output:
                for key, value in values.items():
                    output.write(f"{key}={value}\n")
        else:
            print(json.dumps(values))


if __name__ == "__main__":
    main()
