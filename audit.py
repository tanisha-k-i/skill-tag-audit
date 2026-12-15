#!/usr/bin/env python3
"""Audit the model's skill tags against the job descriptions.

The description text is the ground truth. A sentence that names a skill is
treated as:
  - optional, if it says "a plus", "nice to have" or "bonus if"
  - required, otherwise

A model tag is correct if it maps (after synonym mapping) to a skill the
description asks for. Nice-to-have tags count as correct but are reported
separately. A required skill with no tag is a miss.

Usage:  python3 audit.py
Writes: labels.csv, tag_details.csv  (and prints a summary)
"""

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

# Tags the model may use for a skill that is already in the list.
# Only used on the tag side: descriptions use the list's exact names.
SYNONYMS = {
    "node": "Node.js",
    "nodejs": "Node.js",
    "node js": "Node.js",
    "excel": "Microsoft Excel",
    "js": "JavaScript",
    "postgres": "PostgreSQL",
    "ml": "Machine Learning",
    "api": "REST APIs",
    "apis": "REST APIs",
    "financial modeling": "Financial Modelling",
    "social media": "Social Media Marketing",
    "powerbi": "Power BI",
}

OPTIONAL_CUES = ("a plus", "nice to have", "bonus if")
REQUIRED_CUES = ("knows", "comfortable with", "use", "required", "must")


def word_pattern(surface):
    """Whole-token match that also works for C++, Node.js and R."""
    return re.compile(
        r"(?<![A-Za-z0-9+#])" + re.escape(surface) + r"(?![A-Za-z0-9+#])",
        re.IGNORECASE,
    )


def build_text_patterns(skills):
    # Longest first so "REST APIs" wins over "APIs" and "Microsoft Excel"
    # wins over "Excel".
    return [(s, word_pattern(s)) for s in sorted(skills, key=len, reverse=True)]


def build_tag_lookup(skills):
    lookup = {s.lower(): s for s in skills}
    lookup.update({alias.lower(): skill for alias, skill in SYNONYMS.items()})
    return lookup


def skills_in(sentence, patterns):
    hits, taken = [], []
    for skill, rx in patterns:
        for match in rx.finditer(sentence):
            start, end = match.span()
            if any(start < used_end and used_start < end for used_start, used_end in taken):
                continue
            taken.append((start, end))
            hits.append(skill)
    return hits


def expected_from_description(description, patterns):
    required, optional = set(), set()
    for sentence in re.split(r"(?<=[.!?])\s+", description):
        found = skills_in(sentence, patterns)
        if not found:
            continue
        # Only sentences that explicitly ask for something count. This keeps
        # the job title in the intro sentence ("... as a Machine Learning
        # Intern ...") from being read as a requirement.
        low = sentence.lower()
        if any(cue in low for cue in OPTIONAL_CUES):
            optional.update(found)
        elif any(cue in low for cue in REQUIRED_CUES):
            required.update(found)
    optional -= required  # a skill asked for as required is required
    return required, optional


def normalize_tag(tag, lookup):
    return lookup.get(re.sub(r"\s+", " ", tag.strip().lower()))


def judge(tags, required, optional, lookup):
    details, seen = [], set()
    for raw in tags:
        canonical = normalize_tag(raw, lookup)
        if canonical is None:
            verdict, reason = "wrong", "not in skill list"
        elif canonical in seen:
            verdict, reason = "wrong", "duplicate tag"
        elif canonical in required:
            verdict, reason = "correct", "required skill"
        elif canonical in optional:
            verdict, reason = "correct", "nice-to-have skill"
        else:
            verdict, reason = "wrong", "not asked for in description"
        if canonical:
            seen.add(canonical)
        details.append(
            {
                "raw": raw.strip(),
                "canonical": canonical or "",
                "verdict": verdict,
                "reason": reason,
            }
        )
    return details


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def join(values):
    return "; ".join(values)


