"""转换 GeoIP 与 GeoSite，检查输出与输入的匹配语义。"""
from __future__ import annotations

import ipaddress
import json
import re
import subprocess
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import maxminddb
from google.protobuf.message import Message

from geodata_pb import GeoIPList, GeoSiteList, NAME_TO_TYPE, TYPE_TO_NAME

ADS_ALL = "category-ads-all"
CODE = re.compile(r"!?[a-z0-9][a-z0-9_.!-]*")
Entry = tuple[int, str]
DOM = NAME_TO_TYPE["domain"]
FULL = NAME_TO_TYPE["full"]
SRS_FIELDS = {0: "domain_keyword", 1: "domain_regex", 2: "domain_suffix", 3: "domain"}
YAML_FIELDS = {0: "DOMAIN-KEYWORD", 1: "DOMAIN-REGEX", 2: "DOMAIN-SUFFIX", 3: "DOMAIN"}


def _code(value: str, *, attribute: bool = False) -> str:
    code = value.lower()
    parts = [code] if attribute else code.split("@")
    if any(not CODE.fullmatch(part) or part.endswith(".") for part in parts):
        raise ValueError(f"无效的类别或属性名：{value!r}")
    return code


def _ads_entries(text: str) -> list[Entry]:
    entries: list[Entry] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line[0] in "#!":
            continue
        token = line.split()[0]
        prefix, sep, value = token.partition(":")
        if not sep:
            prefix, value = "domain", token
        if prefix not in NAME_TO_TYPE or not value:
            raise ValueError(f"AWAvenue 规则格式无效：{line!r}")
        kind = NAME_TO_TYPE[prefix]
        entries.append((kind, value.lower() if kind in (DOM, FULL) else value))
    if not entries:
        raise ValueError("AWAvenue 规则为空")
    return entries


def _suffix_covered(value: str, suffixes: set[str]) -> bool:
    labels = value.lower().split(".")
    return any(".".join(labels[index:]) in suffixes for index in range(len(labels)))


def merge_ads(geosite: bytes, awa: str) -> tuple[bytes, bytes, str]:
    sites = GeoSiteList.FromString(geosite)
    codes: set[str] = set()
    ads = None
    added: list[Entry] = []
    for entry in sites.entry:
        code = _code(entry.country_code)
        if code in codes:
            raise ValueError(f"GeoSite 类别重复：{code}")
        codes.add(code)
        if code == ADS_ALL:
            ads = entry
    if ads is None or not ads.domain:
        raise ValueError(f"GeoSite 未包含有效的 {ADS_ALL}")

    suffixes = {domain.value.lower() for domain in ads.domain if domain.type == DOM}
    pairs = {(domain.type, domain.value) for domain in ads.domain}
    for kind, value in _ads_entries(awa):
        if kind in (DOM, FULL) and _suffix_covered(value, suffixes):
            continue
        if (kind, value) in pairs:
            continue
        ads.domain.add(type=kind, value=value)
        pairs.add((kind, value))
        added.append((kind, value))
        if kind == DOM:
            suffixes.add(value)

    standalone = GeoSiteList()
    standalone.entry.add(country_code="ADS").domain.extend(ads.domain)
    site_bytes = sites.SerializeToString(deterministic=True)
    ads_bytes = standalone.SerializeToString(deterministic=True)
    _verify_ads(geosite, site_bytes, ads_bytes, added)
    text = "".join(f"{domain.value}\n" if domain.type == DOM
                   else f"{TYPE_TO_NAME[domain.type]}:{domain.value}\n" for domain in ads.domain)
    return site_bytes, ads_bytes, text


def _verify_ads(original: bytes, merged: bytes, standalone: bytes, added: list[Entry]) -> None:
    before = GeoSiteList.FromString(original)
    after = GeoSiteList.FromString(merged)
    isolated = GeoSiteList.FromString(standalone)
    if len(before.entry) != len(after.entry) or len(isolated.entry) != 1 or isolated.entry[0].country_code != "ADS":
        raise ValueError("GeoSite 回读类别数或独立广告类别不符")
    for old, new in zip(before.entry, after.entry):
        if old.country_code.lower() == ADS_ALL:
            for kind, value in added:
                old.domain.add(type=kind, value=value)
            if new.domain != isolated.entry[0].domain:
                raise ValueError("完整 GeoSite 与独立广告库的广告规则不一致")
        if old != new:
            raise ValueError(f"GeoSite 回读不一致：{old.country_code}")


def site_rule_sets(merged: bytes) -> dict[str, list[Entry]]:
    entries = GeoSiteList.FromString(merged).entry
    explicit = {_code(entry.country_code) for entry in entries}
    categories: dict[str, list[Entry]] = {}
    for entry in entries:
        code = _code(entry.country_code)
        categories[code] = base = []
        for domain in entry.domain:
            if domain.type not in SRS_FIELDS or not domain.value:
                raise ValueError(f"{code} 中包含无法转换的域名规则：{domain!s}")
            record = (domain.type, domain.value)
            base.append(record)
            for mark in sorted({_code(attr.key, attribute=True) for attr in domain.attribute}):
                name = f"{code}@{mark}"
                if name not in explicit:
                    categories.setdefault(name, []).append(record)
    return categories


