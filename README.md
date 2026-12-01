# Geodata

将 [Xray-rules-dat](https://github.com/XTLS/Xray-rules-dat) 的 GeoIP Lite 和 Full 转为 Mihomo MetaDB；在上游标准 GeoSite 的 `category-ads-all` 中合并 [AWAvenue](https://github.com/TG-Twilight/AWAvenue-Ads-Rule)，再从同一份数据生成 Xray DAT、sing-box SRS 和 Mihomo classical YAML。

## 下载

完整包在 GitHub Release，单文件路径为 `releases/latest/download/<文件名>`。`release` 分支提供适合镜像的最新快照：GitHub Raw 和 `https://cdn.jsdelivr.net/gh/<owner>/<repo>@release/<路径>` 使用同一文件路径。

| GitHub Release 产物 | `release` 分支路径 |
| --- | --- |
| `geoip-lite.metadb`、`geoip-lite.metadb.gz` | `geoip/<文件名>` |
| `geoip-full.metadb`、`geoip-full.metadb.gz` | 仅 Release |
| `geosite.dat`、`geosite.dat.gz` | `geosite/<文件名>` |
| `geoads.dat`、`geoads.dat.gz` | `geosite/<文件名>` |
| `geoads.txt` | 仅 Release，供审阅 |
| `geosite-srs.tar.gz`、`geosite-clash.tar.gz` | 整包仅 Release；单类别见 `geosite/srs/<类别>.srs`、`geosite/clash/<类别>.yaml` |
| `SOURCES` | `SOURCES`，包含上游版本、下载地址和摘要 |

每个附件和分支文件都有同目录的 `<文件名>.sha256sum`。镜像按 jsDelivr 容量选择单类别文件，优先保留两种 `category-ads-all`；找不到的类别可从对应归档解出。GeoIP 的按类别 MRS、SRS 和 Clash 规则可直接从 [Xray 上游的 release 分支](https://github.com/XTLS/Xray-rules-dat/tree/release/geoip) 下载。

## 使用

- Xray 全库：以本项目 `geosite.dat` 作为 GeoSite 数据，广告类别仍是 `geosite:category-ads-all`；只替换广告库时下载 `geoads.dat` 并用 `ext:geoads.dat:ads`。
- Mihomo MetaDB：设置 `geodata-mode: false`，`geox-url.mmdb` 指向未压缩的 Lite 或 Full `.metadb` 文件。
- Mihomo 规则集：以 `behavior: classical`、`format: yaml` 引用单类别 `.yaml`。sing-box 则用 `format: binary` 引用同类别 `.srs`。

## 本地构建

安装 Python 和 [uv](https://docs.astral.sh/uv/)，按 [.github/tool-versions.env](.github/tool-versions.env) 准备 `geo` 和官方 `sing-box`。可以把工具放在本目录的 `.cache/bin/`，通过 `--geo`、`--sing-box` 指定路径，无需全局安装。只有自行编译 `geo` 时才需要 Go。

```bash
uv sync --locked
uv run --locked python -m unittest discover -s tests -v
uv run --locked python build.py build --out-dir dist
```

`dist/release/` 是 Release 附件，`dist/mirror/` 是 `release` 分支快照。输出目录须是新路径。可用 `--xray-tag` 和 `--awa-commit` 固定输入，或用 `--input-dir` 从本地的 `geoip-lite.dat`、`geoip-full.dat`、上游 `geosite.dat` 和 `AWAvenue-Ads-Rule-Geosite.txt` 离线重跑；`--dat-only` 跳过规则集。

工作流默认构建并上传可审阅的 Actions 产物。维护者可在默认分支手动选择 `publish`；如需定时自动发布，再设置仓库变量 `GEODATA_PUBLISH=true`。发布分支是最新快照，每次都会替换；工作流列出超出最近六个自动版本的 Release 和标签，由维护者确认后清理。

## 数据与许可

- [XTLS/Xray-rules-dat](https://github.com/XTLS/Xray-rules-dat)：直接提供全部 GeoIP DAT 和原始 GeoSite DAT。上游 GeoSite 基于 [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community)，并补充地区规则。
- [IPinfo Lite](https://ipinfo.io/lite)：Xray GeoIP 的数据来源之一，采用 CC BY-SA 4.0。IP address data is powered by IPinfo.
- [TG-Twilight/AWAvenue-Ads-Rule](https://github.com/TG-Twilight/AWAvenue-Ads-Rule)：直接提供 `AWAvenue-Ads-Rule-Geosite.txt`；GPL-3.0。
- 本仓库以 [GPL-3.0](LICENSE) 分发；上游代码与各数据来源保留各自许可。
