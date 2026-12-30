import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN_DIRS = ("app", "migrations", "scripts", "tests")

PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    re.compile(
        r"(?<![A-Za-z0-9_])(client_secret|api_key|password|signing_key)\s*=\s*[\"'][A-Za-z0-9_\-/+=]{16,}[\"']",
        re.IGNORECASE,
    ),
]


def scan(root: Path) -> list[str]:
    findings: list[str] = []
    for directory in SCAN_DIRS:
        base = root / directory
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.suffix not in {".py", ".ini", ".toml", ".mako"} or "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for line_no, line in enumerate(text.splitlines(), start=1):
                for pattern in PATTERNS:
                    if pattern.search(line):
                        findings.append(f"{path.relative_to(root).as_posix()}:{line_no}: potential secret")
                        break
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Scan AssistOne source for committed secrets.")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    findings = scan(args.root)
    for finding in findings:
        print(f"VIOLATION: {finding}", file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
