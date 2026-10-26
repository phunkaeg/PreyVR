# VR fleet playtest comparison — 2026-10-26

Prey should retain its existing xr-sim/native-input route and adopt selected evidence
and review practices from the other projects. A common gameplay runner would add
coupling without supplying each game's missing observers or fixtures.

This review inspected current local sources, including uncommitted work, and saved
receipts. **No game, XR session, attachment, injection or graphics-window test was
started.** Sibling repositories were read only. Snapshot identities and verification
logs are under [evidence](evidence/regression-refinements-2026-10-26/).

## What each project contributes

| Project / current workflow | Strongest contribution | Evidence boundary and remaining gap |
| --- | --- | --- |
| **PreyVR** — native pause-menu, PDA, two-hand grip, fixed-surface zero-g pull/push/cancellation | PID/start/build/nonce binding; capture times bracketed by native publications; reference/modal/player/weapon/interaction ownership checks; actual camera displacement; delivered release serial; disarm-before-release cleanup | New runner remains offline-tested. Menu/tab counts prove dispatch, not the selected item. Solver state does not prove final rendered hand/weapon alignment. |
| **SWAT4VR** — readiness, squad-menu visibility and firing recipes | Strict bounded/allowlisted JSON scenarios; final native eye textures after glove drawing plus separate squad UI texture; same-frame submission metadata and GPU-lifetime handling; bounded sequences and optional CPU video | New runner/capture implementation is source/build/CPU-tested, without a native GPU run. Ballistic-path counts do not prove target impact; squad visibility does not prove command selection. Baseline report generation is less strict than Prey's compatibility/hash gates. |
| **Sims4VR** — five HUD phases with beam interaction, placement and resize | Prepared bundle pins game/mod/injector/runtime/bridge/artwork/FFmpeg identities; fresh complete log events; native UI source/residual reconstruction; semantic clock/needs observations; timestamped sampled stereo clips; separate immutable visual-review record | New workflow is offline-prepared, not a new native acceptance result. Its review command binds the result JSON, but does not independently revalidate every image before recording PASS. Prey should bind images and sidecars too. |
| **SSR-VR / UE4.27** — pistol reload/fire and inventory sorting | Real native OpenXR input, suggested goals from actual object transforms, game-owned ammo/chamber/target-hit/item-ownership outcomes; omitted-input/disabled-pointer controls; watchdogs and clean owned-process shutdown | Retained editor/packaged runs are **source-owned pre-source mock** evidence, not retail System Shock or HMD acceptance. Its inspected capture gate checks signature/size, not full PNG decoding; baseline reporting also lacks Prey's coverage/context guarantees. |
| **Far Cry 2 contribution** — weapon swap, tracking loss/rearm, pose sweep | Compile-gated synthetic raw input placed before normal pose-cache/authority gates; observed weapon/cohort/poll correlation; post-writeback arm matrices; exact source/owner/frame eye pairing; prevents synthetic calibration learning | New scenario runner is offline/build-tested. Post-writeback CPU matrices do not prove GPU skinning. Capture is synchronous and pre-DLSS. It does not yet supply menu automation or authoritative reload acceptance. |

The recent Far Cry 2 work is in
[the Braxusx contribution checkout](</D:/Dev Debug/Other VR Mods/FarCry2VR/docs/SCENARIO_RUNNER_2026-10-26.md>),
commit `f277c18c72c723baf4246a3191bcea520201a92c`, documented at `a51b860`.
The older `D:/Dev Debug/FarCry2-vr` checkout still provides useful launch,
sequence, observation and noise-floor scripts; it is not the location of this
new scenario implementation. SWAT/Sims/SSR also contain in-flight work, so commit
dates alone would have missed much of the relevant code.

Test counts are not a useful league table: a pure controller fixture, a native
graphics fixture and a packaged mock playthrough establish different things.
Only SSR has retained actual new gameplay-flow runs among these inspected
deliveries. Its observer has source-level access unavailable to our retail hook.

## Refinements implemented in Prey

1. **Decode the images.** The former CRC/dimension check accepted an IHDR/IEND
   PNG shell with no image data. The replacement bounds file size and inflation,
   requires complete RGB/RGBA8 data, reverses every PNG row filter and rejects
   decoded black eyes independently of the sidecar. Tests compare independently
   encoded filter fixtures against the complete decoded-pixel hash.
2. **Require honest comparison coverage.** A baseline marked successful must
   contain every expected checkpoint/sample for its declared scenarios. Candidate
   images are hash-checked as well. Different sampling settings refuse comparison.
3. **Add optional short sequences.** `-CaptureFrames 3 -FrameGap 3` saves both eyes,
   SBS and XR metadata at each checkpoint, with advancing frames/timestamps and
   stable native context across samples. Defaults remain one sample. These are
   settled checkpoint samples, not continuous transition video; they may miss
   transient faults between captures. No performance or comfort claim follows.
4. **Bound the whole run.** Default execution allowance is 300 seconds, configurable
   within 30–900. Blocking adapter calls are clipped to remaining time. Cleanup
   gets a separate 45 seconds, preserving disarm-before-release and readback.
   Synchronous image/report work is bounded but not forcibly preempted.
