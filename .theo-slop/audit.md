# Stage 1 audit

Full review covers all nine tracked files under src and tests, including
package initializers and logging configuration. See baseline.json for the
revision, toolchain and ten runs. All 170 test executions passed.

## S1. Redundant default handling

In src/tree_sitter_builder/__main__.py:16-22, _data_dir branches on None
to omit the argument. lib/dir.py:4 already defaults override to None.
Passing getattr(args, "data_dir", None) directly preserves missing attributes
and explicit paths. The helper itself centralizes six callers.

## S2. Repeated checkout name conversion

In lib/main.py:65-66, build resolves the checkout name and library_path
resolves the same input again at line 61. A named build also resolves it
in __main__.py:31. Keep library_path usable independently. Check that
named builds, build-all, dist and remove still agree on URL and shorthand
selectors before consolidating the conversion.

## S3. Ambiguous repository names in list

subr/git.py:31 encodes slashes as double underscores. In __main__.py:68,
list decodes every double underscore as a slash. A local fixture with
repos/org__my__grammar/.git prints org/my/grammar for the valid GitHub
selector org/my__grammar. Both spellings map to the same directory.
An inverse replacement cannot recover the original spelling in general.
Check compatibility with existing directories and manual checkouts
before changing the display or storing the original selector.

## Categories without findings

All 17 tests have observable failure conditions. Even the junk-only test
checks process status for both build and update. The two source comments
explain scanner compatibility and replacement safety. No dead legacy paths
or fixed sleeps identified. No deletion proposed before independent review.
