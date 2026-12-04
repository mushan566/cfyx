import unittest

from scripts.update import normalize_line, normalize_text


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


if __name__ == "__main__":
    unittest.main()
