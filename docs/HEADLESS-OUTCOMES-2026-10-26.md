# Brief native outcome test: partial observations, checks incomplete

**Result: incomplete; not a passing regression run.** Prey is no longer running.
The existing DLL was tested without rebuilding or changing native game hooks.

FarCry2.exe PID 55556 was present at preflight. It was left untouched; Prey was
launched only after the fleet process check was clear. Prey PID 108444 used
the exact `29ae4c7` DLL, SHA-256
`2882deef64e709c8c651a1d97b2365fba79f364adae7ecfd87da5d1b39da73fa`.
The supported Steam module hash was checked by the runner. Process-scoped x64
xr-sim, xr-tape and `PREYVR_FAKE_FOCUS=1` were used. No global runtime was changed.
The game loaded the Lobby save and VR reached active/FOCUSED.

## What was actually measured

- The native pause reader returned a valid, enabled **QuickSave**, index 1 of 8.
  Numeric array member paths and the managed-string reader therefore worked in
  this installed movie. This does not prove a scripted down/up selection test.
- Five saved diagnostic responses contain valid owned weapon-child draws with
  the live barrel helper. Reported angle against gameplay aim ranges from
  **0 to 0.922 degrees**. These are CPU RenderCHR argument observations.
- Both-eye gameplay images were captured and inspected. They establish visible
  scene and weapon content in this run; final barrel/reticle pixel alignment,
  final hand skinning and headset acceptance were not established.
- The captured muzzle point is in the RenderCHR matrix's coordinate space.
  It was not validated as a global-world point or compared with shot origin.

## Why the scenarios did not pass

1. The first adapter attempt failed publishing a native command because .NET
   received an empty backup path for `File.Replace` from PowerShell `$null`.
   Explicit null fixed that error, but replacement of the live native-created
   file then failed with "Unable to remove the file to be replaced."
2. The adapter now atomically renames the complete batch using
   `File.Move(source, destination, true)`, refuses a nonempty pending command
   and bounds sharing-error retries to two seconds. The next attempt reached
   the actual menu scenario and captured images.
3. That attempt correctly failed **Native modal owner changed during capture**.
   The purported menu checkpoint image contained gameplay, so it cannot pass
   as a selected-menu image. Concurrent desktop input appeared to affect the
   fake-focus game: the view and menus changed without corresponding simulator
   commands. This attribution is a lead, not an isolated proof.
4. The user agreed to leave mouse/keyboard idle for a retry, but Prey had exited
   before that retry could execute. The adapter refused the dead PID.
   Windows recorded BEX64 / `ucrtbase.dll`, exception `0xc0000409`, at 18:07
   local time. Game.log also ends with `System Shutdown`. The event does not
   identify the initiating cause or attribute it to the observers.

Inventory opened-page transitions and two-hand attach/release alignment were
**not verified**. No scenario was upgraded from failure to pass, and no visual
review PASS was issued. The fresh frame/owner guards were retained.

## Fix validation and next run

All **34 runner tests** pass after the adapter fix. The actual PowerShell bridge
test now requires successful publication over an existing drained native file
before testing stale-nonce rejection. Previously a publish exception could
mistakenly satisfy that negative test. The live attempt also demonstrated that
the revised adapter reached and captured the menu scenario.

Keep the existing native observer/byte contracts. At the next authorized run,
reserve desktop input briefly before starting the measured phases. If background
input must remain active, a proved process-local physical-input isolation path is
needed; fake focus alone did not establish that isolation. Obtain a reproducible
shutdown stack before assigning the fail-fast to a particular mod subsystem.
Test menu, inventory and grip separately so one failure cannot hide the others.

[Frozen logs, reports and images](evidence/native-outcomes-live-2026-10-26/).
