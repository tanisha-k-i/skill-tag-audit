# Skill tag audit

I checked whether the skill tags on 50 job descriptions are trustworthy enough to match students to roles. `labels.csv` has one row per JD (right, wrong and missing tags), `tag_details.csv` has one row per tag with a verdict, and `audit.py` regenerates both.

## The check

The description is the only ground truth. I read it sentence by sentence and treated a named skill as:

- **required** when the sentence asks for it ("knows", "comfortable with", "you will use", "Required:", "must");
- **nice to have** when it is hedged ("a plus", "Nice to have:", "Bonus if").

Title and task sentences are ignored, so "Machine Learning Intern" in the intro does not become a requirement.

A model tag is **correct** if, after normalising case and synonyms, it is a skill the JD asks for (required or nice to have). It is **wrong** if it is not in the skill list, or is in the list but not asked for in that JD. A required skill with no tag is **missed**. A missing nice-to-have is recorded but not counted against recall, since it should not hide a role.

Synonyms are normalised on the tag side only: Excel -> Microsoft Excel, Node -> Node.js, JS -> JavaScript, Postgres -> PostgreSQL, ML -> Machine Learning, API -> REST APIs, Financial Modeling -> Financial Modelling, Social Media -> Social Media Marketing, PowerBI -> Power BI. The descriptions already use the list's exact names.

## Numbers (all 50 JDs)

| | count |
|---|---|
| model tags | 200 |
| correct | 172 (86.0%) |
| wrong | 28 (14.0%) |
| - not in skill list | 16 |
| - in list, not asked | 12 |
| required skills named | 177 |
| covered by a tag | 152 (85.9%) |
| missed | 25 |
| nice-to-have skills | 50 (20 covered) |

14 of 50 JDs are clean; 36 have at least one wrong or missing tag. Synonym normalisation alone rescues 18 correct tags, and precision on exact strings would be 77%.

## Where it fails

1. **Out-of-list soft skills (16).** The model reaches for words outside the controlled list: Leadership (7), Teamwork (3), Problem Solving (3), Communication (2), Time Management (1). Examples: JD003 (Leadership), JD023 (Communication), JD008 (Time Management). They can never match a role's skill filter, so they are just noise.

2. **In-list but irrelevant (12).** A real skill from the list, pulled in from the wrong context: JD005 tags Machine Learning on a marketing JD, JD007 tags Kubernetes on a finance JD, JD018 tags Blockchain on an ML JD, JD044 tags SAP on a content-writing JD. SAP (4), Kubernetes (3), Blockchain (3) and Machine Learning (2) account for all 12. These are the dangerous ones: they look valid and send students to roles they cannot do.

3. **Missed requirements (25 across 20 JDs).** Required skills simply not tagged: JD010 tagged only Recruiting and missed HR Operations and Interviewing; JD043 missed PostgreSQL and REST APIs; JD049 missed Customer Support and Microsoft Excel. The most-missed skills are Machine Learning, Microsoft Excel, PostgreSQL and Figma (2 each). This hides roles students could do.

## The fix I would make first

**Constrain tagging to the skill list and require evidence from the JD text.** The tagger outputs `(skill, evidence sentence)` pairs, only for skills in the list. A deterministic gate then drops any tag without a matching mention and flags required mentions that have no tag, so a human only reviews the flagged ones.

I would start here because it addresses all three patterns at once (no out-of-list tags, no context bleed, fewer misses) without retraining the model, and every decision stays auditable.

To check it worked: rerun this audit on the same 50 JDs (expect 0 out-of-list tags and precision and required recall >= 95%), then repeat on 50 held-out JDs labelled by hand, since on this set the gate and the ground truth read the same text. Track precision, required recall and the number of JDs needing review, before and after.
