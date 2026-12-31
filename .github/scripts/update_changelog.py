#!/usr/bin/env python3
"""
Skrypt automatycznie aktualizujący plik CHANGELOG.md przy wydawaniu nowej wersji (GitHub Actions Release).
- Jeśli pod sekcją ## [Nieopublikowane] / ## [Unreleased] znajdują się wpisy, przenosi je do nowej sekcji ## [VERSION] — RRRR-MM-DD.
- Jeśli sekcja jest pusta, generuje wpisy automatycznie z historii commitów gita (Conventional Commits).
- Uaktualnia linki porównawcze na dole pliku (jeśli istnieją).
"""

import argparse
import os
import re
import subprocess
import sys
from datetime import datetime


def parse_args():
    parser = argparse.ArgumentParser(description="Aktualizuj CHANGELOG.md dla nowej wersji CompanyVerificator")
    parser.add_argument("--version", default=os.environ.get("VERSION"), help="Numer wersji (np. 0.2.0 lub 1.0.0)")
    parser.add_argument("--tag", default=os.environ.get("TAG"), help="Tag gita (np. v0.2.0)")
    parser.add_argument("--changelog", default="CHANGELOG.md", help="Ścieżka do pliku CHANGELOG.md")
    parser.add_argument(
        "--repo",
        default=os.environ.get("GITHUB_REPOSITORY", "cackoarek/CompanyVerificator"),
        help="Właściciel/repozytorium na GitHub (np. cackoarek/CompanyVerificator)",
    )
    parser.add_argument("--date", default=None, help="Data wydania (domyślnie dzisiejsza: YYYY-MM-DD)")
    return parser.parse_args()


def get_git_tags() -> list[str]:
    try:
        tags = subprocess.check_output(
            ["git", "tag", "--sort=-version:refname"], text=True, stderr=subprocess.DEVNULL
        ).splitlines()
        return [t.strip() for t in tags if t.strip()]
    except Exception:
        return []


def get_commits_between(prev_tag: str | None, target_ref: str) -> list[str]:
    cmd = ["git", "log"]
    if prev_tag:
        cmd.append(f"{prev_tag}..{target_ref}")
    else:
        cmd.extend(["-n", "30", "HEAD"])
    cmd.extend(["--pretty=format:%s", "--no-merges"])
    try:
        return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).splitlines()
    except Exception:
        return []


def categorize_commits(commits: list[str]) -> list[str]:
    features: list[str] = []
    fixes: list[str] = []
    refactors: list[str] = []
    docs: list[str] = []
    other: list[str] = []

    for c in commits:
        c = c.strip()
        if not c or c.startswith("chore(release):") or c.startswith("Merge "):
            continue

        if re.match(r"^feat(\([^)]+\))?:", c, re.IGNORECASE):
            desc = re.sub(r"^feat(\([^)]+\))?:\s*", "", c, flags=re.IGNORECASE)
            features.append(f"- {desc}")
        elif re.match(r"^fix(\([^)]+\))?:", c, re.IGNORECASE):
            desc = re.sub(r"^fix(\([^)]+\))?:\s*", "", c, flags=re.IGNORECASE)
            fixes.append(f"- {desc}")
        elif re.match(r"^refactor(\([^)]+\))?:", c, re.IGNORECASE) or re.match(
            r"^perf(\([^)]+\))?:", c, re.IGNORECASE
        ):
            desc = re.sub(r"^(refactor|perf)(\([^)]+\))?:\s*", "", c, flags=re.IGNORECASE)
            refactors.append(f"- {desc}")
        elif re.match(r"^docs(\([^)]+\))?:", c, re.IGNORECASE):
            desc = re.sub(r"^docs(\([^)]+\))?:\s*", "", c, flags=re.IGNORECASE)
            docs.append(f"- {desc}")
        else:
            other.append(f"- {c}")

    lines: list[str] = []
    if features:
        lines.append("### Dodano (Added)")
        lines.extend(features)
        lines.append("")
    if fixes:
        lines.append("### Naprawiono (Fixed)")
        lines.extend(fixes)
        lines.append("")
    if refactors:
        lines.append("### Zmieniono (Changed)")
        lines.extend(refactors)
        lines.append("")
    if docs:
        lines.append("### Dokumentacja (Docs)")
        lines.extend(docs)
        lines.append("")
    if other and not (features or fixes or refactors or docs):
        lines.append("### Inne zmiany")
        lines.extend(other)
        lines.append("")

    return lines


