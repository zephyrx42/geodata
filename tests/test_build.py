from __future__ import annotations

import gzip
import hashlib
import ipaddress
import json
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import maxminddb
from google.protobuf.message import Message

from convert import _expected_ips, convert_ip, export_rules, merge_ads
from geodata_pb import GeoIPList, GeoSiteList
from package_data import BINARY_FILES, package
from sources import AWA_FILE, DAT_FILES, Snapshot, downloads


def site_input() -> bytes:
    geo = GeoSiteList()
    ads = geo.entry.add(country_code="CATEGORY-ADS-ALL")
    ads.domain.add(type=2, value="blocked.example").attribute.add(key="cn", bool_value=False)
    ads.domain.add(type=1, value=r"^x[0-9]{1,2}\.example$").attribute.add(key="cn", int_value=0)
    ads.domain.add(type=0, value="tracker").attribute.add(key="!cn")
    geo.entry.add(country_code="OTHER").domain.add(type=3, value="ordinary.example")
    return geo.SerializeToString()


def ip_input() -> Message:
    geo = GeoIPList()
    for code, nets in (("A", ("198.51.100.0/24", "2001:db8::/32", "127.0.0.0/8")),
                       ("B", ("198.51.100.0/24", "198.51.100.128/25", "2001:db8::/48")),
                       ("C@SERVICE", ("198.51.100.192/26",))):
        group = geo.entry.add(country_code=code)
        for net in map(ipaddress.ip_network, nets):
            group.cidr.add(ip=net.network_address.packed, prefix=net.prefixlen)
    return geo


class ConversionTest(unittest.TestCase):
    def test_merge_preserves_existing_rules_and_oneof_defaults(self) -> None:
        original = site_input()
        merged, standalone, text = merge_ads(original, "full:new.example\nfull:a.blocked.example\nfull:new.example\n")
        before = GeoSiteList.FromString(original)
        after = GeoSiteList.FromString(merged)
        alone = GeoSiteList.FromString(standalone)
        self.assertEqual(after.entry[1], before.entry[1])
        self.assertEqual(after.entry[0].domain, alone.entry[0].domain)
        self.assertEqual(alone.entry[0].country_code, "ADS")
        self.assertEqual([d.value for d in alone.entry[0].domain][-1:], ["new.example"])
        self.assertEqual(len(alone.entry[0].domain), 4)
        for domain, arm in zip(alone.entry[0].domain, ("bool_value", "int_value")):
            self.assertEqual(domain.attribute[0].WhichOneof("typed_value"), arm)
        self.assertIn("full:new.example\n", text)

    @unittest.skipUnless(shutil.which("sing-box"), "需要 sing-box")
    def test_rule_sets_export_merged_ads(self) -> None:
        merged, _, _ = merge_ads(site_input(), "full:new.example\n")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            rules = root / "rules"
            executable = Path(shutil.which("sing-box"))
            export_rules(merged, executable, root, rules, jobs=2)
            sg = rules / "srs/category-ads-all.srs"
            decompiled = root / "result.json"
            subprocess.run([executable, "rule-set", "decompile", "--output", decompiled, sg], check=True)
            result = json.loads(decompiled.read_text(encoding="utf-8"))["rules"][0]
            def singular(field: str) -> str:
                value = result[field]
                return value[0] if isinstance(value, list) and len(value) == 1 else value

            self.assertEqual(singular("domain"), "new.example")
            self.assertEqual(singular("domain_suffix"), "blocked.example")
            self.assertEqual(singular("domain_keyword"), "tracker")
            self.assertEqual(singular("domain_regex"), r"^x[0-9]{1,2}\.example$")

            def yaml_payload(name: str) -> list[str]:
                yaml = (rules / f"clash/{name}.yaml").read_text(encoding="utf-8")
                return [json.loads(line.removeprefix("  - ")) for line in yaml.splitlines()[1:]]

            self.assertEqual(yaml_payload("category-ads-all"), [
                "DOMAIN-SUFFIX,blocked.example", r"DOMAIN-REGEX,^x[0-9]{1,2}\.example$",
                "DOMAIN-KEYWORD,tracker", "DOMAIN,new.example",
            ])
            self.assertEqual(yaml_payload("category-ads-all@cn"), yaml_payload("category-ads-all")[:2])
            self.assertEqual(yaml_payload("category-ads-all@!cn"), ["DOMAIN-KEYWORD,tracker"])
            self.assertNotIn("DOMAIN,new.example", yaml_payload("other"))

    def test_expected_ip_membership_and_rejection_of_reverse_match(self) -> None:
        geo = ip_input()
        expected = _expected_ips(geo)
        self.assertEqual(expected["198.51.100.255"], {"a", "b", "c@service"})
        self.assertEqual(expected["2001:db8::1"], {"a", "b"})
        self.assertEqual(expected["8.8.8.8"], set())
        geo.entry[0].reverse_match = True
        with self.assertRaisesRegex(ValueError, "reverse_match"):
            _expected_ips(geo)

    @unittest.skipUnless(shutil.which("geo"), "需要 MetaCubeX/geo")
    def test_metadb_retains_overlapping_cidrs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, output = root / "geoip.dat", root / "geoip.metadb"
            source.write_bytes(ip_input().SerializeToString())
            convert_ip(source, output, Path(shutil.which("geo")))
            with maxminddb.open_database(str(output)) as db:
                self.assertEqual(set(db.get("198.51.100.200")), {"a", "b", "c@service"})
                self.assertEqual(set(db.get("2001:db8::1")), {"a", "b"})
                self.assertEqual(db.get("127.0.0.1"), "a")
                self.assertIsNone(db.get("8.8.8.8"))


