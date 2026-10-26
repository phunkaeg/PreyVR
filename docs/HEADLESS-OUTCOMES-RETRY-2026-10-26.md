# Native outcome retry: automated checks pass, visual sign-off withheld

**Three of three automated scenarios passed. Visual review is FAIL.** A large
red near mesh fills much of the lower gameplay view. These images cannot certify
final visible barrel/reticle alignment or headset readiness. Whether the mock
fixture/calibration or the mod's rig/rendering causes this remains unresolved.

## Actual outcomes

| Scenario | Observed result |
| --- | --- |
| Pause menu | `QuickSave` → `QuickLoad` → `QuickSave`, with matching highlighted rows in both-eye captures; controller menu button closes root pause and returns to gameplay. |
| Inventory | `INVENTORY` → `ABILITIES`, matching the displayed Inventory and Neuromods panels; B closes the PDA and returns to gameplay. |
| Two-hand grip | Held false → true → false, fresh matching weapon-child draw observations before/attached/detached; reported barrel-versus-gameplay-aim angle **0° at all three captured checkpoints**, under the 3° assertion limit. |

Each scenario completed its cleanup and runtime-setting readback without errors.
There are 11 capture sets: 22 eye PNGs, 11 side-by-side PNGs and 11 XR sidecars.
Independent axis calculations passed. Those calculations concern CPU RenderCHR
arguments and the live barrel helper; they are not GPU pixel correspondence.
Single settled checkpoints cannot exclude intermittent flicker or certify the
complete attach/release transition.

The final DLL is **2,339,328 bytes**, SHA-256
`C527987411E4E2A82C0F0D06353A2C04D4E6509DD89A60464DB5078C1C01380D`.
It ran in Steam Prey PID **117800** against module SHA-256
`7D6E322F61B28331095A400F0BA5F09BD9A39C57BF993602285DD6ACB05311A7`.
The final source passes **87/87 CTest checks**, including 34 runner methods.

## Fixes required to measure the outcomes

The native Neuromods controller differs from the other PDA tab controllers:
`AbilitiesTab` selects `skills_mc` at index 0 and does not declare a
`tabNameArray`. Its selected page is `_root.abil`, whose `openPage` writes
`ABILITIES`. The observer previously refused that real transition because the
name-array query was unavailable. It now accepts only this verified combination
of selected clip, selected index and opened page. Other missing or mismatched
selections still refuse. The native run returned `selection=skills_mc`,
`selectionIsClip=true`, `index=0`, `content=ABILITIES`, `valid=true`.

Two xr-sim PowerShell capture-helper bugs were also fixed:

- Counting projection views assumed layer 0 had `viewCount`. Quad-first/quad-only
  frames lack that member and failed under the bridge's strict mode. Counting
  now examines projection layers and rejects malformed projection metadata.
- Waiting for `captureSeq+1` after the shot acknowledgement could miss a capture
  that had already completed, then wait for a second unrequested capture. The
  wait now uses the absolute sequence sampled before the request.

The real helper is exercised offline with quad-only/mixed/invalid metadata and a
fake command/state pair that completes capture before acknowledgement. No actual
GPU images or game are used by those helper tests.

The pause-root test now uses the same menu button to open and close root pause.
Native Start taps were observed toggling it; B did not close that root in a
discriminating check, although B closed the PDA. The harness no longer assumes
B closes root pause. No shipping B/back binding was changed. The menu fixture's
negative controls likewise model B as insufficient at the pause root.

## Test conditions and isolation

Sims 4 started between an initial clear scan and the launch attempt. The launch
guard caught PID 112380 and refused to boot Prey. Sims 4 was left untouched.
The fleet was checked clear again before each actual launch. The earlier session
used for tool diagnosis was closed before loading the rebuilt DLL.

x64 xr-sim, xr-tape and `PREYVR_FAKE_FOCUS=1` were selected per process. No global
runtime was changed. The prepared Lobby save used the runner's recorded mock
head/hand fixture and its native-derived foregrip hint. This is not a measured
headset calibration or a zero-g wall fixture.

Fake focus alone did not establish isolation from desktop activity. For the
passing runs a temporary Frida 17.12.0 client filtered keyboard/mouse events
inside this Prey process, while forwarding controller events to the native input
function. It checked the supported target, whole input receiver, vtable slot 12,
RVA `0x9D6D30` and exact original 24-byte prologue first. Its measured counters
showed 26 forwarded gamepad events and two filtered mouse events in the final
run. It also suppresses synthetic mouse/keyboard events in that process, so
**this run does not test ray-pointer clicks, finger poke or keyboard locomotion**.

The short-lived MCP evaluator did not retain its replacement between calls;
subsequent byte inspection caught that. The accepted runs used a bounded client
from the existing local Frida environment, with explicit script lifetime,
`finally` restoration, original-byte verification, unload and detach. No packages
or background service were installed. Exploratory input-force tests were reset:
the final measured runs used `input.force 0`.

The filter reported original bytes restored. VR was disabled after the tests,
then the owned game window was asked to close. Prey exited; Game.log records
`System Shutdown`, and the captured Windows event query found no new Prey
application error since this launch. The process API did not supply an exit
code, so a zero exit code is not claimed. No Prey process remained at closeout.

## Visual result and remaining work

Native content and its visible menu/tab changes agree, but the gameplay captures
show the foreground obstruction. Each mechanical report remains immutable as
`CHECKS_PASSED_REVIEW_PENDING`; separate hash-bound visual reviews record FAIL.
No headset result was inferred from the simulator.

The next useful discriminator is a controlled camera/fixture check, then a
body-posing on/off comparison if needed, holding the save, head/controller poses
and optics fixed. Identify the obstructing mesh before choosing a rig fix.
Do not widen angle tolerances or mark these images visually accepted merely
because the renderer-fed barrel axis agrees with gameplay aim.

[Evidence, reports and review records](evidence/native-outcomes-retry-2026-10-26/).
Raw PNGs are retained locally in that evidence folder and remain Git-ignored;
report/review metadata binds their hashes. They are not part of a source-only
checkout. The one-run instrumentation scripts are evidence, not a general launcher.