def update_changelog_content(
    content: str,
    version: str,
    tag: str,
    prev_tag: str | None,
    repo: str,
    release_date: str,
    commits: list[str] | None = None,
) -> str:
    if f"## [{version}]" in content:
        print(f"ℹ️ Wersja [{version}] jest już udokumentowana w CHANGELOG.md.")
        return content

    unreleased_match = re.search(r"^(## \[(?:Nieopublikowane|Unreleased)\][^\n]*)\n", content, flags=re.MULTILINE)
    if not unreleased_match:
        raise ValueError("Nie znaleziono sekcji '## [Nieopublikowane]' ani '## [Unreleased]' w CHANGELOG.md")

    header_label = "Nieopublikowane" if "Nieopublikowane" in unreleased_match.group(1) else "Unreleased"
    header = content[: unreleased_match.start()] + f"## [{header_label}]\n\n"
    rest = content[unreleased_match.end() :]

    next_ver_match = re.search(r"\n## \[", rest)
    if next_ver_match:
        unreleased_block = rest[: next_ver_match.start()].strip()
        remaining = rest[next_ver_match.start() :]
    else:
        unreleased_block = rest.strip()
        remaining = ""

    clean_unreleased = re.sub(r"^\s*---\s*|\s*---\s*$", "", unreleased_block).strip()
    has_unreleased_entries = bool(re.search(r"###|\s*-\s+", clean_unreleased))

    if has_unreleased_entries:
        new_version_body = clean_unreleased
    else:
        categorized_lines = categorize_commits(commits or [])
        new_version_body = "\n".join(categorized_lines).strip() if categorized_lines else f"- Aktualizacja wydania {tag}"

    new_section = f"## [{version}] — {release_date}\n\n{new_version_body}"
    assembled = f"{header}---\n\n{new_section}\n\n---{remaining}"

    # Aktualizacja linków porównawczych na dole, jeśli istnieją
    assembled = re.sub(
        r"\[(Nieopublikowane|Unreleased)\]:\s*https://github\.com/[^\s]+/compare/[^\s]+\.\.\.HEAD",
        f"[{header_label}]: https://github.com/{repo}/compare/{tag}...HEAD",
        assembled,
    )

    if prev_tag:
        version_link = f"[{version}]: https://github.com/{repo}/compare/{prev_tag}...{tag}"
    else:
        version_link = f"[{version}]: https://github.com/{repo}/releases/tag/{tag}"

    if f"[{version}]:" not in assembled:
        assembled = re.sub(
            rf"(\[{header_label}\]:[^\n]+\n)",
            f"\\1{version_link}\n",
            assembled,
            count=1,
        )

    return assembled


def main():
    args = parse_args()
    if not args.version:
        print("Błąd: Nie podano numeru wersji (--version lub zmienna VERSION).", file=sys.stderr)
        sys.exit(1)

    version = args.version.lstrip("v")
    tag = args.tag or f"v{version}"
    release_date = args.date or datetime.now().strftime("%Y-%m-%d")

    if not os.path.isfile(args.changelog):
        print(f"Błąd: Plik '{args.changelog}' nie istnieje.", file=sys.stderr)
        sys.exit(1)

    with open(args.changelog, encoding="utf-8") as f:
        content = f.read()

    tags = get_git_tags()
    prev_tag = next((t for t in tags if t != tag), None)
    commits = get_commits_between(prev_tag, tag)

    new_content = update_changelog_content(
        content=content,
        version=version,
        tag=tag,
        prev_tag=prev_tag,
        repo=args.repo,
        release_date=release_date,
        commits=commits,
    )

    if new_content != content:
        with open(args.changelog, "w", encoding="utf-8") as f:
            f.write(new_content)
        print(f"✅ Pomyślnie zaktualizowano {args.changelog} dla wersji {version} ({release_date}).")
    else:
        print(f"ℹ️ Brak zmian w {args.changelog}.")


if __name__ == "__main__":
    main()