class PackagingTest(unittest.TestCase):
    def test_release_and_mirror_keep_distinct_assets_and_checksums(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            release, mirror, rules = (root / name for name in ("release", "mirror", "rules"))
            release.mkdir()
            for name in (*BINARY_FILES, "geoads.txt", "SOURCES"):
                (release / name).write_bytes(b"data")
            for directory, extension in (("srs", "srs"), ("clash", "yaml")):
                path = rules / directory
                path.mkdir(parents=True)
                (path / f"category-ads-all.{extension}").write_bytes(b"ads")
                (path / f"large.{extension}").write_bytes(b"1" * 101)

            mirrored = package(release, mirror, rules, max_file=100)
            self.assertEqual(len(list(release.iterdir())), 24)
            self.assertTrue((release / "geoip-full.metadb.gz").exists())
            self.assertTrue((release / "geoip-full.metadb.gz.sha256sum").exists())
            self.assertNotIn("geoip/geoip-full.metadb", mirrored)
            self.assertNotIn("geoip/geoip-full.metadb.gz", mirrored)
            self.assertNotIn("geosite/srs/large.srs", mirrored)
            self.assertIn("geosite/srs/category-ads-all.srs", mirrored)
            self.assertIn("geosite/clash/category-ads-all.yaml", mirrored)
            self.assertNotIn("geoads.txt", mirrored)
            self.assertTrue((mirror / "geoip/geoip-lite.metadb.sha256sum").exists())
            with tarfile.open(release / "geosite-srs.tar.gz", "r:gz") as archive:
                self.assertEqual(archive.getnames(), ["category-ads-all.srs", "large.srs"])
                self.assertEqual(archive.getmember("large.srs").mtime, 0)
            self.assertEqual(gzip.decompress((release / "geosite.dat.gz").read_bytes()), b"data")

    def test_download_uses_fixed_version_and_rejects_wrong_checksum(self) -> None:
        tag = "20261201082741"
        commit = "a" * 40
        raw = b"DAT"
        packed = gzip.compress(raw)
        wrong_name = "geoip-full.dat"

        def fetch(url: str, destination: Path | None = None) -> bytes:
            if AWA_FILE in url:
                self.assertIn(commit, url)
                destination.write_bytes(b"example.com")
                return b""
            self.assertIn(f"/download/{tag}/", url)
            name = url.rsplit("/", 1)[-1]
            if destination is not None:
                self.assertIn(name.removesuffix(".gz"), DAT_FILES)
                destination.write_bytes(packed)
                return b""
            expected_name = name.removesuffix(".sha256sum")
            content = packed if expected_name.endswith(".gz") else raw
            sha = hashlib.sha256(content).hexdigest() if expected_name != wrong_name else "0" * 64
            return f"{sha}  {expected_name}\n".encode()

        with tempfile.TemporaryDirectory() as temporary, patch("sources._fetch", side_effect=fetch):
            with self.assertRaisesRegex(ValueError, f"{wrong_name}.*SHA-256"):
                downloads(Snapshot(tag, commit, "test"), Path(temporary))


if __name__ == "__main__":
    unittest.main()
