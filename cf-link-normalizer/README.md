# 节点列表备注规范化工具

定时抓取 43 个订阅链接（11 个优选域名 + 32 个优选 IP），只规范化每行 `#` 后面的备注，每个链接输出一个独立的 txt 文件；另外输出去重后按出现次数倒序排列的**域名全量**与 **IP 全量**文件。结果自动提交回本仓库，方便直接访问使用。

## 目录结构

```
.
├── links.json                  # 43 个链接配置（新增/删除链接只改这里）
├── scripts/update.py           # 抓取 + 规范化 + 汇总 + 写文件
├── tests/test_normalize.py     # 规则与汇总逻辑测试（11 项）
├── .github/workflows/update.yml# 定时工作流
└── output/                     # 生成结果（自动提交）
    ├── <每个链接一个>.txt       # 43 个文件
    ├── domains-all.txt         # 域名全量：去重 + 按出现次数倒序
    ├── ips-all.txt             # IP 全量：去重 + 按出现次数倒序
    └── manifest.json           # 更新时间、来源、成功/失败状态、汇总统计
```

## 链接清单

`links.json` 中按用途分组：

- **优选域名**（11 个）：BestCF 域名全量/迷你/亚洲版、VPS789 TOP10/20/50/100、甬哥、秋名山、Senflare、IRCF
- **优选 IP**（32 个）：WeTest、麒麟、Mia、辣子鸡、CFYes、AutoSubFBot、天诚 1/2、Gslege、君臻、GitHub 上多个 best_ips 仓库、至选、vvHan、甬哥、Lancelot TOP20/50/400、joname1、ahang39、gshtwy、NiREvil、090227 等

## 增删链接

编辑 `links.json`：

```json
{
  "links": [
    { "name": "wetest-ipv4", "url": "https://bestcf.pages.dev/wetest/ipv4.txt" },
    { "name": "domain-mini", "url": "https://bestcf.pages.dev/domain/mini.txt" }
  ]
}
```

- `name` 决定输出文件名 `output/<name>.txt`，可自定义；省略时由 URL 路径自动生成。
- 也可以直接写 URL 字符串，例如 `"https://example.com/node.txt"`。
- 提交后 GitHub Actions 会在下一个时间点自动更新；也可以到 Actions 页面手动点 **Run workflow** 立即执行。

## 备注规范化规则

只处理含 `#` 的行，`#` 前面的地址原样保留。备注按以下优先级提取**一个**规范标签：

1. **运营商**：移动 / 联通 / 电信 / 教育网（含 `CM`、`CU`、`CT` 等缩写）
2. **地区**：HK / JP / TW / SG / US / KR / DE / FR / NL / CA / AU / LV 等（含 `HKG`、`SIN`、`FRA`、`SJC` 和中文地名）
3. **域名用途**：官方入口 / 企业域名 / 大佬维护 / 亚洲域名等；有名称时保留名称
4. **兜底**：去掉营销词后的第一个有效词，没有则填 `节点` 或 `域名`

噪声清理包括：TG 联系方式、日期时间、重复 IP、网址、`[高速 by Jz 13M]`、emoji 旗帜、**零宽字符**（部分来源把 `HK` 写成 `H\u200bK`）等。

示例：

| 原始 | 规范化后 |
| --- | --- |
| `43.165.139.132:443#Mia优选 \| JP TG:@MiaChatChannel \| 43.165.139.132:443` | `43.165.139.132:443#JP` |
| `38.207.184.202:443#HK [高速 by Jz 13M]` | `38.207.184.202:443#HK` |
| `104.19.146.146:443#微测优选 \| 移动 \| HKG \| 104.19.146.146` | `104.19.146.146:443#移动` |
| `104.18.35.17:443#SG 🇸🇬` | `104.18.35.17:443#SG` |
| `104.16.105.166:443#US-5240a0` | `104.16.105.166:443#US` |
| `104.17.131.203:443#联通-SJC-443-WS-TLS` | `104.17.131.203:443#联通` |
| `www.decathlon.com:443#企业域名 \| 迪卡侬` | `www.decathlon.com:443#迪卡侬` |

规则的词典和优先级集中在 `scripts/update.py` 顶部，想调整标签风格直接改那里，并同步修改 `tests/test_normalize.py` 中的断言。

## 全量汇总文件

- `output/domains-all.txt`：从所有链接中提取域名，小写归一、**去重**，按出现次数从多到少排列，次数相同按字母序；每行一个域名
- `output/ips-all.txt`：从所有链接中提取 IP（IPv4/IPv6），**去重**，同样按出现次数倒序；每行一个 IP
- 统计的是主机在所有源文件中出现的总次数；同一 IP 的不同端口分别计数
- 带 `#` 的注释行、更新时间占位行不计入
- `output/manifest.json` 的 `aggregates` 字段记录了唯一数量、总出现次数和各文件 Top 10

## 输出文件怎么访问

每次运行后 `output/` 下的 txt 会被提交到仓库，可直接用 raw 链接访问，例如：

```
https://raw.githubusercontent.com/<你的用户名>/<仓库名>/main/output/wetest-ipv4.txt
https://raw.githubusercontent.com/<你的用户名>/<仓库名>/main/output/domains-all.txt
https://raw.githubusercontent.com/<你的用户名>/<仓库名>/main/output/ips-all.txt
```

也可以接入 jsDelivr CDN 做缓存加速：

```
https://cdn.jsdelivr.net/gh/<你的用户名>/<仓库名>@main/output/ips-all.txt
```

`output/manifest.json` 记录了每个文件的最近更新时间、来源链接和抓取状态，便于检查某次是否失败。单个链接抓取失败时会保留上一次的文件，不会被清空。

## 定时运行

`.github/workflows/update.yml` 默认每 6 小时运行一次（北京时间 08:00 / 14:00 / 20:00 / 02:00）。修改 `cron` 即可调整频率，例如每 3 小时：

```yaml
- cron: "0 */3 * * *"
```

注意：GitHub 的定时任务在高峰期可能延迟数分钟到数十分钟，属于平台常见现象。

## 本地运行

```bash
python -m unittest discover -s tests -v
python scripts/update.py
```

脚本仅依赖 Python 标准库，3.8 及以上版本均可运行，无需安装第三方包。

## 说明

本仓库只做内容整理与转发，不对上游节点做任何可用性、安全性承诺。请自行评估并遵守相关服务条款。
