# Rhumb Tile

A vector map format, now at draft 0.12: the spec, sample files, and a reader and a writer that are checked against them. Language: [Blood](https://blood-lang.org/).

## Route

Read only what the task needs.

- **The format:** [SPEC.md](SPEC.md). [README.md](README.md) explains it with pictures.
- **Samples:** [samples/README.md](samples/README.md) says what each file tests.
- **The reader:** the library in `reader/` follows the spec. `check/` is the program that makes the samples and compares them with their right answers.
- **The writer:** the library in `writer/`: `write_map` turns finished tiles into the bytes of a map file, and `MapMaker` does it piece by piece for large maps. It does not read or save files.
- **Using both:** [docs/library.md](docs/library.md). `scripts/check.sh` compiles its examples.
- **Writing Blood:** the [Blood skill](https://github.com/anomalyco/blood/blob/v0.0.29/skills/blood/SKILL.md), [style guide](https://github.com/anomalyco/blood/blob/v0.0.29/docs/style.md), and [compiler errors and fixes](https://github.com/anomalyco/blood/blob/v0.0.29/skills/blood/references/traps.md). Offline: `blood guide`.
- **Commands:** `scripts/setup-blood.sh` installs the compiler as `.cache/bin/blood`. `scripts/check.sh` runs every check.
- **Finding code:** `blood map` and `blood show`. Do not write file or function lists into docs.
- **Merging:** [pull-requests.yml](.github/workflows/pull-requests.yml).

## Pins

`scripts/pins.sh` holds the exact versions and hashes. Change them only there, in their own pull request.

- **Compiler:** Blood 0.0.29, on Linux or Windows, x86-64. Blood calls its Windows version experimental.
  - **Linux:** glibc 2.27+. If there is no Clang 16+ with lld, the setup script unpacks one with apt.
  - **Windows:** Git, LLVM's Clang with lld, and the Visual Studio C++ tools with a Windows SDK. Run the scripts in Git Bash.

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

- **The spec leads.** A change to the bytes changes the spec, the sample files, and the format number in the same pull request. The format number is the draft number: 13 for draft 0.13.
- **Do not edit the samples by hand.** `check-samples --make samples` writes them again; see [samples/README.md](samples/README.md). When the writer packs something differently, make them again in the same pull request, and bring appendix B of the spec up to date. Change the format itself only when the maintainer says so.
- **Never trust a file.** A reader checks every length and offset before using it. Bad input returns an error; it never crashes, hangs, or reads past the end.
- **No speed claim without a measurement** that anyone can repeat.
- Measure before optimizing, and keep only changes that measure faster.
- Read other formats' public specs freely, but do not copy or translate their code. If our work closely follows someone else's, credit it in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) in the same pull request. Data in the samples is credited there too.
- **No Python.** Write tools in Blood, or in Bash when they are small. The guardrails check this.
- Keep one way to do each thing. When you replace something, delete the old version in the same pull request.
- Keep changes small, and keep `main` working.
- Ask before adding dependencies, vendored code, or test data.
- Keep downloads, toolchains, and map data in `.cache/`, which git ignores.

## Blood notes

- On Linux, linking needs LLVM's `lld`. GNU `ld` fails with "TLS definition mismatches non-TLS reference". The setup script handles this.
- In `f(p, g(mut p))`, `f` can receive `p` after `g` changes it. Copy `p` first.

## Before you finish

1. Run `scripts/check.sh`: the guardrails, then `blood check`, `blood lint` and `blood test`, the examples in the docs, then the samples.
2. If you changed the guardrails, also run `scripts/guardrails_test.sh`.

In a new clone, run `git config core.hooksPath .githooks` once so the guardrails run before every push.

## Pull requests

- Never credit an AI tool as an author or co-author, or add a "Generated with" line, in commits or pull requests.
- Only `swork1` and the Google Labs Stitch app can open pull requests or create branches.
- GitHub Actions runs the same checks on every pull request, on Linux and Windows. A newer push stops the older run. After a merge it checks `main` again: [main.yml](.github/workflows/main.yml).
- [pull-requests.yml](.github/workflows/pull-requests.yml) squash-merges what passes, oldest first, and deletes the branch. Open a draft to hold one back.
- If yours conflicts or fails a check, you get one comment per commit. Fix it and push. For a conflict, merge `main` into your branch; do not force-push.

## This repo is public

Pushed history stays public. Keep these out of commits, pull requests, and issues:

- secrets, tokens, and credentials;
- personal details, home folder paths, and machine names;
- session IDs, chat logs, plans, and private notes;
- the names or details of private projects;
- raw logs, benchmark dumps, and build output.

The guardrails catch common cases in files and commits, but not in pull request or issue text. To block more words, list them one per line in `.git/info/private-words`, which git never commits.
