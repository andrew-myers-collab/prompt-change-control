# prompt-change-control

[![ci](https://github.com/andrew-myers-collab/prompt-change-control/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/prompt-change-control/actions/workflows/ci.yml)

Prompts and AI skills change the behavior of a system as much as code does, but they often go live with no record of what changed, who approved it, or what test evidence exists. `pcc` keeps a register of controlled prompts and skills, fixes each released version by a content hash, shows diffs, and runs a release gate. The gate checks the required approver roles and the test evidence for that exact content. Python 3, standard library only.

## Quick start

```
python demo.py                                   # one-command demo
python -m pcc sample-data --out sample_data      # write synthetic samples
python -m pcc lint --register sample_data/register.csv
python -m pcc gate PRM-004 --register sample_data/register.csv --today 2026-12-01
python -m pcc diff sample_data/history/PRM-002_B.md sample_data/prompts/refund_reply.md
python -m pcc hash sample_data/prompts/order_status.md
python -m unittest discover -s tests -t .        # tests
```

Commands: `hash PATH`, `status`, `lint`, `gate ITEM_ID [--today YYYY-MM-DD]`, `diff OLD NEW [--context 3]`, `sample-data --out DIR`.
Common options: `--register FILE` (default `register.csv`), `--approvals FILE`, `--evidence FILE` (both default to `approvals.csv` and `evidence.csv` in the register folder), `--policy FILE` (default built in), `--root DIR` (item paths are relative to it; default the register folder), `--format text|json|md`.
Exit codes: `lint` 0 no ERROR, 1 ERROR, 2 bad input file. `gate` 0 READY, 1 BLOCKED, 2 unknown item or bad input. `diff` 0 same, 1 different, 2 path missing. `hash` 2 path missing.

## Sample output

Output of `python demo.py`:

```
Register: 6 items  (CURRENT 5, CHANGED 1, MISSING 0)
PRM-002 rev B  PC004 ERROR  content changed after release (sha256:ebc80eb2933a..  register sha256:e6993d2536cc..)
PRM-003 rev C  PC010 ERROR  missing approval for role "security"
PRM-003 rev C  PC023 WARN  evidence report "reports/PRM-003_C.txt" does not exist
PRM-099 rev A  PC011 WARN  approval record matches no register row or current content
SKL-001 rev A  PC012 ERROR  role "quality": latest decision is reject (2026-11-20)
SKL-001 rev A  PC021 ERROR  evidence score 0.82 is below 0.90
SKL-002 rev A  PC005 WARN  SKILL.md is missing or has no front matter with name and description
SKL-002 rev A  PC013 WARN  approver "Reviewer A" gives the latest approval for roles owner, quality
SKL-002 rev A  PC014 ERROR  approval for role "quality" by Reviewer A is dated 2026-09-12, after release 2026-09-10
lint: 5 ERROR, 4 WARN
gate PRM-004: READY  (sha256:5bc29e8a68a6c2a8d0c1188c88e2c9ce02e90886551ae88b51e971d033ca4fb2)
gate SKL-001: BLOCKED
  PC012 role "quality": latest decision is reject (2026-11-20)
  PC021 evidence score 0.82 is below 0.90
diff history/PRM-002_B.md prompts/refund_reply.md: 2 lines changed
```

## File formats

Register (`register.csv`), one row per item, same design as the doc-control-linter register:

```
item_id,title,kind,path,revision,status,risk,content_sha256,released_on,owner_role
PRM-001,Demo order status reply,prompt,prompts/order_status.md,B,released,medium,<64 hex>,2026-05-04,Support Lead
SKL-001,Demo returns helper,skill,skills/returns-helper,A,in-review,high,,,Product Owner
```

- `kind`: `prompt` (a file) or `skill` (a folder). `status`: `draft`, `in-review`, `released`, `obsolete`. `risk`: `high`, `medium`, `low`.
- `revision`: one or two capital letters, or one to three digits. `content_sha256`: 64 hex characters, blank for a draft. `released_on`: `YYYY-MM-DD`, blank unless released.

Approvals (`approvals.csv`): `item_id,revision,content_sha256,role,approver,date,decision`. `decision` is `approve` or `reject`. Approver values are labels such as `Reviewer A`.

Evidence (`evidence.csv`): `item_id,revision,content_sha256,test_suite,result,score,run_date,report_path`. `result` is `pass` or `fail`. `score` is 0 to 1, or blank.

Policy (`policy.json`, built-in default shown). A policy file is merged over the default:

```json
{"required_roles":{"high":["owner","quality","security"],"medium":["owner","quality"],"low":["owner"]},
 "evidence_required":{"high":true,"medium":true,"low":false},"min_score":0.9,"separation_of_duties":true}
```

## How the hash works

- File: read the bytes, replace `\r\n` with `\n`, take the SHA-256 (FIPS 180-4) hex digest.
- Folder: list all files recursively. Skip any path part that starts with a dot and any `__pycache__` folder. Sort by relative POSIX path. Build one line `<relpath>\0<file hash>\n` per file. Hash the UTF-8 bytes of all lines.
- Why CRLF is changed: git on Windows can change LF to CRLF at checkout. Without the change, the same content would have a different hash on Windows and on Linux. A rename or a new file changes a folder hash.

## Release gate

`pcc gate ITEM_ID` hashes the item content now and uses only approvals and evidence rows that carry that exact hash. For one role, the approval row with the latest date counts. A tie goes to the later row. The gate blocks when:

- the item is `obsolete` (PC031) or the path is missing (PC002);
- a required role has no approval (PC010) or its latest decision is `reject` (PC012);
- evidence is required and none exists for this hash (PC020), or the latest result is `fail` or the score is below `min_score` (PC021);
- `separation_of_duties` is true and one approver gives the latest approval for two or more roles (PC013).

When READY, the gate prints the checked hash and a suggested register row with `status=released`. It never writes the register.

## Checks

| ID | Severity | Meaning |
|---|---|---|
| PC001 | ERROR | Duplicate `item_id` |
| PC002 | ERROR | Path does not exist |
| PC003 | ERROR | A field value is not allowed (kind, status, risk, revision, date, hash format) |
| PC004 | ERROR | Released item, and the current hash differs from the register hash |
| PC005 | WARN | Skill folder has no `SKILL.md`, or no front matter with `name` and `description` |
| PC006 | ERROR | Empty skill folder |
| PC007 | ERROR | Released item with blank `content_sha256` or `released_on` |
| PC010 | ERROR | Released item: missing approval for a required role |
| PC011 | WARN | Approval or evidence row matches no register row and no current content |
| PC012 | ERROR | Latest decision for a required role is `reject` |
| PC013 | WARN | One approver holds the latest approval for two or more roles (a blocker in the gate) |
| PC014 | ERROR | Counted approval is dated after `released_on` |
| PC020 | ERROR | Released item: evidence required and none for this hash |
| PC021 | ERROR | Latest evidence failed, or the score is below `min_score` |
| PC022 | WARN | Counted evidence is dated after `released_on` |
| PC023 | WARN | `report_path` is set and the file does not exist |
| PC030 | WARN | Two items have the same current hash |
| PC031 | gate only | Item is obsolete |

PC010, PC013, PC014, PC020, PC022, and PC023 use the register hash of a `released` item. `lint` also reports PC012 and PC021 for `in-review` items, using the current hash. The spec lists these two IDs among the planted sample findings, which are all in the lint output. A missing approval on an item in review is normal, so `lint` does not report PC010 or PC020 for it. Use `gate` for that.

## Relation to doc-control-linter

The register uses the same design as the doc-control-linter register: one row per item, with a revision and a status. This tool adds a content hash, approvals, and test evidence.

## Design notes

- Standard library only. One module per concern: `hashing`, `register`, `policy`, `checks`, `gate`, `diff`, `report`, `sampledata`, `cli`.
- `checks.release_problems` is the single rule set. `lint` and `gate` both call it, so they cannot disagree.
- Output is sorted by `item_id`, then finding ID, so the output is stable in CI.
- The tool reads files only. The one write path is `sample-data --out`.
- The sample data is deterministic. The generator computes the hashes and then plants the findings.

## Limits

No e-signature and no login. Anyone can edit the CSV files, so the record is only as good as the repository control around it. The tool does not run tests (evidence comes from another tool), read evidence result files, use git, store snapshots of released content, keep a hash-chained approval log, track change reasons or tickets, check review due dates, notify anyone, or deploy prompts. The tool never runs a prompt against a model.

All data is synthetic. The tool checks records; it does not make a change control process compliant.

## References

- ISO 13485:2016 (confirmed in the 2025 systematic review), clauses 4.2.4 and 7.3.9: context for review and approval before release.
- ISO/IEC 42001:2023, AI management systems: context for control of AI system changes. The tool meets no clause.
- FIPS 180-4, Secure Hash Standard (August 2015): SHA-256.
- Agent Skills open format (agentskills.io, December 2025): `SKILL.md` with `name` and `description` front matter (check PC005).

## License

MIT. See `LICENSE`.
