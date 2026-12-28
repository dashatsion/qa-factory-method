# QA Factory: reference skeleton

A release-driven, human-gated method for AI-assisted test coverage. An AI agent prepares the QA work after every
release; a person approves every change that reaches the test suite.

This repository holds the parts of the method that must live in code, not in a prompt.
The full description is in the method document: [QA Factory: a release-driven, human-gated method for AI-assisted test coverage](https://doi.org/10.5281/zenodo.25726939) (DOI 10.5281/zenodo.25726939).

## What is here

| Path | What it does | Method component |
|---|---|---|
| `flow/flow.py` | Step engine for the nine-step session. A step closes only when its output exists in files; steps 1, 3 and 9 cannot be skipped; approvals are stored as exact quotes; unverifiable drafts are held. | 3 |
| `checks/quote_check.py` | Every UI text an AI edit introduces must exist verbatim in the product source. | 4 |
| `checks/unique_match.py` | An edit is applied automatically only if its "before" text occurs exactly once. | 4 |
| `registry/route.py` | Routes changed files to feature scopes. A change that reaches no scope is returned with a reason. | 1 |
| `registry/registry.example.json` | Example scope registry. | 1 |
| `templates/coverage-plan.md` | Coverage plan with the role matrix, the Write / Update / Retire lists and the Parked table. | 2 |
| `templates/draft-case.md`, `templates/NEXT.md` | A local case draft and the end-of-session handoff. | 3 |

## What is not here

The scheduled job, the board cards, the PR risk classifier and the escaped-bug trace depend on your own tools
(CI, issue tracker, test management system, feature-flag service). The method document describes them so you can
build them on your stack.

## Try it

```sh
python3 -m unittest discover -s tests -t .

# one session on a scope called "invoices"
python3 flow/flow.py start   --scope invoices
python3 flow/flow.py done 1  --scope invoices --result "3 changes since the plan was verified"
python3 flow/flow.py skip 3  --scope invoices --reason "in a hurry"    # refused: step 3 can never be skipped
python3 flow/flow.py status  --scope invoices

# does the edit quote text that the product really shows?
python3 checks/quote_check.py before.txt after.txt path/to/app/source

# which features does this release touch?
git diff --name-only <last tag>..<new tag> | python3 registry/route.py registry/registry.example.json
```

Python 3.10 or newer, standard library only. `flow.py` uses `fcntl` and runs on Linux and macOS.

## How to adopt

1. Write a registry entry for one feature and build its coverage plan from the template.
2. Run the nine steps once with `flow.py`, keeping the three approvals.
3. Put `quote_check` and `unique_match` in front of anything that writes to your test management system.
4. Add the daily job and the cards when one feature works end to end.

## Author and licence

Method and reference implementation by Daria Tsion. Code under the MIT licence; see `LICENSE`.
If you use the method, please cite it:

> Tsion, D. (2026). *QA Factory: a release-driven, human-gated method for AI-assisted test coverage* (Version 1.0). Zenodo. https://doi.org/10.5281/zenodo.25726939
