import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import scripts.update as updater
from scripts.update import extract_host, normalize_line, normalize_text


class NormalizeLineTests(unittest.TestCase):
    def test_user_examples(self):
        cases = [
            (
                "43.165.139.132:443#Mia优选 | JP TG:@MiaChatChannel | 43.165.139.132:443",
                "43.165.139.132:443#JP",
            ),
            (
                "38.207.184.202:443#HK [高速 by Jz 13M]",
                "38.207.184.202:443#HK",
            ),
            (
                "104.19.146.146:443#微测优选 | 移动 | HKG | 104.19.146.146",
                "104.19.146.146:443#移动",
            ),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                self.assertEqual(normalize_line(source), expected)

    def test_isp_beats_region(self):
        self.assertEqual(
            normalize_line("162.159.160.57:443#微测优选 | 联通 | FRA | 162.159.160.57"),
            "162.159.160.57:443#联通",
        )
        self.assertEqual(
            normalize_line("172.66.0.172:443#CF 电信优选 | 172.66.0.172"),
            "172.66.0.172:443#电信",
        )
        self.assertEqual(
            normalize_line("104.21.33.73:443#微测优选 | 联通 | HKG | 104.21.33.73"),
            "104.21.33.73:443#联通",
        )

    def test_region_codes(self):
        self.assertEqual(
            normalize_line("1.2.3.4:443#微测优选 | 电信 | SIN | 1.2.3.4"),
            "1.2.3.4:443#电信",
        )
        self.assertEqual(normalize_line("1.2.3.4:443#JP"), "1.2.3.4:443#JP")
        self.assertEqual(normalize_line("1.2.3.4:443#hkg"), "1.2.3.4:443#HK")

    def test_domain_entries(self):
        cases = [
            ("www.decathlon.com:443#企业域名 | 迪卡侬", "www.decathlon.com:443#迪卡侬"),
            ("162.159.198.1:443#官方入口 | MASQUE", "162.159.198.1:443#MASQUE"),
            ("saas.sin.fan:443#大佬维护 | MIYU", "saas.sin.fan:443#MIYU"),
            (
                "saas.sin.fan:443#CM随机优选 | 12-04 15:08:29 | BestCF.pages.dev",
                "saas.sin.fan:443#移动",
            ),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                self.assertEqual(normalize_line(source), expected)

    def test_passthrough(self):
        self.assertEqual(normalize_line(""), "")
        self.assertEqual(normalize_line("#备注"), "#备注")
        self.assertEqual(normalize_line("1.2.3.4:443"), "1.2.3.4:443")

    def test_normalize_text(self):
        text = "1.2.3.4:443#HK [高速]\n2.3.4.5:443#微测优选 | 移动 | HKG\n"
        self.assertEqual(
            normalize_text(text),
            "1.2.3.4:443#HK\n2.3.4.5:443#移动\n",
        )


class RealWorldFormatTests(unittest.TestCase):
    def test_zero_width_characters(self):
        source = "216.236.51.45:1891#Mia优选 | H\u200bK\u200b \u200bT\u200bG\u200b:\u200b@\u200bMiaChatChannel | 216.236.51.45:1891"
        self.assertEqual(normalize_line(source), "216.236.51.45:1891#HK")

    def test_flags_and_suffixes(self):
        cases = [
            ("104.18.35.17:443#SG 🇸🇬", "104.18.35.17:443#SG"),
            ("104.16.105.166:443#US-5240a0", "104.16.105.166:443#US"),
            ("103.234.53.220:8443#HK›HKG天诚🌐官方🌐群组™：@zyssadmin", "103.234.53.220:8443#HK"),
            ("104.17.131.203:443#联通-SJC-443-WS-TLS", "104.17.131.203:443#联通"),
            ("5.34.214.232:443#辣子鸡优选 | 拉脱维亚 LV | 5.34.214.232:443", "5.34.214.232:443#LV"),
            ("104.18.38.253:443#新加坡|62ms|10.3MB/s", "104.18.38.253:443#SG"),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                self.assertEqual(normalize_line(source), expected)

    def test_domain_category_not_used_as_label(self):
        self.assertEqual(
            normalize_line("polestar.com:443#亚洲域名 | 中国极星汽车"),
            "polestar.com:443#中国极星汽车",
        )
        self.assertEqual(
            normalize_line("ip.skk.moe:443#VPS789优选 | ip.skk.moe"),
            "ip.skk.moe:443#ip.skk.moe",
        )


class AggregateTests(unittest.TestCase):
    def test_extract_host(self):
        cases = [
            ("1.2.3.4:443#HK", ("ip", "1.2.3.4")),
            ("1.2.3.4", ("ip", "1.2.3.4")),
            ("[2606:4700::1111]:443#JP", ("ip", "2606:4700::1111")),
            ("www.example.com:443#企业域名 | 示例", ("domain", "www.example.com")),
            ("# 20 best cf ips scanned", None),
            ("ipv4.list.updated.at#Upd20261204_01:43", None),
            ("不是地址", None),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                self.assertEqual(extract_host(source), expected)

    def test_write_aggregate_ranks_and_dedupes(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(updater, "OUTPUT_DIR", Path(directory)):
                meta = updater.write_aggregate(
                    "domains-all.txt",
                    Counter({"b.com": 3, "a.com": 5, "c.com": 3}),
                )
            content = (Path(directory) / "domains-all.txt").read_text(encoding="utf-8")
            self.assertEqual(content, "a.com\nb.com\nc.com\n")
            self.assertEqual(meta["unique"], 3)
            self.assertEqual(meta["total_occurrences"], 11)
            self.assertEqual(meta["top10"][0], {"host": "a.com", "count": 5})


if __name__ == "__main__":
    unittest.main()
