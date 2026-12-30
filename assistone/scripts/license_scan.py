import argparse
import importlib.metadata
import json
import re
import sys
from pathlib import Path

ALLOWED_LICENSES = frozenset(
    {
        "MIT",
        "BSD-2-Clause",
        "BSD-3-Clause",
        "Apache-2.0",
        "ISC",
        "PSF-2.0",
        "Python-2.0",
        "0BSD",
        "CC0-1.0",
        "Unlicense",
        "LGPL-2.1-or-later WITH psycopg2-exception",
    }
)

LICENSE_ALIASES = {
    "MIT License": "MIT",
    "BSD License": "BSD-3-Clause",
    "Apache 2.0": "Apache-2.0",
    "Apache Software License": "Apache-2.0",
    "LGPL with exceptions": "LGPL-2.1-or-later WITH psycopg2-exception",
}

ROOT = Path(__file__).resolve().parent.parent


def direct_requirements(path: Path) -> list[str]:
    names: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cleaned = line.split("#", 1)[0].strip()
        if cleaned:
            names.append(cleaned.split("==", 1)[0].split("[", 1)[0].strip())
    return names


def distribution_license(distribution: importlib.metadata.Distribution) -> str | None:
    metadata = distribution.metadata
    expression = metadata.get("License-Expression")
    if expression:
        return expression.strip()
    declared = metadata.get("License")
    if declared and declared.strip() not in {"UNKNOWN", "UNLICENSED", ""}:
        return declared.strip()
    for classifier in metadata.get_all("Classifier") or []:
        if classifier.startswith("License :: OSI Approved :: "):
            return classifier.rsplit(" :: ", 1)[-1].strip()
    return None


def normalize_licenses(declared: str | None) -> list[str]:
    if not declared:
        return []
    parts = re.split(r"\s+(?:OR|AND)\s+", declared.strip())
    return [LICENSE_ALIASES.get(part.strip(), part.strip()) for part in parts]


def scan() -> tuple[list[dict[str, str | None]], list[str]]:
    rows: list[dict[str, str | None]] = []
    violations: list[str] = []
    for name in direct_requirements(ROOT / "requirements.txt"):
        try:
            dist = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            rows.append({"package": name, "version": None, "license": None, "status": "NOT_INSTALLED"})
            violations.append(f"{name}: package not installed in the active environment")
            continue
        declared = distribution_license(dist)
        normalized = normalize_licenses(declared)
        approved = bool(normalized) and all(part in ALLOWED_LICENSES for part in normalized)
        status = "ALLOWED" if approved else "UNAPPROVED"
        rows.append(
            {
                "package": name,
                "version": dist.version,
                "license": declared,
                "spdx": " OR ".join(normalized) if normalized else None,
                "status": status,
            }
        )
        if not approved:
            violations.append(f"{name} {dist.version}: license={declared!r} requires review")
    return rows, violations


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify direct AssistOne dependency licenses.")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    args = parser.parse_args()
    rows, violations = scan()
    if args.json:
        print(json.dumps({"dependencies": rows, "violations": violations}, indent=2))
    else:
        for row in rows:
            print(f"{row['status']:12} {row['package']} {row['version'] or '-'} :: {row['license'] or 'UNKNOWN'}")
        for violation in violations:
            print(f"VIOLATION: {violation}", file=sys.stderr)
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
