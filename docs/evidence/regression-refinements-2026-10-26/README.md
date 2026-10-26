# Fleet comparison and runner refinements — offline evidence

No game, injection, attachment, OpenXR session, machine-wide runtime change or
graphics-window test was used. Sibling checkouts were read only.

- `source-snapshot-final.json`: exact inspected source/worktree hashes and Git
  identities for Prey, SWAT, Sims, SSR and both Far Cry 2 locations. Some new sibling
  implementations are uncommitted. The earlier `source-snapshot.json` precedes
  the final test-only additions; neither snapshot is rewritten.
- The snapshot's discriminating control executes only the former pure PNG
  validator extracted from `a4363a4`. It accepts an IHDR/IEND shell without pixels;
  the new validator rejects the same file.
- Three retained September Prey inventory PNGs decode successfully. Their complete
  reconstructed byte hashes match Pillow's independent decoding. This validates
  the file decoder against saved WIC output; it is not a new scene/visual pass.
- SSR's two retained packaged-mock receipts and all 52 referenced PNG hashes were
  re-read successfully: 13 checkpoints. No flow was replayed, no image appearance
  was certified and no retail/HMD claim follows.
- `ctest.log`: **87/87 offline CTest targets pass**, 10.85 seconds on the existing
  `build/regression-runner-20261026` Release build. Native C++/DLL source was not
  changed or rebuilt by this refinement.
- `runner-final-tests.log`: **31/31 Python test methods pass**, 5.277 seconds,
  including actual PowerShell branch/file-protocol execution against temporary
  fake channels. This final run adds cleanup-budget, atomic-publication and
  PowerShell argument-forwarding controls after the full CTest run.
- `runner-tests.log`: earlier 29-method pass, retained as intermediate evidence.
- `checkout-verification.json`: all six receipt artifacts and the receipt itself
  match their recorded bytes in a fresh index checkout, after pinning repository
  line endings. Raw Windows JSON/log bytes are preserved; source/docs use LF.

Controls cover malformed/compressed/header-only/black images; independently
encoded RGB/RGBA row filters; ownership changes between samples; exact simulator
acknowledgements; execution expiration followed by cleanup; cleanup expiration;
altered candidate/baseline evidence; incomplete coverage; immutable review,
stale review artifacts and offline-only CLI behavior. Harness images/poses remain
explicitly `harness`, rather than game acceptance.

Reproduce from the PreyVR root with verified Python 3.12:

```powershell
& 'C:/Users/meise/AppData/Local/Programs/Python/Python312/python.exe' -E -B tests/RegressionRunnerTests.py
& 'C:/Program Files/CMake/bin/ctest.exe' --test-dir build/regression-runner-20261026 -C Release --output-on-failure -j 5
& 'C:/Users/meise/AppData/Local/Programs/Python/Python312/python.exe' -E -B docs/evidence/regression-refinements-2026-10-26/check_sources.py --out build/fleet-source-check-NEW.json
```

The snapshot helper accepts only a new output file. It runs Git identity commands
and saved-file checks; it never imports a sibling adapter or executes a game tool.
See [the comparison](../../PLAYTEST-FLEET-COMPARISON-2026-10-26.md) and
[runner guide](../../REGRESSION-RUNNER.md) for applicability and open work.
