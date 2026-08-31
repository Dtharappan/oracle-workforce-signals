#!/usr/bin/env python3
from __future__ import annotations

import json
import re
from pathlib import Path


def load_rules(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def matches(text: str, keywords: list[str]) -> bool:
    haystack = " " + re.sub(r"\s+", " ", text.lower()) + " "
    return any(keyword.lower() in haystack for keyword in keywords)


def classify(text: str, rules: dict) -> tuple[str, bool, bool, bool]:
    family = "Other"
    for candidate, keywords in rules["families"].items():
        if matches(text, keywords):
            family = candidate
            break
    flags = rules["flags"]
    return family, matches(text, flags["ai_ml"]), matches(text, flags["cloud"]), matches(text, flags["engineering"])


def classify_business_unit(title: str, rules: dict) -> str:
    """Conservative product-area tag using explicit title wording only."""
    normalized = " " + re.sub(r"\s+", " ", title.lower()) + " "
    for unit, keywords in rules.get("business_units", {}).items():
        for keyword in keywords:
            if keyword.lower() == "oci":
                if re.search(r"(?<![a-z])oci(?![a-z])", normalized):
                    return unit
            elif keyword.lower() in normalized:
                return unit
    return "Other / Unclear"
