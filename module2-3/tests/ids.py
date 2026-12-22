"""ID 검사 공통 로직: 매핑(notes/FEATURE_MAP.md)과 테스트 주석의 ID가 서로 맞는지 본다."""

import re
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
FEATURE_ID = re.compile(r"F-(CATALOG|PRICING|PICKUP|COMMON)-(\d{3})")
TEST_ID = re.compile(r"T-(CATALOG|PRICING|PICKUP|COMMON)-(\d{3})-(FUNC|REG|INT|PERF)-(\d{3})")
MAPPED = re.compile(r"(T-[A-Z]+-\d{3}-[A-Z]+-\d{3})\s*→\s*(test_\w+)")


def map_rows(domains):
    """[(기능 ID, {테스트 ID: 테스트 이름})] — 지정한 도메인의 행만."""
    rows = []
    for line in (APP / "notes" / "FEATURE_MAP.md").read_text(encoding="utf-8").splitlines():
        if not line.startswith("| F-"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells[0].split("-")[1] in domains:
            rows.append((cells[0], MAPPED.findall(cells[3])))
    return rows


def commented_tests(domains):
    """[(테스트 이름, 바로 위 주석)] — 지정한 도메인의 ID가 주석에 있는 테스트만."""
    found = []
    for folder in ("catalog", "reservations"):
        for path in sorted((APP / folder / "tests").glob("test_*.py")):
            comment = []
            for line in path.read_text(encoding="utf-8").splitlines():
                text = line.strip()
                name = re.match(r"def (test_\w+)", text)
                if text.startswith("#"):
                    comment.append(text)
                elif name:
                    joined = " ".join(comment)
                    if any(f"-{domain}-" in joined for domain in domains):
                        found.append((name.group(1), joined))
                    comment = []
                elif not text.startswith("@"):
                    comment = []
    return found


class IdChecks:
    """TestCase와 함께 상속해서 쓴다. DOMAINS에 검사할 도메인을 적는다."""

    DOMAINS = ()

    def test_id_format(self):
        for feature, tests in map_rows(self.DOMAINS):
            self.assertRegex(feature, FEATURE_ID)
            for test_id, _ in tests:
                match = TEST_ID.fullmatch(test_id)
                self.assertIsNotNone(match, test_id)
                self.assertEqual(f"F-{match[1]}-{match[2]}", feature, test_id)

    def test_id_unique(self):
        rows = map_rows(self.DOMAINS)
        in_map = [feature for feature, _ in rows] + [t for _, tests in rows for t, _ in tests]
        in_code = [m.group(0) for _, comment in commented_tests(self.DOMAINS) for m in TEST_ID.finditer(comment)]
        for ids in (in_map, in_code):
            self.assertEqual([i for i, n in Counter(ids).items() if n > 1], [], "중복 ID")

    def test_id_map_matches_comments(self):
        mapped = {t: (name, feature) for feature, tests in map_rows(self.DOMAINS) for t, name in tests}
        in_code = {}
        for name, comment in commented_tests(self.DOMAINS):
            feature = FEATURE_ID.search(comment)
            for m in TEST_ID.finditer(comment):
                in_code[m.group(0)] = (name, feature.group(0) if feature else None)
        # 테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 mapped에 없으므로 건너뛴다
        self.assertEqual(mapped, in_code)
