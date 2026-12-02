# First-person suit clearance

The large red foreground mesh from the [October Lobby test](HEADLESS-OUTCOMES-RETRY-2026-10-26.md) is Morgan's suit. It was visible with Body Posing enabled and disabled, and while standing and crouched. The Steam rig dump captured `throat_jnt` about 13.4 cm ahead of `camera_jnt` in the crouched animation. Raising the simulated eye 15 cm, with the same head-relative hand poses, exposed the hands and GLOO gun. A clearance trial that only shifted the body down left the collar in front of the gun.

The solver uses the owned camera centre and only applies clearance when the rig has a readable throat joint in the neck chain. It moves the drawn body back and, when needed, down before solving the planted legs. The correction eases in with the body-pose blend. It leaves the camera, native stance and player capsule alone. Arm reach is still limited from the solved shoulder, so weapon position at the end of arm reach can change. Body Posing controls the full-body pass. `body.clearance 0|1` provides a temporary session override for comparison, and `body.pose` reports `collarShiftCm`.

| Matched Lobby pose | Clearance disabled | Clearance enabled |
|---|---|---|
| Crouched, low hands | Collar obscures the lower view and weapon | Lower world is visible, chest still hides most of the low-held gun |
| Standing, hands forward | Collar overlaps the hands and GLOO gun | Both hands and the gun are visible in both eyes |

The camera, XR head and hand poses, aim angle and weapon owner match within both comparisons. The native draw reported 0° between barrel and gameplay aim at all six captured checkpoints. The forward-held barrel origin moved about 4.6 cm in the render observation as the shoulder reached from farther back. An independent run on the same DLL also confirmed foregrip attach and release, with both eyes submitting and a 0° draw-to-aim angle at both checkpoints. The body remains visible when looking down. Per-eye reticle alignment and headset comfort remain open. The offline Release suite passed 87/87 checks.

[Low hands before](evidence/collar-clearance-2026-11-14/neutral-before_sbs.png) · [Low hands after](evidence/collar-clearance-2026-11-14/neutral-after_sbs.png) · [Hands forward before](evidence/collar-clearance-2026-11-14/hands-forward-before_sbs.png) · [Hands forward after](evidence/collar-clearance-2026-11-14/hands-forward-after_sbs.png) · [Look down](evidence/collar-clearance-2026-11-14/looking-down_sbs.png) · [Two-hand grip](evidence/collar-clearance-2026-11-14/two-hand-attached_sbs.png)

Evidence is from a native Steam Lobby session using xr-sim and xr-tape. PNGs are retained locally. Thomas's fork independently documents its own throat clearance and body-depth work. This change uses the local rig solver and leaves the near-pass depth policy as it was. [Thomas's body-follow notes](https://github.com/tjpranic/PreyVR/blob/custom/docs/BODY-FOLLOW.md#the-neck-and-the-body)