def _sing_source(entries: list[Entry]) -> dict[str, object]:
    rules: dict[str, list[str]] = {}
    for kind, value in entries:
        rules.setdefault(SRS_FIELDS[kind], []).append(value)
    return {"version": 2, "rules": [rules] if rules else []}


def _yaml_text(entries: list[Entry]) -> str:
    if not entries:
        return "payload: []\n"
    return "payload:\n" + "".join(
        "  - " + json.dumps(f"{YAML_FIELDS[kind]},{value}", ensure_ascii=False) + "\n"
        for kind, value in entries
    )


def export_rules(merged: bytes, sing_box: Path, work: Path,
                 output: Path, jobs: int) -> None:
    srs_dir, yaml_dir = output / "srs", output / "clash"
    srs_dir.mkdir(parents=True)
    yaml_dir.mkdir(parents=True)
    categories = site_rule_sets(merged)

    def export(item: tuple[str, list[Entry]]) -> None:
        name, entries = item
        source = work / f"{name}.json"
        binary = srs_dir / f"{name}.srs"
        source.write_text(json.dumps(_sing_source(entries), ensure_ascii=False), encoding="utf-8")
        try:
            subprocess.run([sing_box, "rule-set", "compile", "--output", binary, source], check=True)
        finally:
            source.unlink()
        with binary.open("rb") as data:
            if data.read(3) != b"SRS":
                raise ValueError(f"{name} 的 SRS 头部无效")
        (yaml_dir / f"{name}.yaml").write_text(_yaml_text(entries), encoding="utf-8", newline="\n")

    print(f"导出 {len(categories)} 个 GeoSite 类别和属性规则集", flush=True)
    with ThreadPoolExecutor(max_workers=jobs) as executor:
        for _ in executor.map(export, categories.items()):
            pass


def _ip_input(path: Path) -> Message:
    groups = GeoIPList.FromString(path.read_bytes())
    if not groups.entry:
        raise ValueError(f"{path.name} 的 GeoIP 类别为空")
    return groups


def _expected_ips(groups: Message) -> dict[str, set[str]]:
    samples: set[tuple[int, int]] = set()
    for ip in ("1.1.1.1", "8.8.8.8", "127.0.0.1", "192.168.0.1", "198.51.100.1", "::1", "2001:db8::1"):
        address = ipaddress.ip_address(ip)
        samples.add((address.max_prefixlen, int(address)))
    codes: set[str] = set()
    for group in groups.entry:
        code = _code(group.country_code)
        if code in codes or not group.cidr or group.reverse_match:
            raise ValueError(f"GeoIP 类别重复、为空或使用了不支持的 reverse_match：{code}")
        codes.add(code)
        endpoints: dict[int, tuple[int, int]] = {}
        for cidr in group.cidr:
            raw = cidr.ip
            bits = len(raw) * 8
            prefix = cidr.prefix
            if bits not in (32, 128) or prefix > bits:
                raise ValueError(f"{code} 含非法 CIDR")
            network = int.from_bytes(raw, "big")
            size = 1 << (bits - prefix)
            if network & (size - 1) or (bits == 128 and network >> 32 == 0xFFFF):
                raise ValueError(f"{code} 含未规范化或 IPv4 映射的 CIDR")
            first, _ = endpoints.get(bits, (network, network))
            endpoints[bits] = first, network + size - 1
        for bits, (first, last) in endpoints.items():
            samples.add((bits, first))
            samples.add((bits, last))

    # 给样本地址建前缀索引，再扫描一次原始网段。重叠网段必须保留全部类别。
    expected: dict[str, set[str]] = {}
    prefixes: dict[tuple[int, int, int], list[str]] = defaultdict(list)
    for bits, ip in samples:
        address_class = ipaddress.IPv4Address if bits == 32 else ipaddress.IPv6Address
        addr = str(address_class(ip))
        expected[addr] = set()
        for prefix in range(bits + 1):
            prefixes[bits, prefix, ip >> (bits - prefix)].append(addr)
    for group in groups.entry:
        code = group.country_code.lower()
        for cidr in group.cidr:
            bits = len(cidr.ip) * 8
            prefix = cidr.prefix
            network = int.from_bytes(cidr.ip, "big") >> (bits - prefix)
            for addr in prefixes.get((bits, prefix, network), ()):
                expected[addr].add(code)
    return expected


def convert_ip(source: Path, output: Path, geo: Path) -> None:
    print(f"转换并验证 {source.name}", flush=True)
    expected = _expected_ips(_ip_input(source))
    subprocess.run([geo, "convert", "ip", "-i", "v2ray", "-o", "meta", "-f", output, source], check=True)
    with maxminddb.open_database(str(output)) as database:
        if database.metadata().database_type != "Meta-geoip0":
            raise ValueError(f"{output.name} 不是 Mihomo MetaDB")
        for ip, expected_codes in expected.items():
            record = database.get(ip)
            actual = {record} if isinstance(record, str) else set(record or ())
            if actual != expected_codes:
                raise ValueError(f"{output.name} 的 {ip} 类别不符：{sorted(actual)} != {sorted(expected_codes)}")
