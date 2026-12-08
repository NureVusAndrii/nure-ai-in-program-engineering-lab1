"""ЛР3, кроки 4–5: контрольні запити й матриця T0/T1 × R0/M1–M3.

Для кожної пари (код, тести) у тимчасову теку експортується app/ з коміту коду
і tests/ з коміту набору тестів (git archive), далі запускається pytest.
Кожен тест і так має власну SQLite-базу в tmp_path (tests/conftest.py).

Запуск з кореня репозиторію:
    python scripts/lr3_matrix.py control   # крок 4: контрольний запит для кожної M
    python scripts/lr3_matrix.py matrix    # крок 5: прогони й reports/lr3/matrix.csv
    python scripts/lr3_matrix.py timing    # §6: час повного прогону T0/T1 на R0
"""

import csv
import io
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "lr3"
CODE = {"R0": "lab02-implemented", "M1": "exp/m1", "M2": "exp/m2", "M3": "exp/m3"}
TESTS = {"T0": "lab02-implemented", "T1": "lab03-t1"}


def sha(ref: str) -> str:
    return subprocess.check_output(
        ["git", "rev-parse", "--short", f"{ref}^{{commit}}"], cwd=ROOT, text=True
    ).strip()


def export(ref: str, path: str, dest: Path) -> None:
    data = subprocess.check_output(["git", "archive", ref, path], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(dest, filter="data")


CONTROL = r'''
import tempfile, os
from fastapi.testclient import TestClient
from app.main import create_app
c = TestClient(create_app(os.path.join(tempfile.mkdtemp(), "ctl.db")), raise_server_exceptions=False)
def show(label, r):
    print(f"{label}: HTTP {r.status_code} {r.text[:160]}")
# M1: CLOSED -> OPEN
i = c.post("/issues", json={"title": "Login fails"}).json()["id"]
c.patch(f"/issues/{i}/status", json={"status": "CLOSED"})
show("M1 PATCH status OPEN", c.patch(f"/issues/{i}/status", json={"status": "OPEN"}))
print("M1 GET status:", c.get(f"/issues/{i}").json()["status"])
# M2: priority high + unknown assignee 999
i = c.post("/issues", json={"title": "Export", "priority": "medium"}).json()["id"]
c.patch(f"/issues/{i}", json={"assignee_id": 1})
show("M2 PATCH", c.patch(f"/issues/{i}", json={"priority": "high", "assignee_id": 999}))
g = c.get(f"/issues/{i}").json()
print("M2 GET priority/assignee:", g["priority"], g["assignee_id"])
# M3: title with apostrophe
for t in ("Save button", "O'Brien"):
    r = c.post("/issues", json={"title": t})
    show(f"M3 POST {t!r}", r)
    if r.status_code == 201:
        print("M3 GET title:", repr(c.get(f"/issues/{r.json()['id']}").json()["title"]))
'''


def control() -> None:
    lines = []
    for name, ref in CODE.items():
        with tempfile.TemporaryDirectory() as d:
            export(ref, "app", Path(d))
            res = subprocess.run(
                [sys.executable, "-c", CONTROL], cwd=d, capture_output=True, text=True
            )
        lines.append(f"## {name} ({ref} = {sha(ref)})\n{res.stdout}")
    text = "\n".join(lines)
    (OUT / "control-requests.txt").write_text(text, encoding="utf-8")
    print(text)


def run(code: str, tests: str) -> dict:
    with tempfile.TemporaryDirectory() as d:
        export(CODE[code], "app", Path(d))
        export(TESTS[tests], "tests", Path(d))
        junit = Path(d) / "junit.xml"
        res = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:warnings",
             "--tb=line", f"--junitxml={junit}"],
            cwd=d, capture_output=True, text=True,
        )
        failed = []
        for case in ET.parse(junit).getroot().iter("testcase"):
            bad = case.find("failure")
            if bad is None:
                bad = case.find("error")
            if bad is not None:
                msg = (bad.get("message") or "").splitlines()[0][:150]
                cls = (case.get("classname") or "").split(".")[-1]
                failed.append(f"{cls}::{case.get('name')} | {msg}")
    log = OUT / "runs" / f"{code}-{tests}.txt"
    log.parent.mkdir(parents=True, exist_ok=True)
    head = f"code {code} = {CODE[code]} ({sha(CODE[code])}); tests {tests} = {TESTS[tests]} ({sha(TESTS[tests])})\n"
    log.write_text(head + res.stdout, encoding="utf-8")
    summary = res.stdout.strip().splitlines()[-1]
    return {"code": code, "code_sha": sha(CODE[code]), "tests": tests,
            "tests_sha": sha(TESTS[tests]), "summary": summary,
            "detected": "так" if failed else "ні", "failed": " ; ".join(failed)}


def matrix() -> None:
    rows = [run(c, t) for c in CODE for t in TESTS]
    with open(OUT / "matrix.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r["code"], r["tests"], r["summary"], "| detected:", r["detected"])
        for item in filter(None, r["failed"].split(" ; ")):
            print("   ", item)


def timing(repeats: int = 5) -> None:
    """Час повного прогону T0 і T1 на R0 в однакових умовах (медіана з 5)."""
    import statistics
    import time

    lines = []
    for tests in TESTS:
        with tempfile.TemporaryDirectory() as d:
            export(CODE["R0"], "app", Path(d))
            export(TESTS[tests], "tests", Path(d))
            walls = []
            for _ in range(repeats):
                t = time.perf_counter()
                subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                               cwd=d, capture_output=True, check=True)
                walls.append(time.perf_counter() - t)
        lines.append(f"{tests} on R0: median {statistics.median(walls):.2f} s, "
                     f"runs {', '.join(f'{w:.2f}' for w in walls)}")
    (OUT / "timing.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    {"control": control, "matrix": matrix, "timing": timing}[sys.argv[1]]()
