#!/usr/bin/env python3
"""抓取 links.json 中的链接，规范化每行 # 后的备注，每个链接输出一个 txt 文件。

仅依赖 Python 标准库，Python 3.8+ 可直接运行。
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "links.json"
OUTPUT_DIR = ROOT / "output"

USER_AGENT = "Mozilla/5.0 (compatible; LinkNoteNormalizer/1.0)"
TIMEOUT = 20
RETRIES = 3

# ---------------------------------------------------------------------------
# 备注标签词典：命中优先级 运营商 > 地区 > 域名用途 > 兜底
# ---------------------------------------------------------------------------

ISP_ALIASES = [
    ("中国移动", "移动"), ("中国联通", "联通"), ("中国电信", "电信"),
    ("移动", "移动"), ("联通", "联通"), ("电信", "电信"),
    ("教育网", "教育网"), ("cernet", "教育网"),
    ("cmcc", "移动"), ("cm", "移动"),
    ("cucc", "联通"), ("cu", "联通"),
    ("ctcc", "电信"), ("ct", "电信"),
]

REGION_ALIASES = [
    ("香港", "HK"), ("hongkong", "HK"), ("hkg", "HK"), ("hk", "HK"),
    ("日本", "JP"), ("东京", "JP"), ("nrt", "JP"), ("jpn", "JP"), ("jp", "JP"),
    ("台湾", "TW"), ("台北", "TW"), ("tpe", "TW"), ("twn", "TW"), ("tw", "TW"),
    ("新加坡", "SG"), ("sin", "SG"), ("sgp", "SG"), ("sg", "SG"),
    ("美国", "US"), ("洛杉矶", "US"), ("纽约", "US"), ("lax", "US"),
    ("sfo", "US"), ("jfk", "US"), ("ord", "US"), ("sjc", "US"),
    ("usa", "US"), ("us", "US"),
    ("韩国", "KR"), ("首尔", "KR"), ("icn", "KR"), ("kor", "KR"), ("kr", "KR"),
    ("英国", "GB"), ("伦敦", "GB"), ("lhr", "GB"), ("uk", "GB"), ("gb", "GB"),
    ("德国", "DE"), ("法兰克福", "DE"), ("fra", "DE"), ("de", "DE"),
    ("法国", "FR"), ("巴黎", "FR"), ("cdg", "FR"), ("fr", "FR"),
    ("荷兰", "NL"), ("阿姆斯特丹", "NL"), ("ams", "NL"), ("nl", "NL"),
    ("加拿大", "CA"), ("多伦多", "CA"), ("yyz", "CA"), ("ca", "CA"),
    ("澳大利亚", "AU"), ("澳洲", "AU"), ("悉尼", "AU"), ("syd", "AU"), ("au", "AU"),
    ("俄罗斯", "RU"), ("莫斯科", "RU"), ("svo", "RU"), ("ru", "RU"),
    ("印度", "IN"), ("孟买", "IN"), ("bom", "IN"), ("in", "IN"),
    ("巴西", "BR"), ("gru", "BR"), ("br", "BR"),
    ("印尼", "ID"), ("雅加达", "ID"), ("cgk", "ID"), ("id", "ID"),
    ("泰国", "TH"), ("曼谷", "TH"), ("bkk", "TH"), ("th", "TH"),
    ("越南", "VN"), ("胡志明", "VN"), ("sgn", "VN"), ("vn", "VN"),
    ("马来西亚", "MY"), ("吉隆坡", "MY"), ("kul", "MY"), ("my", "MY"),
    ("菲律宾", "PH"), ("马尼拉", "PH"), ("mnl", "PH"), ("ph", "PH"),
    ("土耳其", "TR"), ("伊斯坦布尔", "TR"), ("ist", "TR"), ("tr", "TR"),
    ("瑞士", "CH"), ("苏黎世", "CH"), ("zrh", "CH"), ("ch", "CH"),
    ("瑞典", "SE"), ("斯德哥尔摩", "SE"), ("arn", "SE"), ("se", "SE"),
    ("意大利", "IT"), ("米兰", "IT"), ("mxp", "IT"), ("it", "IT"),
    ("西班牙", "ES"), ("马德里", "ES"), ("mad", "ES"), ("es", "ES"),
    ("波兰", "PL"), ("pl", "PL"),
    ("拉脱维亚", "LV"), ("lv", "LV"),
    ("南非", "ZA"), ("za", "ZA"),
    ("新西兰", "NZ"), ("奥克兰", "NZ"), ("akl", "NZ"), ("nz", "NZ"),
    ("阿根廷", "AR"), ("ar", "AR"),
    ("墨西哥", "MX"), ("mex", "MX"), ("mx", "MX"),
    ("以色列", "IL"), ("tlv", "IL"), ("il", "IL"),
    ("阿联酋", "AE"), ("迪拜", "AE"), ("dxb", "AE"), ("ae", "AE"),
    ("沙特", "SA"), ("saudi", "SA"), ("sa", "SA"),
    ("埃及", "EG"), ("eg", "EG"),
    ("乌克兰", "UA"), ("ua", "UA"),
    ("捷克", "CZ"), ("prg", "CZ"), ("cz", "CZ"),
    ("奥地利", "AT"), ("vie", "AT"), ("at", "AT"),
    ("比利时", "BE"), ("bru", "BE"), ("be", "BE"),
    ("丹麦", "DK"), ("cph", "DK"), ("dk", "DK"),
    ("挪威", "NO"), ("osl", "NO"), ("no", "NO"),
    ("芬兰", "FI"), ("hel", "FI"), ("fi", "FI"),
    ("爱尔兰", "IE"), ("dub", "IE"), ("ie", "IE"),
    ("葡萄牙", "PT"), ("lis", "PT"), ("pt", "PT"),
    ("希腊", "GR"), ("ath", "GR"), ("gr", "GR"),
    ("匈牙利", "HU"), ("bud", "HU"), ("hu", "HU"),
]

DOMAIN_CATEGORIES = {
    "官方入口", "企业域名", "大佬维护", "精选域名", "亚洲域名",
    "优选域名", "迷你版", "全量版", "域名", "入口", "大佬", "官方",
}

MARKETING_SUFFIXES = ("优选", "精选", "高速", "免费", "专用", "专属")
DROP_LABELS = {"优选网", "优选", "精选", "高速", "免费", "分享", "by", "jz", "tg"}

NOISE_PATTERNS = [
    r"TG[:：]?\s*@?[\w-]+",
    r"t\.me/[\w-]+",
    r"@[A-Za-z0-9_]+",
    r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b",
    r"\b\d{4}-\d{1,2}-\d{1,2}\b",
    r"\b\d{1,2}-\d{1,2}(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?\b",
    r"\b\d{1,2}:\d{2}(?::\d{2})?\b",
    r"\b[\w-]+(?:\.[\w-]+)+\.(?:com|net|org|dev|xyz|io|me|cc|top|club|site|online|"
    r"cn|info|biz|store|shop|vip|work|live|cloud|link|fun|icu|pw|us|uk|de|fr|jp)\b",
    r"\b\d+(?:\.\d+)?\s*(?:Mbps|MB/s|Mb/s|KB/s|M|S)\b",
    r"\[[^\]]*\]", r"【[^】]*】", r"（[^）]*）", r"\([^)]*\)",
    r"[\U0001F000-\U0001FAFF]", r"[™©®]",
    r"[▼▲★☆✦✓✔·•›]",
]
NOISE_RE = re.compile("|".join("(?:%s)" % p for p in NOISE_PATTERNS), re.IGNORECASE)
TOKEN_SPLIT_RE = re.compile(r"[|｜/,，、\s\[\]【】（）()]+")


def _alias_hit(token: str, alias: str) -> bool:
    low = token.lower()
    if re.fullmatch(r"[a-z]+", alias):
        return re.search(r"(?<![a-z])%s(?![a-z])" % re.escape(alias), low) is not None
    return alias in low


def match_isp(token: str) -> str:
    for alias, canonical in ISP_ALIASES:
        if _alias_hit(token, alias):
            return canonical
    return ""


def match_region(token: str) -> str:
    for alias, canonical in REGION_ALIASES:
        if _alias_hit(token, alias):
            return canonical
    return ""


def clean_remark(remark: str) -> list:
    # 部分来源会在每个字符间插入零宽空格（如 H\u200bK），先清理再识别
    text = re.sub(r"[\u200b-\u200f\ufeff]", "", remark)
    text = NOISE_RE.sub(" ", text)
    return [t.strip() for t in TOKEN_SPLIT_RE.split(text) if t.strip()]


def strip_marketing(token: str) -> str:
    text = token.strip()
    for suffix in MARKETING_SUFFIXES:
        if text.endswith(suffix) and len(text) > len(suffix):
            text = text[: -len(suffix)]
            break
    text = text.strip(" -_|·")
    return "" if text.lower() in DROP_LABELS else text


def is_ip_address(address: str) -> bool:
    return bool(re.match(r"^\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?$", address))


def truncate(label: str, limit: int = 16) -> str:
    return label if len(label) <= limit else label[:limit]


def domain_label(tokens: list) -> str:
    meaningful = []
    for token in tokens:
        value = strip_marketing(token)
        if value and value not in DOMAIN_CATEGORIES:
            meaningful.append(value)
    if meaningful:
        return truncate(meaningful[-1])
    for token in tokens:
        value = strip_marketing(token)
        if value in DOMAIN_CATEGORIES:
            return value
    return ""


def fallback_label(tokens: list, is_domain: bool) -> str:
    for token in tokens:
        value = strip_marketing(token)
        if value and value not in DOMAIN_CATEGORIES:
            return truncate(value)
    for token in tokens:
        value = strip_marketing(token)
        if value in DOMAIN_CATEGORIES:
            return value
    return "域名" if is_domain else "节点"


def make_label(remark: str, address: str) -> str:
    tokens = clean_remark(remark)
    is_domain = not is_ip_address(address)

    # 1. 运营商（移动 / 联通 / 电信 / 教育网）
    for token in tokens:
        label = match_isp(token)
        if label:
            return label

    # 2. 地区（HK / JP / SG / DE ...）
    for token in tokens:
        label = match_region(token)
        if label:
            return label

    # 3. 域名类条目：保留用途或名称
    if is_domain:
        label = domain_label(tokens)
        if label:
            return label

    # 4. 兜底：去掉营销词后的第一个有效词
    return fallback_label(tokens, is_domain)


def normalize_line(line: str) -> str:
    original = line.rstrip("\r\n")
    if "#" not in original:
        return original
    address, remark = original.split("#", 1)
    address = address.strip()
    if not address:
        return original
    label = make_label(remark, address)
    if not label:
        return original
    return "%s#%s" % (address, truncate(label))


def normalize_text(text: str) -> str:
    return "\n".join(normalize_line(line) for line in text.splitlines()).rstrip("\n") + "\n"


# ---------------------------------------------------------------------------
# 域名 / IP 全量汇总
# ---------------------------------------------------------------------------

DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)(?:[a-zA-Z0-9_-]{1,63}\.)+[a-zA-Z0-9-]{2,63}$"
)
SKIP_HOST_SUFFIXES = (".updated.at",)


def extract_host(line: str):
    """从一行中提取 (类型, 主机)，类型取 'ip' 或 'domain'。"""
    text = re.sub(r"[\u200b-\u200f\ufeff]", "", line).strip()
    if not text or text.startswith("#"):
        return None
    head = text.split("#", 1)[0].strip()
    if not head:
        return None
    head = re.sub(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", "", head)
    parts = head.split()
    head = parts[0] if parts else ""
    head = head.split("/")[0].strip()
    if not head:
        return None

    bracketed = re.match(r"^\[([^\]]+)\](?::\d+)?$", head)
    if bracketed:
        host = bracketed.group(1)
    else:
        host = head.rsplit(":", 1)[0] if re.search(r":\d+$", head) else head
    host = host.strip().rstrip(".")
    if not host or host.lower().endswith(SKIP_HOST_SUFFIXES):
        return None

    try:
        return ("ip", str(ipaddress.ip_address(host)))
    except ValueError:
        pass
    if DOMAIN_RE.match(host):
        return ("domain", host.lower())
    return None


def write_aggregate(filename: str, counter: Counter) -> dict:
    ranked = sorted(counter.items(), key=lambda item: (-item[1], item[0]))
    (OUTPUT_DIR / filename).write_text(
        "".join("%s\n" % host for host, _ in ranked),
        encoding="utf-8",
    )
    return {
        "file": "output/%s" % filename,
        "unique": len(ranked),
        "total_occurrences": sum(counter.values()),
        "top10": [{"host": host, "count": count} for host, count in ranked[:10]],
    }


# ---------------------------------------------------------------------------
# 抓取与输出
# ---------------------------------------------------------------------------

def fetch(url: str) -> str:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "text/plain,*/*"},
    )
    for attempt in range(RETRIES):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                raw = response.read()
            break
        except Exception:
            if attempt == RETRIES - 1:
                raise
            time.sleep(1.5 * (attempt + 1))

    for encoding in ("utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def auto_name(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    base = re.sub(r"[^A-Za-z0-9._-]+", "-", parts.path.strip("/")).strip("-") or "link"
    if parts.query:
        base += "-" + hashlib.sha1(parts.query.encode("utf-8")).hexdigest()[:6]
    return base


def load_links() -> list:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    raw_links = config.get("links", config) if isinstance(config, dict) else config
    links = []
    for item in raw_links:
        if isinstance(item, str):
            links.append((auto_name(item), item))
        else:
            url = item.get("url", "")
            if not url:
                continue
            links.append((item.get("name") or auto_name(url), url))
    return links


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "links": [],
    }
    used_names = set()
    totals = {"domain": Counter(), "ip": Counter()}

    for name, url in load_links():
        original_name = name
        if name in used_names:
            name = "%s-%s" % (name, hashlib.sha1(url.encode("utf-8")).hexdigest()[:6])
        used_names.add(name)

        output_path = OUTPUT_DIR / ("%s.txt" % name)
        try:
            text = fetch(url)
            lines = text.splitlines()
            normalized = normalize_text(text)
            output_path.write_text(normalized, encoding="utf-8")
            for line in lines:
                host = extract_host(line)
                if host:
                    totals[host[0]][host[1]] += 1
            status = "ok"
            count = len(lines)
        except Exception as exc:
            status = "error: %s" % str(exc)[:200]
            count = 0
            if not output_path.exists():
                output_path.write_text("", encoding="utf-8")

        manifest["links"].append({
            "name": name,
            "source": url,
            "status": status,
            "lines": count,
            "file": "output/%s.txt" % name,
            "renamed_from": original_name if original_name != name else None,
        })
        print("[%s] %s <- %s (%d lines)" % (status, name, url, count))

    manifest["aggregates"] = {
        "domains": write_aggregate("domains-all.txt", totals["domain"]),
        "ips": write_aggregate("ips-all.txt", totals["ip"]),
    }
    print(
        "[aggregate] domains: %d unique / %d occurrences; ips: %d unique / %d occurrences"
        % (
            manifest["aggregates"]["domains"]["unique"],
            manifest["aggregates"]["domains"]["total_occurrences"],
            manifest["aggregates"]["ips"]["unique"],
            manifest["aggregates"]["ips"]["total_occurrences"],
        )
    )

    (OUTPUT_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
