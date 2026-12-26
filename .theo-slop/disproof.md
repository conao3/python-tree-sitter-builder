# Independent review of 4d8a35da511b422301986bbc667bda7cae485b86

Three survived, two disproved, zero vetoed. This counts the three audit
entries and both separate performance leads. All 17 original tests passed
without skips on CPython 3.11.18, PyYAML 6.0.5 and setuptools 84.2.1 with
gcc and g++. No fixed sleeps or timeout victims occur in source or tests.

## S1 survived - redundant default branch

All six handlers use _data_dir (__main__.py:16-22). get_data_dir already
binds an omitted override to None (lib/dir.py:4-10). In a temporary HOME,
the current helper and direct forwarding of getattr(args, "data_dir", None)
returned identical paths for a missing attribute, None and Path("~/custom").
Only the conditional is redundant. Keep the helper and missing-attribute
fallback for callers constructing Namespace directly. Tests at lines 89-105
exercise default and custom directories through the CLI.

## S2 disproved - insufficient reason to change path construction

Wrapping get_repo_name during a stubbed build confirmed two calls for each
of shorthand, URL and encoded names (lib/main.py:60-72). Both use the same
validation and conversion. The first locates the checkout and the second
belongs to the independently callable library_path. Named builds also need
the checkout name before cloning or checking local availability. Build-all
passes directory names directly. Dist and remove rely on library_path
(__main__.py:25-56,71-82). Tests import both functions directly and cover
atomic failure, manual builds, URL clone through removal and existing names
(tests/test_builder.py:13,142-158,192-208,233-285). No divergent result or
1.5x gain supports changing these interfaces or duplicating the .so rule.

## S3 survived - list loses the original repository spelling

With repos/org__my__grammar/.git and build/org__my__grammar.so, list printed
org/my/grammar. Dist accepted both that and org/my__grammar for the same
file. This limits the local impact, but get_repo_url yields different remote
paths, /org/my/grammar.git versus /org/my__grammar.git. The former is not
the original GitHub owner/repository pair.

The encoding also collapses colons and drops URL schemes (subr/git.py:10-35).
Replacing only the first separator would misread host and nested URL paths.
The checkout name alone cannot identify the original selector. Preserve
existing paths, sort order, manual parsers and worktree metadata support
(tests/test_builder.py:96-113,260-279). The finding establishes a display
bug only. No storage migration or guessed decoding is endorsed.

## 10wh survived - compiler import cost on list

The console script and module both reach __main__.main. Importing the CLI
loads compiler exceptions at line 9 and lib/__init__.py imports lib.main,
which loads three compiler symbols at lines 5-7. Only build needs them.

To challenge fixed AB order, I alternated AB and BA starting with AB for
13 pairs after one warmup each. Fresh Python processes used runpy with the
same SourceFileLoader hook compiling both modules in memory. A used original
source. B omitted the setuptools imports and two compiler exception tuple
entries for this list-only experiment. No files were edited for the probe.
perf_counter_ns covered subprocess execution with captured output. Each
run exited zero with empty stderr and exactly 1,000 sorted org/r0000 through
org/r0999 lines from the same .git directory fixtures.

Median paired A/B was 2.338x and the fourth smallest was 2.217x. Every pair
cleared 1.5x. Raw times are in disproof.json. This verifies the opportunity
on list only. B is not a build implementation. Preserve the recorded API,
including lib.main and subr.git re-exports, and retain access to existing
module-level compiler symbols for importers and patching. Keep compiler
failures logged with exit 1 and no traceback on both build paths.

## CI disproved - no verified net saving

The single job runs one install, test suite and package build. The 1.530 s
local install difference in ci-wins.md excludes cache restore, save and
miss costs. It cannot establish a hosted runner speedup. Keep the workflow
and actions.lock unchanged.

WORKFLOW_ACTIONS_LOCK_NEEDED: no