5. **Record review separately.** An exclusive-create review records reviewer, notes,
   inspected labels and verdict, bound to the mechanical report, both-eye/SBS
   image hashes and sidecar hashes. PASS needs complete successful mechanics and
   coverage. Offline verification rejects changed evidence. Candidate images,
   baseline comparison and headset acceptance remain distinct claims.
6. **Reject crossed acknowledgements.** Both regular simulator batches and the
   fine-grained physical stroke require the exact command-sequence advance and
   final command. Extra foreign commands cannot satisfy an outstanding request.
   The cooperative lease still cannot prevent an unrelated writer from trying.
7. **Publish JSON atomically.** Readers receive the old complete report or the new
   complete report rather than an in-progress truncation.

See [runner usage](REGRESSION-RUNNER.md) for switches and offline review commands.
These refinements change test tooling, not the DLL's gameplay/rendering code.
The full existing offline CTest run passed 87/87 targets. The final Python suite
passed 31/31 methods, including additional cleanup-budget and atomic-report
controls. Three retained WIC captures also matched Pillow's independent decoded
pixel hashes. These results do not supply the still-missing native Prey run.

## Next work, in value order

1. **Measure one native Prey fixture and execute it when authorized.** Use a
   disposable quiet save and reserve the input channels. Begin with menu/PDA,
   then a known long weapon and measured fixed wall in ordinary zero-g. A template
   coordinate, a command echo or another game's pass cannot replace this step.
2. **Add outcome observers and negative controls.** Menu selected row/PDA active
   tab, controller beam/poke selection, hacking state and a final published
   weapon/hand transform would close more gaps than extra input counters. Prove
   each native seam first. Omit the decisive input and require the intended gate
   to fail, following SSR's reload/item-ownership examples.
3. **Exercise interruption/rearm paths.** Hold grip/trigger across tracking loss,
   focus loss, recenter and weapon changes; require ownership cancellation,
   neutral release before rearm and no phantom shot/click/push. The current
   zero-g pause-cancellation case covers only one of these boundaries.
4. **Pin the full dependency set.** Adopt Sims' prepared-bundle approach for the
   xr-sim DLL, helper scripts and headset profile, plus a disk budget. Prey already
   binds target/mod/driver/fixture and reported optics, but does not yet freeze all
   dependencies into an immutable prepared bundle.
5. **Improve transient and native-layer inspection.** Add a bounded transition
   recorder and optional timestamp-preserving SBS export using existing tooling.
   Reuse existing native inventory/HUD capture seams for source/alpha diagnosis
   where needed; retain xr-sim's composed-eye view for curvature and beam checks.
   Avoid a fresh GPU hook solely to match another project's feature count.

A small shared evidence vocabulary would help the fleet: environment, source/build
identity, fixture, input sequence, observed outcome, capture frame/time/context,
cleanup, mechanical result, visual review and HMD acceptance. Share that contract
and rejection controls; keep the game-specific input/observer adapters separate.

## Inspected sources

- [Prey driver](</D:/Dev Debug/PreyVR/tools/regression/runner.py>),
  [adapter](</D:/Dev Debug/PreyVR/tools/regression/bridge.ps1>) and
  [offline controls](</D:/Dev Debug/PreyVR/tests/RegressionRunnerTests.py>).
- [SWAT runner](</D:/Dev Debug/Swat4-VR/tools/scenario_runner.py>),
  [capture contract](</D:/Dev Debug/Swat4-VR/scenarios/README.md>) and
  [implementation limits](</D:/Dev Debug/Swat4-VR/docs/reviews/scenario-runner-2026-10-26/IMPLEMENTATION.md>).
- [Sims workflow](</D:/Dev Debug/Sims4VR/tools/freecam/playtest.py>),
  [capture/clip helpers](</D:/Dev Debug/Sims4VR/harness/s4vr/playtest.py>) and
  [delivery report](</D:/Dev Debug/Sims4VR/experiments/playtest_workflow_20261026/REPORT.md>).
- [SSR runner](</D:/Dev Debug/SSR-VR/SSRVRHarness/Playtests/run_playtest.py>),
  [native observer](</D:/Dev Debug/SSR-VR/SSRVRHarness/Source/SSRVRHarness/SSRRoomPlaytestObserver.cpp>) and
  [retained delivery receipt](</D:/Dev Debug/SSR-VR/evidence/scripted-playtest-delivery.json>).
  SSR's independent fleet comparison was useful as a lead; the implementations
  above were checked directly rather than adopting its conclusions as proof.
- [Far Cry 2 plan/outcome predicates](</D:/Dev Debug/Other VR Mods/FarCry2VR/mod/src/common/scenario.h>),
  [native adapter](</D:/Dev Debug/Other VR Mods/FarCry2VR/mod/src/scenario_runner.cpp>),
  [source topology guards](</D:/Dev Debug/Other VR Mods/FarCry2VR/mod/tests/check_scenario_wiring.cmake>) and
  [offline receipt](</D:/Dev Debug/Other VR Mods/FarCry2VR/receipts/20261026-scenario-runner-1.json>).

The [article](https://strangenewworld.net/have-your-ai-agent-playtest-your-game/)
motivated the observe/input/capture/review loop. This comparison's findings come
from the local implementations and their stated evidence boundaries.