def main():
    skills = [row["skill"].strip() for row in read_csv(DATA / "skill-list.csv")]
    jobs = read_csv(DATA / "job-descriptions-tagged.csv")
    text_patterns = build_text_patterns(skills)
    tag_lookup = build_tag_lookup(skills)

    label_rows, detail_rows = [], []
    stats = {
        "tags": 0,
        "correct": 0,
        "wrong": 0,
        "out_of_list": 0,
        "not_asked": 0,
        "duplicate": 0,
        "synonym_rescued": 0,
        "required": 0,
        "required_covered": 0,
        "required_missed": 0,
        "optional": 0,
        "optional_covered": 0,
        "jds_with_error": 0,
    }

    for job in jobs:
        jd_id = job["jd_id"]
        required, optional = expected_from_description(job["description"], text_patterns)
        tags = [t for t in job["model_tags"].split(";") if t.strip()]
        details = judge(tags, required, optional, tag_lookup)

        correct = [d for d in details if d["verdict"] == "correct"]
        wrong = [d for d in details if d["verdict"] == "wrong"]
        tagged = {d["canonical"] for d in correct}
        missing_required = sorted(required - tagged)
        missing_optional = sorted(optional - tagged)

        for d in details:
            d["jd_id"] = jd_id
            if d["verdict"] == "correct" and d["raw"].lower() != d["canonical"].lower():
                stats["synonym_rescued"] += 1
        detail_rows.extend(details)

        label_rows.append(
            {
                "jd_id": jd_id,
                "title": job["title"],
                "correct_tags": join(sorted({d["canonical"] for d in correct})),
                "wrong_tags": join(d["raw"] for d in wrong),
                "missing_required": join(missing_required),
                "missing_nice_to_have": join(missing_optional),
            }
        )

        stats["tags"] += len(details)
        stats["correct"] += len(correct)
        stats["wrong"] += len(wrong)
        stats["out_of_list"] += sum(1 for d in wrong if d["reason"] == "not in skill list")
        stats["not_asked"] += sum(1 for d in wrong if d["reason"] == "not asked for in description")
        stats["duplicate"] += sum(1 for d in wrong if d["reason"] == "duplicate tag")
        stats["required"] += len(required)
        stats["required_covered"] += len(required) - len(missing_required)
        stats["required_missed"] += len(missing_required)
        stats["optional"] += len(optional)
        stats["optional_covered"] += len(optional) - len(missing_optional)
        if wrong or missing_required:
            stats["jds_with_error"] += 1

    write_csv(
        ROOT / "labels.csv",
        label_rows,
        ["jd_id", "title", "correct_tags", "wrong_tags", "missing_required", "missing_nice_to_have"],
    )
    write_csv(
        ROOT / "tag_details.csv",
        detail_rows,
        ["jd_id", "raw", "canonical", "verdict", "reason"],
    )

    precision = stats["correct"] / stats["tags"]
    recall = stats["required_covered"] / stats["required"]

    print(f"Job descriptions audited : {len(jobs)}")
    print(f"Model tags               : {stats['tags']}")
    print(f"  correct                : {stats['correct']}")
    print(f"  wrong                  : {stats['wrong']}")
    print(f"    not in skill list    : {stats['out_of_list']}")
    print(f"    in list, not asked   : {stats['not_asked']}")
    print(f"    duplicate            : {stats['duplicate']}")
    print(f"Tag precision            : {precision:.1%}  ({stats['correct']}/{stats['tags']})")
    print(f"Required skills named    : {stats['required']}")
    print(f"  covered by a tag       : {stats['required_covered']}")
    print(f"  missed                 : {stats['required_missed']}")
    print(f"Required recall          : {recall:.1%}  ({stats['required_covered']}/{stats['required']})")
    print(f"Nice-to-have skills      : {stats['optional']}  (covered: {stats['optional_covered']})")
    print(f"Tags saved by synonyms   : {stats['synonym_rescued']}")
    print(f"JDs with >=1 wrong/miss  : {stats['jds_with_error']}/{len(jobs)}")


if __name__ == "__main__":
    main()
