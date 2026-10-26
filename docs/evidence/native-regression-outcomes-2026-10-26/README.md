# Native outcome observer verification

This is static and offline evidence. No game, injected process, OpenXR session or
headset was used. The DLL was built but was not deployed.

- `static-contracts.json`: exact installed Steam PE identity and byte checks for
  native Scaleform conversion/locking, child RenderCHR arguments and live bone
  helper access. Optional private exports also verified the two patch movie
  identities and their selected-button/opened-page writers. Assets and decompiled
  scripts are excluded from this repository.
- `ctest.log`: final Release suite, **87/87 passed**, 6.31 seconds.
- `runner-tests.log`: **34/34 offline runner methods passed**, including rejection
  of unchanged UI content, stale/incorrect draw observations and restoration.
- `build.log`: final successful native build.
- `identity.json`: source hashes and the exact built DLL identity; baseline source
  commit is recorded separately from the subsequently committed changes.
- `graph-update.log`: final code-only graph refresh; semantic/document nodes were
  preserved. Three preexisting syntax-extraction warnings remain listed.

The observed menu paths have not yet been called inside Prey. Numeric array-path
acceptance, real scene alignment and final GPU/per-eye/hand geometry are pending
native and headset checks. A passing offline fixture is not a passing game run.

See [the report](../../REGRESSION-OUTCOMES-2026-10-26.md) for commands, contracts,
controls and limits. Artifact bytes are pinned by the project research receipt.
