# Geodata

Geodata 是 [Xray-rules-dat](https://github.com/XTLS/Xray-rules-dat) 的下游，提供 Mihomo MetaDB、Xray GeoSite、sing-box SRS 和 Mihomo classical 规则集。

GeoIP 取自 Xray-rules-dat 的 Lite 和 Full 版本。上游基于 [IPinfo Lite](https://ipinfo.io/lite)，并补充地区路由和常用服务所需的 IP 数据，覆盖 IPv4 和 IPv6。本项目保留其类别和网段，将数据转换为 MetaDB。

GeoSite 取自 Xray-rules-dat 的标准版。上游基于 [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community)，并补充地区域名规则。本项目将 [AWAvenue](https://github.com/TG-Twilight/AWAvenue-Ads-Rule) 并入 `category-ads-all`，再用合并后的数据生成各格式的域名规则。

## 快速下载

以下链接在首次发布后可用，始终指向最新版本。

| 数据 | 文件名 | GitHub Releases |
| --- | --- | --- |
| GeoIP Lite | `geoip-lite.metadb` | [MetaDB](https://github.com/zephyrx42/geodata/releases/latest/download/geoip-lite.metadb) / [gzip](https://github.com/zephyrx42/geodata/releases/latest/download/geoip-lite.metadb.gz) |
| GeoIP Full | `geoip-full.metadb` | [MetaDB](https://github.com/zephyrx42/geodata/releases/latest/download/geoip-full.metadb) / [gzip](https://github.com/zephyrx42/geodata/releases/latest/download/geoip-full.metadb.gz) |
| GeoSite 全库（含 AWAvenue） | `geosite.dat` | [DAT](https://github.com/zephyrx42/geodata/releases/latest/download/geosite.dat) / [gzip](https://github.com/zephyrx42/geodata/releases/latest/download/geosite.dat.gz) |
| 独立广告库 | `geoads.dat` | [DAT](https://github.com/zephyrx42/geodata/releases/latest/download/geoads.dat) / [gzip](https://github.com/zephyrx42/geodata/releases/latest/download/geoads.dat.gz) |
| GeoSite 规则集 | `geosite-srs.tar.gz` / `geosite-clash.tar.gz` | [sing-box SRS](https://github.com/zephyrx42/geodata/releases/latest/download/geosite-srs.tar.gz) / [Mihomo YAML](https://github.com/zephyrx42/geodata/releases/latest/download/geosite-clash.tar.gz) |
| 广告规则明文、数据来源 | `geoads.txt` / `SOURCES` | [广告规则明文](https://github.com/zephyrx42/geodata/releases/latest/download/geoads.txt) / [数据来源](https://github.com/zephyrx42/geodata/releases/latest/download/SOURCES) |

### GeoIP Lite 与 Full

Lite 和 Full 都包含地区路由所需的类别、私有网段和常用服务网段。如果还需要按国家或地区的地理归属匹配 IP，或者需要全球 Anycast 地址，请下载 Full。

两版都可以用 `in-cn` 匹配适合从中国大陆直连的 IP。Lite 的 `cn` 是 `in-cn` 的兼容别名，Full 的 `cn` 则按地理归属匹配。类别和数据来源见 [Xray-rules-dat 的 GeoIP 说明](https://github.com/XTLS/Xray-rules-dat/blob/geoip/README.md)。如果只需要几个类别，可直接从 [上游 `release` 分支](https://github.com/XTLS/Xray-rules-dat/tree/release/geoip)下载对应的 MRS、SRS 或 Clash 规则。

### GeoSite 全库与独立广告库

`geosite.dat` 保留上游标准版的全部类别和属性，其中 `category-ads-all` 默认包含 AWAvenue。SRS 和 Mihomo classical YAML 从同一份合并后的数据生成，也可以按类别下载。

如果只需要广告规则，可以下载小一些的 `geoads.dat`。它只包含一个名为 `ads` 的类别，内容与全库中合并后的 `category-ads-all` 相同。`geoads.txt` 供查看规则内容。

## 下载说明

### GitHub Releases

[发布页](https://github.com/zephyrx42/geodata/releases)提供完整数据文件、规则集归档，以及仍保留的历史版本。GeoIP Full 的原文件和 gzip、两个规则集归档、`geoads.txt` 仅在这里提供。

自动更新可使用以下固定地址。将 `<文件名>` 换成所需文件名，即可获取最新版本：

```text
https://github.com/zephyrx42/geodata/releases/latest/download/<文件名>
```

### `release` 分支

此分支只保留最新快照，包含 GeoIP Lite、`geosite.dat`、`geoads.dat` 及它们的 gzip 文件，也提供单类别规则集和 `SOURCES`。请在 [`release` 分支](https://github.com/zephyrx42/geodata/tree/release)中找到所需文件，把 `<路径>` 换成它在分支中的路径（例如 `geosite/srs/category-ads-all.srs`）：

```text
https://raw.githubusercontent.com/zephyrx42/geodata/release/<路径>
```

如果无法访问 GitHub，可以使用 jsDelivr 镜像，路径与 `release` 分支相同：

- 默认：`https://cdn.jsdelivr.net/gh/zephyrx42/geodata@release/<路径>`
- Fastly：`https://fastly.jsdelivr.net/gh/zephyrx42/geodata@release/<路径>`

建议优先从 GitHub 下载。[jsDelivr 有文件和包大小限制](https://github.com/jsdelivr/jsdelivr#restrictions)；如果分支中找不到所需类别，请下载对应的完整规则集归档。

每个数据文件都有对应的 `<文件名>.sha256sum`，可在同一位置下载。要查看本次构建使用的上游版本、下载地址和摘要，请下载 `SOURCES`。

## 使用

### Xray

将本项目的 `geosite.dat` 放入 Xray 资源目录，即可沿用 `geosite:category-ads-all`。如果想保留现有的 GeoSite 库，只需把 `geoads.dat` 放入同一目录，并在路由规则中改用 `ext:geoads.dat:ads`。

将以下片段合并到现有配置，Xray 会在运行环境的本地时间每天 04:00 更新 `geosite.dat`：

```json
{
  "geodata": {
    "cron": "0 4 * * *",
    "assets": [
      {
        "url": "https://github.com/zephyrx42/geodata/releases/latest/download/geosite.dat.gz",
        "file": "geosite.dat"
      }
    ]
  }
}
```

更新目标必须是资源目录中已存在的文件。Xray 会自动解压 `.dat.gz`。如果只更新独立广告库，把示例中的下载文件名改为 `geoads.dat.gz`，目标文件改为 `geoads.dat`。其他选项见 [Xray 的 Geodata 配置说明](https://xtls.github.io/en/config/geodata.html)。

### Mihomo

使用 MetaDB 时，将 `geodata-mode` 设为 `false`，并让 `geox-url.mmdb` 指向未压缩的 `.metadb` 文件。如果需要 Full，把示例的文件名改为 `geoip-full.metadb`。

```yaml
geodata-mode: false
geox-url:
  mmdb: https://github.com/zephyrx42/geodata/releases/latest/download/geoip-lite.metadb
  geosite: https://github.com/zephyrx42/geodata/releases/latest/download/geosite.dat
```

如果只想加载某个域名类别，可添加 [rule provider](https://wiki.metacubex.one/en/config/rule-providers/)，将 `behavior` 设为 `classical`，将 `format` 设为 `yaml`。例如，用 `geosite/clash/category-ads-all.yaml` 创建名为 `ads` 的 provider，再在路由规则中引用 `RULE-SET,ads,REJECT`。

### sing-box

单类别 SRS 可作为 [远程规则集](https://sing-box.sagernet.org/configuration/rule-set/)使用。以下示例定义名为 `ads` 的规则集，路由规则可用 `"rule_set": "ads"` 匹配它：

```json
{
  "route": {
    "rule_set": [
      {
        "type": "remote",
        "tag": "ads",
        "format": "binary",
        "url": "https://raw.githubusercontent.com/zephyrx42/geodata/release/geosite/srs/category-ads-all.srs"
      }
    ]
  }
}
```

## 构建与发布

### 本地构建

构建需要 Python、[uv](https://docs.astral.sh/uv/)、`geo` 和 `sing-box`，工具版本见 [.github/tool-versions.env](.github/tool-versions.env)。请将两个工具加入 `PATH`，或用 `--geo` 和 `--sing-box` 指定本地二进制的路径。自行编译 `geo` 时才需要 Go。

```bash
uv sync --locked
uv run --locked python -m unittest discover -s tests -v
uv run --locked python build.py build --out-dir dist
```

输出目录必须尚不存在。`dist/release/` 存放 Release 附件，`dist/mirror/` 存放 `release` 分支快照。

默认使用最新的上游版本。要重跑已有版本，可用 `--xray-tag` 和 `--awa-commit` 固定输入；也可以用 `--input-dir` 指向含 `geoip-lite.dat`、`geoip-full.dat`、上游 `geosite.dat` 和 `AWAvenue-Ads-Rule-Geosite.txt` 的目录，进行离线构建。只需要 DAT 和 MetaDB 时，加上 `--dat-only`。

### GitHub Actions

[发布工作流](.github/workflows/release.yml)每天 UTC 03:30 检查上游，并支持手动运行。默认只构建并上传 Actions 产物；要发布，可在默认分支手动勾选 `publish`，或设置仓库变量 `GEODATA_PUBLISH=true` 启用定时发布。

发布会更新 `release` 分支并创建带有 UTC 时间戳的 Release。工作流列出超过最近六个自动版本的 Release 和标签，供维护者确认后清理。

## 源码与许可

本仓库以 [GPL-3.0](LICENSE) 分发。直接数据输入为 [Xray-rules-dat](https://github.com/XTLS/Xray-rules-dat) 的 GeoIP、GeoSite 和 [AWAvenue](https://github.com/TG-Twilight/AWAvenue-Ads-Rule) 的 GeoSite 明文；上游各自保留其许可，具体使用了哪些版本，可查阅各版本的 `SOURCES`。

## 致谢

- [XTLS/Xray-rules-dat](https://github.com/XTLS/Xray-rules-dat) 提供 GeoIP Lite、GeoIP Full 和标准 GeoSite。
- [TG-Twilight/AWAvenue-Ads-Rule](https://github.com/TG-Twilight/AWAvenue-Ads-Rule) 提供 `AWAvenue-Ads-Rule-Geosite.txt`（GPL-3.0）。
