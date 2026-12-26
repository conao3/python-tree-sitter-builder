# CI execution time

One opportunity in .github/workflows/ci.yml is reuse of the Poetry
environment. In a temporary project copy on Codex Cloud, Python 3.11.18
and Poetry 2.5.3 with POETRY_VIRTUALENVS_IN_PROJECT=true and a dedicated
empty POETRY_CACHE_DIR gave these wall times for two successive runs of
`poetry install --no-interaction`.

| State | Seconds |
| --- | ---: |
| Create environment and install locked dependencies and project | 2.566 |
| Reuse environment and reinstall project | 1.036 |

The single warm run saved 1.530 execution seconds before cache transfer.
Queue time is excluded. A cache keyed by OS, architecture, Python patch,
Poetry version and poetry.lock would need to restore faster than this
difference to pay off on a hit. Retain the install step on hits. With
only two locked packages, net savings on hosted runners remain unverified.

The workflow has per-ref cancellation, a 15-minute timeout and release-tag
actions. One job tests the source and packages it once. No duplicate builds,
Nix, Cargo, forced single-job flags or explicit source builds of CI tools.
The isolated pipx install of Poetry took 2.739 seconds. No workflow edits.

WORKFLOW_ACTIONS_LOCK_NEEDED: no
