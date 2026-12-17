"""ID 검사의 공통 로직. 기능 ID · 테스트 ID가 `notes/FEATURE_MAP.md`와 테스트 주석에서 맞는지 본다.

- 기능 ID: F-{DOMAIN}-{NNN}
- 테스트 ID: T-{DOMAIN}-{NNN}-{TYPE}-{NNN} (앞 NNN은 그 기능의 번호)
- 테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)은 건너뛴다.
- 테스트 주석에 ID가 없으면(문제 1 테스트) 주석 검사는 건너뛰고, 매핑의 테스트 이름이 코드에 있는지만 본다.
각 검사 함수는 문제 문장의 목록을 돌려준다(빈 목록 = 통과).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP_PATH = ROOT / "notes" / "FEATURE_MAP.md"

DOMAINS = ("CATALOG", "PRICING", "PICKUP", "COMMON")
TYPES = ("FUNC", "REG", "INT", "PERF")

FEATURE_RE = re.compile(r"^F-(%s)-(\d{3})$" % "|".join(DOMAINS))
TEST_RE = re.compile(r"^T-(%s)-(\d{3})-(%s)-(\d{3})$" % ("|".join(DOMAINS), "|".join(TYPES)))
PAIR_RE = re.compile(r"(T-[^\s→|<]+)\s*→\s*(\w+)")
COMMENT_ID_RE = re.compile(r"(?<![\w-])([FT]-[A-Z]+-[0-9][A-Z0-9-]*)")
DEF_RE = re.compile(r"^\s*def (test_\w+)\(")
BLANK_CELLS = {"", "-", "—", "없음"}


def parse_map(text):
    """매핑 표의 행(첫 칸이 `F-`로 시작)을 읽는다. 칸 수가 맞지 않는 행은 cells 길이로 알린다."""
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not cells[0].startswith("F-"):
            continue
        rows.append({"cells": cells, "id": cells[0]})
    return rows


def load_map():
    return parse_map(MAP_PATH.read_text(encoding="utf-8"))


def row_domain(row):
    match = re.match(r"^F-([A-Z]+)-", row["id"])
    return match.group(1) if match else None


def row_tests(row):
    """테스트 칸의 (테스트 ID, 이름) 목록. 빈 칸이면 None."""
    cells = row["cells"]
    if len(cells) < 4 or cells[3] in BLANK_CELLS:
        return None
    return PAIR_RE.findall(cells[3])


def scan_tests(test_dirs):
    """test_*.py의 테스트 함수와, 바로 위 주석에 적힌 ID를 모은다."""
    found = []
    for test_dir in test_dirs:
        for path in sorted((ROOT / test_dir).glob("test_*.py")):
            lines = path.read_text(encoding="utf-8").splitlines()
            for i, line in enumerate(lines):
                match = DEF_RE.match(line)
                if not match:
                    continue
                j = i - 1
                while j >= 0 and lines[j].lstrip().startswith("@"):
                    j -= 1
                comment = lines[j].strip() if j >= 0 and lines[j].lstrip().startswith("#") else ""
                found.append(
                    {"name": match.group(1), "path": str(path.relative_to(ROOT)), "ids": COMMENT_ID_RE.findall(comment)}
                )
    return found


def check_rows(rows, domains):
    """ID 형식 · 중복 · 기능과 테스트 ID의 번호 일치."""
    problems = []
    seen_features, seen_tests = {}, {}
    for row in rows:
        fid = row["id"]
        cells = row["cells"]
        if len(cells) != 5:
            problems.append(f"{fid}: 칸이 {len(cells)}개다(5개여야 한다)")
            continue
        match = FEATURE_RE.match(fid)
        if not match:
            problems.append(f"{fid}: 기능 ID 형식이 F-{{DOMAIN}}-{{NNN}}이 아니다")
            continue
        if match.group(1) not in domains:
            continue
        if fid in seen_features:
            problems.append(f"{fid}: 기능 ID가 두 번 나온다")
        seen_features[fid] = True
        tests = row_tests(row)
        if tests is None:
            continue
        if not tests:
            problems.append(f"{fid}: 테스트 칸이 `ID → 이름` 형식이 아니다")
        for tid, name in tests:
            t_match = TEST_RE.match(tid)
            if not t_match:
                problems.append(f"{tid}: 테스트 ID 형식이 T-{{DOMAIN}}-{{NNN}}-{{TYPE}}-{{NNN}}이 아니다")
                continue
            if (t_match.group(1), t_match.group(2)) != (match.group(1), match.group(2)):
                problems.append(f"{tid}: 앞의 DOMAIN · NNN이 기능 {fid}와 다르다")
            if tid in seen_tests:
                problems.append(f"{tid}: 테스트 ID가 두 번 나온다({seen_tests[tid]} · {name})")
            seen_tests[tid] = name
    return problems


def check_against_tests(rows, scanned, domains):
    """매핑의 테스트 이름이 코드에 있는지, 주석의 ID가 매핑과 같은지, 매핑에 없는 ID가 주석에 없는지."""
    problems = []
    mapped_ids = set()
    for row in rows:
        mapped_ids.add(row["id"])
        for tid, _ in row_tests(row) or []:
            mapped_ids.add(tid)
    by_name = {}
    for test in scanned:
        by_name.setdefault(test["name"], []).append(test)

    for row in rows:
        if row_domain(row) not in domains:
            continue
        for tid, name in row_tests(row) or []:
            entries = by_name.get(name)
            if not entries:
                problems.append(f"{tid}: 매핑의 테스트 {name}이(가) 테스트 파일에 없다")
                continue
            for entry in entries:
                for cid in entry["ids"]:
                    if cid.startswith("T-") and cid != tid:
                        problems.append(f"{entry['path']}::{name}: 주석의 {cid}이(가) 매핑의 {tid}와 다르다")
                    if cid.startswith("F-") and cid != row["id"]:
                        problems.append(f"{entry['path']}::{name}: 주석의 {cid}이(가) 매핑의 {row['id']}와 다르다")

    for test in scanned:
        for cid in test["ids"]:
            if cid not in mapped_ids:
                problems.append(f"{test['path']}::{test['name']}: 주석의 {cid}이(가) 매핑에 없다")
    return problems
