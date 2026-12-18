#!/usr/bin/env python3
# Copyright (c) 2026 The Newcoin developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Replace user-visible Bitcoin branding inside string literals only (never identifiers or #include lines)."""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
CPP_STRING = re.compile(r'"(?:[^"\\\n]|\\.)*"')
UI_STRING = re.compile(r"<string>(.*?)</string>", re.S)
TEXT_REPLACEMENTS = [("Bitcoin Core", "Newcoin"), ("Bitcoin", "Newcoin"), ("bitcoin:", "newcoin:"), ("BTC", "NWC")]
RC_REPLACEMENTS = TEXT_REPLACEMENTS + [("bitcoin", "newcoin")]


def replace_all(text, replacements):
    for old, new in replacements:
        text = text.replace(old, new)
    return text


def rebrand_cpp(source, replacements):
    out = []
    for line in source.splitlines(keepends=True):
        if line.lstrip().startswith("#include"):
            out.append(line)
        else:
            out.append(CPP_STRING.sub(lambda m: replace_all(m.group(0), replacements), line))
    return "".join(out)


def rebrand_ui(source):
    return UI_STRING.sub(lambda m: "<string>" + replace_all(m.group(1), TEXT_REPLACEMENTS) + "</string>", source)


def main():
    changed = 0
    files = [p for p in (ROOT / "src" / "qt").rglob("*") if p.suffix in (".cpp", ".h", ".ui") and "locale" not in p.parts]
    files += list((ROOT / "src" / "qt" / "res").glob("*.rc")) + list((ROOT / "src").glob("*.rc"))
    for path in files:
        source = path.read_text(encoding="utf-8")
        if path.suffix == ".ui":
            result = rebrand_ui(source)
        elif path.suffix == ".rc":
            result = rebrand_cpp(source, RC_REPLACEMENTS)
        else:
            result = rebrand_cpp(source, TEXT_REPLACEMENTS)
        if result != source:
            path.write_text(result, encoding="utf-8", newline="")
            changed += 1
    print(f"rebranded {changed} files")


if __name__ == "__main__":
    sys.exit(main())
