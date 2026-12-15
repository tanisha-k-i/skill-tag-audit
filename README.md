# Skill tag audit

Auditing a model's skill tags on 50 job descriptions against the skill list they are
supposed to come from. The check is defined in [`writeup.md`](writeup.md).

## Files

| file | what it is |
|---|---|
| `data/job-descriptions-tagged.csv` | the 50 JDs and the model's tags |
| `data/skill-list.csv` | the 54 allowed skills |
| `audit.py` | reads the JDs, builds the ground truth, judges every tag |
| `labels.csv` | per JD: correct tags, wrong tags, missing required, missing nice-to-have |
| `tag_details.csv` | per tag: raw tag, canonical skill, verdict, reason |
| `writeup.md` | the one-page write-up: check, numbers, failure patterns, fix |

## Run it

No dependencies, Python 3.8+:

```bash
python3 audit.py
```

It rewrites `labels.csv` and `tag_details.csv` and prints the summary.

## Result

Tag precision **86.0%** (172/200) and required-skill recall **85.9%** (152/177).
Full breakdown in `writeup.md`.

## Publishing

The repo is already initialised and committed. To put it online:

```bash
# create an empty public repo on GitHub, then:
git remote add origin https://github.com/<your-username>/skill-tag-audit.git
git push -u origin main
```

Submit that repo link (make sure it is public or "anyone with the link").

## Tools used

An AI assistant drafted the parsing code and the first version of the write-up. The
check design, the ground-truth review and every number were verified against the data
in this repo.
