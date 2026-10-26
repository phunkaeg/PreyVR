# Native menu content and weapon draw alignment

The regression runner now observes native UI content and the weapon transform
handed to `RenderCHR`. Input/solver counters alone cannot pass those checks.
This was implemented and verified **offline**. No Prey launch, injection, XR
session or headset test was performed. Native getter acceptance and real scene
measurements remain pending.

## Actual pause selection and PDA content

The installed Steam patch movies were extracted read-only using the existing
PAK reader, then decompiled with the headless
[JPEXS 26.4.0 CLI](https://github.com/jindrapetrik/jpexs-decompiler/releases/tag/version26.4.0).
Assets and exported ActionScript stay in ignored `build/ui-outcomes-20261026/`;
only hashes and contract metadata are recorded in this repository.

| Native movie | Read paths | Why these describe content |
| --- | --- | --- |
| `DaniellePauseMenu` | `_root.pause.isOpenBool`, `.currentNum`, `.btnArray.length`, `.btnArray.<index>.0`, `.btnArray.<index>.2` | `btnSelected` writes `currentNum`; the same indexed button ID is sent by `PauseSelect`. Entry 2 is the button's enabled flag. |
| `DaniellePDA` | `_root.btn.currentPage`, `.currentTabPointer.currentPageNum`, `.currentTabPointer.tabNameArray.<index>` | The requested tab changes before its transition finishes. Each page's `openPage` writes `currentPage` and emits `currentOpenPage`. Requiring that name to agree with the selected tab's page rejects a request whose content has not opened. |

The pause test requires at least two buttons, changes the actual highlighted ID
with down, then requires up to restore the original ID/index. The inventory test
requires a different opened page after navigation, not merely a larger dispatch
counter. Captures refuse a page/selection change during their observation window
or between samples of one checkpoint sequence.

The movie uses `AUDIOLOGS`, `FABRICATIONPLANS` and `STATIONMAP` as tab IDs but
spaced page names. The station controller receives the root button controller
and writes `STATION MAP` through that reference. Space-normalized names match;
`MAP` does not satisfy `STATIONMAP`. The actual page name and selected subpage
index remain recorded separately.

Movie identity crosses the native render queue as a fresh proxy publication.
`CaptureFlash` establishes the matching root/movie scope around that proxy's
display; main-thread TLS is not assumed to carry across an asynchronous queue.
Native queries run only inside that display scope. Command/XR threads read the
copied result, not Scaleform objects.

The native proxy acquires the player's lock at `0xE8C604`, calls the root display
slot at `0xE8C72F` and releases the lock afterward. This is the same lock used by
the player's normal GetVariable wrapper. The query therefore runs under the
native player lock, including for the pause movie's lockless rendering route;
being on a render thread alone would not have established that safety.

The reader reuses the wrist HUD's verified root `GetVariable`/release ABI. The
Steam player's own converter proves that a managed string requires dereferencing
its payload once to reach the characters. IDs are copied while the value owns
the string, bounded to ASCII and released on every path. Missing, truncated,
wrong-type or faulting values refuse. No movie variable is written.

The native getter still needs its first authorized execution against these paths,
including numeric array members. An unsupported/custom movie produces unavailable
content rather than a claimed selection pass.

## The weapon model submitted for rendering

The observation uses the existing `RenderCHR` hook at Steam RVA `0x81D0D0`.
The child-character binding renderer stores its binding at `SRendParams+0x48`
(`0x334E0B`), then renders `[binding+8]`. This distinguishes the selected weapon's
child character from the parent arms, shadow and unrelated near objects.

The read-only chain is:

```text
selected equipment → weapon+0x2B0 attachment → current binding
  → child character actually entering its near RenderCHR
  → that child's current named barrel helper
  → live model-relative QuatT at helper+0x130
  → final model matrix passed to RenderCHR
  → world barrel axis versus published gameplay aim direction
```

The bone vtable's `+0x68` getter returns `this+0x130`. Its projection writer
`0x7A2C20` writes the quaternion/translation there after incorporating the extra
transform. The observer uses this live result; it does not substitute the authored
default or multiply the extra transform twice. The Disruptor retains the existing
visual `fx_muzzle` policy. Unsupported/simulated or joint-only helpers refuse.

The supplied matrix is sampled after diagnostic matrix overrides, before native
render execution, and the receipt is published after the original callback
returns. Owner, binding, tracking/reference context, aim sequence, helper,
directions, muzzle point, timestamp and advancing serial are recorded. An
unsupported matching draw invalidates the earlier success. The aim publication
must match the gameplay pose's tracking sequence.

The two-hand test checks the renderer-fed barrel before support grip, while held
and after release. It independently recomputes the angle from recorded axes and
requires new render observations across the capture. Default tolerance is **3°**;
a fixture may set `maxWeaponAngleDegrees` within 0.1–15°. This changes an assertion,
not weapon aiming behavior.

**This is a CPU render-submission check.** It does not establish that RenderCHR
passed every visibility/allocation branch, GPU skinning used the expected bones,
the near-pass projection is correct, or final per-eye pixels agree with the
reticle. It records no invented eye/frame association: this seam is upstream of
the render-thread eye work. Capture/image review and a native run remain necessary.
The hand's final skinned geometry is likewise a separate image-review gate.

## Activation and test scope

Observation is off by default and does not persist to user preferences:

```text
regression.observe 1
regression.state unique_token
regression.observe 0
```

Arming queues preparation for the existing main-thread drain. The supported
module gate, concrete reader contracts and existing hooks must succeed before
results become usable. No native gameplay/aim/pose setter is invoked by observation.
Disabling leaves hooks as pass-throughs, following the project's existing policy.

The runner arms observation automatically, checks `outcomes.pause`, `.pda` and
`.weapon`, and restores the previous observation setting during cleanup. Use the
new DLL and start a fresh baseline; earlier counter-only baselines do not cover
these outcomes. Existing attach-only launch restrictions still apply. The command
format remains in [the runner guide](REGRESSION-RUNNER.md).

## Reproduce the static checks

```powershell
& 'C:/Users/meise/AppData/Local/Programs/Python/Python312/python.exe' -E -B tools/re/verify_regression_outcomes.py --assets build/ui-outcomes-20261026 --out build/ui-outcomes-20261026/static-contracts.json
& 'C:/Users/meise/AppData/Local/Programs/Python/Python312/python.exe' -E -B tests/RegressionRunnerTests.py
& 'C:/Program Files/CMake/bin/ctest.exe' --test-dir build/regression-runner-20261026 -C Release --output-on-failure -j 5
```

Without `--assets`, the verifier checks the hash-pinned installed Steam binary and
existing wrist-reader contracts only. The optional private export verifies the
exact patch movie hashes and the inspected ActionScript writer/consumer facts.
This is not an SWF execution test.

Controls include unchanged native menu/page despite dispatch, changed page during
capture, incorrect/stale weapon draw ownership, a 15° axis error despite valid
grip state, live-helper rotation differing from its authored default, transformed
muzzle position, bad pointers/types/truncated strings and restoration.

Ghidra's existing Prey database could not be opened normally because of a 4.7→4.9
SLEIGH language revision mismatch; the read-only probe did not return promptly.
No database upgrade or analysis was performed. New target contracts were checked
against the installed hashed PE bytes and existing receipts; the EGS symbolized
decompilation supplied names/leads, not shipping addresses.

[Verification evidence](evidence/native-regression-outcomes-2026-10-26/README.md).
