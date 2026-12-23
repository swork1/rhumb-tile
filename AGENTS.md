# Rhumb Tile

A vector tile format, with a reader and writer in [Blood](https://blood-lang.org/). There is only a plan so far. Do not start on the format or any code until the maintainer says so.

## Route

Read only what the task needs.

- **What we are building, and when to stop:** [PLAN.md](PLAN.md). Read it before proposing any design.
- **Writing Blood:** the [Blood skill](https://github.com/anomalyco/blood/blob/v0.0.19/skills/blood/SKILL.md), [style guide](https://github.com/anomalyco/blood/blob/v0.0.19/docs/blood-style.md), and [compiler errors and fixes](https://github.com/anomalyco/blood/blob/v0.0.19/skills/blood/references/traps.md). Offline: `blood guide`.
- **Commands:** `scripts/setup-blood.sh` installs the compiler as `.cache/bin/blood`. `scripts/check.sh` runs every check.
- **Finding code:** `blood map` and `blood show`. Do not write file or function lists into docs.
- **Merging:** [pull-requests.yml](.github/workflows/pull-requests.yml).

## Pins

`scripts/pins.sh` holds the exact versions and hashes. Change them only there, in their own pull request.

- **Compiler:** Blood 0.0.19. It needs Linux or WSL2 on x86-64, and glibc 2.27+. Browser builds also need `wasm-ld`.

## Size and shape

`scripts/guardrails.sh` enforces these. There is no exceptions list: split the code instead of raising a limit.

| What | Warns above | Fails above |
| --- | --- | --- |
| Source file | 500 lines | 800 lines |
| Test file | 1,000 lines | 1,500 lines |
| Non-test `.blood` files in one folder | 15 | 25 |
| `AGENTS.md` | | 8 KiB |
| Any file | | 256 KiB |

- One concept per file, named for it. No `util`, `helpers`, `common`, `misc`, or `shared`.
- Three files that share a prefix (`clip_*.blood`) move into a folder (`clip/`).
- Before adding to a file that already warns, split out the part you are changing, in its own pull request.
- Split functions longer than about 60 lines.
- Tests go beside the code, in `<name>_tests.blood`.
- When a folder has traps of its own, give it a short `AGENTS.md`.

## Rules

- **The spec leads.** A change to the bytes changes the spec, the sample files, and the format version in the same pull request.
- **Never trust a file.** A reader checks every length and offset before using it. Bad input returns an error; it never crashes, hangs, or reads past the end.
- **No speed claim without a measurement** that anyone can repeat, against the formats named in `PLAN.md`.
- Measure before optimizing, and keep only changes that measure faster.
- Read other formats' public specs freely, but do not copy or translate their code. If our work closely follows someone else's, credit it in `THIRD-PARTY-NOTICES.md` in the same pull request.
- Keep one way to do each thing. When you replace something, delete the old version in the same pull request.
- Keep changes small, and keep `main` working.
- Ask before adding dependencies, vendored code, or test data.
- Keep downloads, toolchains, and map data in `.cache/`, which git ignores.

## Blood notes

- Linking needs LLVM's `lld`. GNU `ld` fails with "TLS definition mismatches non-TLS reference". The setup script handles this.
- In `f(p, g(mut p))`, `f` can receive `p` after `g` changes it. Copy `p` first.

## Before you finish

1. Run `scripts/check.sh`: the guardrails, then `blood check`, `blood lint`, and `blood test` once there is Blood code.
2. If you changed the guardrails, also run `scripts/guardrails_test.sh`.

In a new clone, run `git config core.hooksPath .githooks` once so the guardrails run before every push.

## Pull requests

- Never credit an AI tool as an author or co-author, or add a "Generated with" line, in commits or pull requests.
- Only `swork1` and the Google Labs Stitch app can open pull requests or create branches.
- GitHub Actions runs the same checks on every pull request.
- GitHub squash-merges a pull request by itself once the required checks pass. Open a draft to hold one back.
- If a pull request conflicts with `main`, merge `main` into it and fix the conflict.
- Every 15 minutes, [upkeep.yml](.github/workflows/upkeep.yml) asks Stitch to fix its conflicts and failing checks, and deletes merged branches.

## This repo is public

Pushed history stays public. Keep these out of commits, pull requests, and issues:

- secrets, tokens, and credentials;
- personal details, home folder paths, and machine names;
- session IDs, chat logs, and private notes;
- the names or details of private projects;
- raw logs, benchmark dumps, and build output.

The guardrails catch common cases in files and commits, but not in pull request or issue text. To block more words, list them one per line in `.git/info/private-words`, which git never commits.
