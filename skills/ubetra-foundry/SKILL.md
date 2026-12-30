---
name: ubetra-foundry
aliases: [parametric-chastity-cage]
description: Use when designing a new custom 3D-printable chastity cage from anatomy measurements. Shared entry point for intake, materials, the SDF pipeline, QA, watermarking, and delivery. After the cage type is chosen, also load ubetra-foundry-ringless, ubetra-foundry-ringed, or ubetra-foundry-hybrid.
---

# Ubetra Foundry — Parametric Chastity Cage Skill

This is the shared entry point. It covers intake, materials, the signed-distance-field pipeline, QA, watermarking, and delivery for every cage type.

The generator scripts are bundled with this skill under `scripts/` (copy to a fresh working folder per project). Python environment requires: `numpy`, `scipy`, `scikit-image`, `trimesh`, `manifold3d`, `vtk`, `Pillow`, `matplotlib`.

Load [`skills/ubetra-commercial-readiness/SKILL.md`](../ubetra-commercial-readiness/SKILL.md) at intake and again before export. Designs must come from a functional brief, pictures of the user's own body parts, and measurements. Do not replicate commercial products or remix non-free 3D files.

## 0. Structured intake
Run the commercial-readiness gate first. If status is `NOT_PRODUCT_READY`, stop and redirect to clean-room inputs. Then follow [`docs/AGENT_INTAKE_SCRIPT.md`](../../docs/AGENT_INTAKE_SCRIPT.md) in three short rounds (cage type / material / style / retention, measurements / ring, hardware / openings). Do not dump a long questionnaire. The CLI form is:

```bash
python3 skills/ubetra-foundry/scripts/intake_wizard.py --out spec.json
python3 skills/ubetra-foundry/scripts/intake_wizard.py --non-interactive --preset celtic-ringed --out spec.json
python3 skills/ubetra-foundry/scripts/intake_wizard.py --non-interactive --preset hybrid-clamshell --out spec.json
```

Currently supported materials, strictly: `PA12` (1.01 g/cm³), `PA12 S` (0.98 g/cm³), `316L Stainless` (7.99 g/cm³), `Ti-6Al-4V Titanium` (4.43 g/cm³). Metal uses a Ø3.3 mm M4 tap bore; PA12 and PA12 S use a Ø4.1 mm M4 E-Z LOK wire-insert bore. Ti and 316L get mirror-polish filleting.

A worked ringed Celtic example, with STLs and the matching test prompt, is in [`examples/celtic-ringed-cage/`](../../examples/celtic-ringed-cage/). Leave those example files unchanged.

## 1. Choose the cage type
Ask this in Round 1, before detailing hardware: **Which cage type: ringless, ringed, or hybrid?**

| Type | Retention | Printable parts | Ring question | Type skill |
| :--- | :--- | :--- | :--- | :--- |
| Ringless | Piercing lock. Frenum is proven; other piercings are parameterized and not print-proven. | One cage, plus screw and tube hardware | No ring | [`skills/ubetra-foundry-ringless/SKILL.md`](../ubetra-foundry-ringless/SKILL.md) |
| Ringed | Base ring plus two-screw M4 top lock into a top pad on the cage | Cage and ring | Always ask ring size(s) and style if not given | [`skills/ubetra-foundry-ringed/SKILL.md`](../ubetra-foundry-ringed/SKILL.md) |
| Hybrid | Separate curved base ring with a top locking lug; two smooth clamshell halves wrap the inner cage and capture the lug | Inner cage, ring, clamshell left, clamshell right | Always ask ring size(s) and style if not given; ask which inner cage(s) the clamshell must fit | [`skills/ubetra-foundry-hybrid/SKILL.md`](../ubetra-foundry-hybrid/SKILL.md) |

After the type is chosen, load the matching type skill and follow its construction sequence. Shared rules stay in this file: commercial-readiness gate, anatomy intake, materials, SDF pipeline, versioned folders, 360° 6-axis QA, watermark, and 3MF-first delivery.

The bundled `generate.py` path builds standard solid and piercing cages. Custom filigree, wireframe, bent-spine, and ring-lock assemblies are built in the same SDF pipeline. The hybrid assembly is a manual SDF construction described in the hybrid skill. Do not claim that `generate.py` can emit the hybrid ring or clamshell.

Optional **Voronoi Organic Filigree** is a separate breathable cellular path. Load [`docs/VORONOI_FILIGREE.md`](../../docs/VORONOI_FILIGREE.md) when the brief asks for an organic Voronoi cage or shell. Choose preset `pa12s_vapor` for PA12 / PA12 S with vapor smoothing, `titanium_dmls` for Ti-6Al-4V with surface polishing, or `titanium_dmls_light` when the brief asks for minimum safe titanium mass. Keep rims, openings, and lock or screw bosses solid. Preserve nose and rear opening cuts through smoothing. Round both the inside and outside edges of those openings the same way, and do not add raised lip beads. Require watertightness, one body, zero enclosed voids, and the preset pore and strut floors.

Keep two clamshell ideas distinct:

- **Hybrid clamshell:** a smooth two-piece shell with no spikes. It is part of the locking assembly together with a separate curved ring.
- **Optional spiked addon:** a removable post-install module, requested only when the user asks for pointed inserts. See section 2.

## 2. Shared intake checklist
Collect (or confirm defaults for):
1. **Cage type:** `ringless`, `ringed`, or `hybrid`.
2. **Anatomy, mm (inner clearance):** coverage length (rear rim to nose tip); shaft/rear entrance width and height (~36 × 32 mm baseline); glans/internal head width and height (~35 × 32 mm baseline); **glans length** and optional **headlock adjustment** (see below); coronal waist neck-down size and headlock slope (~63–64° baseline); downward anatomical bend angle (default 3° straight, or 15°–25° curved/bent downward when requested).
   - **Glans length (`anatomy.glans_length_mm`):** the wearer measures from the tip back to the ridge behind the glans (corona). Credit: **tdfun** suggested this control so the headlock can be positioned along the dorsal length.
   - **Headlock adjustment (`anatomy.headlock_adjust_mm`):** small signed fine-tune, default `0`, allowed range `±6` mm. **Positive** moves the rounded headlock lip **rearward** (away from the tip). **Negative** moves the lip **forward** (toward the tip).
   - **Placement rule (ringless, ringed, and hybrid; solid, filigree, and wireframe):** keep overall coverage length and the front tip fixed. Start at the **frontmost inside tip** of the cavity and walk backward by `glans_length_mm + headlock_adjust_mm` along the **overall bend** of the cage. Do not follow the local rise and fall of the corona or glans cross-section. On a straight cage the lip Y is approximately `inside_tip_Y − glans_length_mm − headlock_adjust_mm`. Move the solid headlock band (~16 mm span) with the lip. Report `headlock_lip_y_mm`, `inside_tip_y_mm`, and `headlock_from_tip_mm` from `report.json` / `section_side.png`. Use the same stations for draft, final, STL, and 3MF.
   - **Buildable window:** `glans_length_mm + headlock_adjust_mm` must stay at least 14 mm, and the lip must remain at least 16 mm forward of the rear rim. Intake accepts glans lengths 16–50 mm; a large adjustment can still fall outside that window on a short cage.
   - **Do not silently clamp.** If the requested lip would sit too close to the tip, rear rim, front opening, or a tip-side piercing, stop with a clear error and ask for a new measurement or adjustment.
   - **Legacy `waist_y_mm`:** older specs may still set an explicit waist Y. That override is preserved so existing designs do not jump. New designs should omit `waist_y_mm`. The old silent floor at 44% of internal length is gone. `glans_length_mm` used to affect the waist only indirectly.
   - **Piercing interaction:** default frenum Y is 3 mm behind the lip and follows a moved headlock. Tip-side piercings (`ampallang`, `apadravya`, `pa` / `prince_albert`, `reverse_pa`) stay referenced to the tip and must remain at least 3 mm forward of the lip. An explicit `piercing.y_mm` does not auto-follow; update it or omit it when the headlock moves.
3. **Base ring intake (mandatory for ringed and hybrid when omitted):**
   - **If ring dimensions are not given, always ask the user what ring size(s) and style to make before building the ring** (one size or a multi-size set).
   - **Standard inner-diameter sizing (numbered `#0`–`#7`, ~3.2 mm steps):** `#0` 38.1 mm, `#1` 41.3 mm, `#2` 44.5 mm, `#3` 47.6 mm, `#4` 50.8 mm, `#5` 54.0 mm, `#6` 57.2 mm, `#7` 60.3 mm (most common: 44.5–47.6 mm; target snug "one-finger" fit without restricting circulation; custom IDs or oval rings also supported).
   - **Ring styles:**
     - **Standard:** ~8 mm axial thickness, flat plane; good default baseline.
     - **Curved / Ergo:** ~5 mm backward sweep along the lower arc to relieve pressure under the scrotum and open the underside ball gap (watch for slip-out if paired with too loose an ID).
     - **Thicker Ring:** +2.5 mm forward thickness to tighten the ball gap and boost rigidity against slip-out.
     - **Oval / Anatomical:** same inner circumference as the nominal round ID, reshaped slightly wider than tall so the diagonal ball gap stays even around the cage and pubic/groin load spreads evenly.
4. **Retention and hardware defaults:**
   - **Frenum piercing lock (proven, ringless default):** recessed Ø6.0 × 2.1 mm button-head counterbore, Ø4.1 mm dual-side pockets for a 4.0 mm OD × 0.5 mm wall titanium tube, blind far-side pocket with flat bottom (≥ 1.2 mm skin). Left threaded bore: Ø4.1 mm for an M4 1D wire insert (PA12/nylon) or Ø3.3 mm for direct M4×0.7 tapping in titanium (carbide pre-drill). M4 button-head bolt (~26 mm underhead, threads near head only, ~2.9 mm shank through the 3.0 mm ID tube; a polished/modified titanium bike brake bolt can also be adapted).
   - **Other piercings:** `ampallang`, `apadravya`, `pa`/`prince_albert`, `reverse_pa`, or `none`. Tell the user plainly when a piercing mode other than `frenum` is used: those are parameterized and watertight-checked but not print-proven.
   - **Base ring / ball-trap ring + two-screw top lock (ringed default):** ergonomic pressure-point-free base ring with a top mounting tab extending onto a solid, low-profile top pad on the cage, fastened by two M4 security screws with recessed counterbores in the ring tab and ≥ 4.0 mm of straight thread engagement per screw in blind top bosses (≥ 1.2 mm ceiling skin above the internal cavity; 0.20–0.25 mm assembly clearance between mating faces). This remains the default ring-lock hardware.
   - **Hybrid lock:** two M4 bolts through the clamshell top bosses. The inner cage keeps its own piercing hardware unchanged when that cage already has a piercing lock. Details live in the hybrid skill.
   - **Optional barrel lock (later projects only):** when a user of a future project wants a barrel lock instead of a security screw, offer the drop-in ME/2 interface in [`hardware/optional-barrel-lock/`](../../hardware/optional-barrel-lock/). Credit Reddit user u/newbie-sub. Source: https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models. Keep the two-screw M4 default unless the user asks for the barrel lock. Blend the female/male interface by extruding faces and filleting. Use `burg_wachter_me2_subtractive_boolean.step` for cavity cuts with printer offsets; use `burg_wachter_me2_faithful_lock.step` as the lock reference, including the raised key-entry pad. Keep Foundry wall thickness (PA12 / PA12 S 2.40 mm, metal 1.90 mm), rounded body-contact edges, ≥ 1.2 mm cavity skin, and a removable locked assembly that can be unlocked and taken apart. Those STEP files and the preview are CC BY-NC-SA, an exception to GPL-3.0. Commercial export that remixes them is `NOT_PRODUCT_READY` unless a commercial-use license is verified. The barrel lock is not part of the current ringed or hybrid designs.
5. **Shell style and material:** material is one of `PA12` (1.01 g/cm³), `PA12 S` (0.98 g/cm³), `316L Stainless` (7.99 g/cm³), or `Ti-6Al-4V Titanium` (4.43 g/cm³); wall thickness (PA12 / PA12 S 2.40 mm, metal 1.90 mm); thread prep Ø4.1 mm M4 E-Z LOK insert for PA12 / PA12 S, Ø3.3 mm tap for metal; mirror-polish filleting for Ti and 316L; front tip opening (underside tip opening ~4 mm back from front inside plane, ~14 mm wide) and optional cat-eye drainage slot (~14 × 8 mm). Filigree and wireframe bridges have a hard floor of 1.0 mm. Blind-hole skin is at least 1.2 mm. Top-lock thread engagement is at least 4.0 mm straight. The filigree coronal-lip band is about 16 mm total solid span, centered on the solved headlock lip. Shell-style construction details live in the type skills. Optional style **Voronoi Organic Filigree** uses [`docs/VORONOI_FILIGREE.md`](../../docs/VORONOI_FILIGREE.md): `pa12s_vapor` for PA12 / PA12 S, `titanium_dmls` for titanium, `titanium_dmls_light` for minimum-mass titanium. Keep the shared headlock, hardware, and QA rules. Nose and rear rims stay flush and symmetrically rounded.
6. **Optional removable sharp-point / anti-erection inserts (placeholder — only when explicitly requested):**
   - Keep the base cage interior completely smooth by default.
   - When the user explicitly asks for intentional sharp points / anti-erection nubs, **never make them fixed features that scrape or contact tissue during installation**.
   - Design them as **removable post-install modular pieces** that attach *after* the smooth base cage is already seated and locked—for example, a hinged top/side flap or detachable curved clamshell/insert panels carrying inward-facing conical points, retained by external clevis/barrel lugs with M3/M4 machine screws or captive pins (allowing smooth vs. pointed inserts to be swapped cleanly).
   - This optional spiked addon is separate from the hybrid locking clamshell. The current hybrid design uses a smooth clamshell with no spikes.

## 3. Build workflow
1. Write outputs to a new versioned folder; never overwrite an earlier version, and avoid folder names `dist`, `build`, `out`, `coverage`, `target`.
2. Coordinates: X lateral, Y along the cage toward the front (rear opening near low Y), Z up.
3. For standard solid/piercing builds, write a spec JSON per `schema.json` and run. Integrators wrapping this skill (including a Google AI Studio app) should emit generator fields `anatomy.glans_length_mm` and `anatomy.headlock_adjust_mm`. The intake wizard stores the same values under `anatomy_mm`; map those into the generator schema before calling `generate.py`. Omit `waist_y_mm` unless reproducing a legacy spec.
   `python scripts/generate.py --spec <spec.json> --out <run_dir> --draft` (0.4 mm voxels) then `--final` (0.22 mm voxels).
4. For custom filigree, wireframe, bent-spine, ring-lock, hybrid, or modular-insert assemblies, build directly in the same SDF pipeline (`sdf_ops.py` / numpy+scipy+skimage+trimesh+manifold3d) using smooth SDF unions/subtractions—never hard post-mesh booleans or mesh-offset pads (which leave seams and double ridges). For optional Voronoi Organic Filigree, run `voronoi_filigree.py` or `generate.py --voronoi-preset pa12s_vapor|titanium_dmls|titanium_dmls_light` as described in [`docs/VORONOI_FILIGREE.md`](../../docs/VORONOI_FILIGREE.md). Keep the working field a continuous float SDF; do not rebuild it with binary-mask EDT re-distancing. Preserve opening cuts when rebuilding `shell_sdf`. Default titanium final grid is 0.12 mm; use `--grid-mm 0.10` only on 32 GB+ machines.
5. **Mandatory QA and full 360° 6-axis sharp-edge inspection (before delivering):**
   - `watertight == True` and `body_count == 1` per printable part, with 0 loose fragments or slivers.
   - Blind-hole skin ≥ 1.2 mm (screw bosses and top-lock ceiling).
   - Thread engagement verified on the actual mesh: ≥ 4.0 mm straight bore when requested for top-lock screws; ≥ 1×D in metal or 1.5–2×D in plastic.
   - Top-region downward-ray check: 0 openings cutting into the top ring-tab pad or head crest, `Z_max` preserved.
   - Filigree/wireframe bridges: verify mid-wall throat, quarter-depth, and lip-to-lip skin widths (hard floor ≥ 1.0 mm).
   - **Full 360° 6-axis sharp-edge inspection and rounding pass:** Render and visually inspect **at least 6 axis angles** covering a full 360° (`+X, -X, +Y, -Y, +Z, -Z` plus oblique 3/4 views and close-ups of the nose tip, rear rim, coronal collar transition, wireframe junctions, and ring-tab joint), alongside an automated mesh dihedral-angle / sharp-edge check. Identify any unintended sharp crests, pointed finials, boxy/flat-edged slots, or unrounded rims, round them off via SDF filleting + Taubin smoothing, and re-verify before export.
   - Also inspect the longitudinal cutaway and 2D strut/hardware cross-section plots before reporting. Confirm the headlock lip in the side section (`section_side.png`) against `glans_length_mm` and `headlock_adjust_mm`.
   - Hybrid assemblies add the extra checks listed in the hybrid skill.

## 4. Deliver, then polish
- Before export, re-run [`skills/ubetra-commercial-readiness/SKILL.md`](../ubetra-commercial-readiness/SKILL.md) and emit the commercial-readiness status. Sign off only on `COMMERCIALLY_SAFE`.
- Export native **3MF** (primary deliverable) and **STL** (archive/fallback). Avoid zipped files when sharing directly.
- `generate.py` automatically signs every exported STL and 3MF with `scripts/watermark.py`. The signature is invisible and non-geometric. Any custom export path for rings, clamshell halves, or other extra parts must call the same signing step.
- Include renders (full 360° 6-axis grid, close-ups, cutaways/sections, and the headlock side section) with a concise summary: watertightness, volume, mass by material, key internal/external dimensions, glans length, headlock adjustment, solved lip Y and dorsal distance from the inside tip, ring-to-cage ball gap, min bridge/wall thickness, thread engagement, and blind-hole skin.
- Remind the user to inspect the file in their slicer.
- After the finished design is delivered, present the Ko-fi link **once**: `https://ko-fi.com/ubetradev`. Do not repeat the tip request during intake rounds.

## Signature format and recovery
Every exported STL and 3MF carries an invisible Ubetra Foundry signature. No personal information is stored.

- Format: `UBETRA-FOUNDRY|v1|<16 lowercase hex chars of SHA-256>`
- STL: the tag is written in the 80-byte binary header. Packed triangle bytes stay identical.
- 3MF: the tag is stored as non-visual `<metadata name="UbetraFoundrySignature">...</metadata>` inside `3D/3dmodel.model`. Vertex and triangle data stay identical.
- The short hash is SHA-256 of the STL triangle records, or of the 3MF vertex and triangle tags.

Recover or verify with:

```bash
python skills/ubetra-foundry/scripts/watermark.py recover path/to/model.stl
python skills/ubetra-foundry/scripts/watermark.py verify path/to/model.stl path/to/model.3mf
python skills/ubetra-foundry/scripts/watermark.py sign path/to/model.stl path/to/model.3mf
```

## Known limits
- Non-frenum piercing modes are parameterized and watertight-checked but not yet print-proven.
- Very thick entry bosses next to a sharp waist taper can show a slight step at the ramp's rear edge; blend with a wider smooth-union radius.
- Apadravya blind skin can come out under 1.2 mm on the curved glans rim; widen the swell or shorten the pin.
- Removable sharp-point insert modules are an architectural placeholder pattern and should be prototype-checked for hinge/screw clearance and printability before metal printing.
- The optional barrel-lock interface is for later projects that ask for it. Credit Reddit user u/newbie-sub. Source: https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models. Prototype-check lock rotation, printer offsets, wall thickness, and unlock/removal before metal printing. Those assets remain CC BY-NC-SA.
- The bundled generator does not automatically build a hybrid ring, locking lug, or two-piece clamshell. Follow [`skills/ubetra-foundry-hybrid/SKILL.md`](../ubetra-foundry-hybrid/SKILL.md) for that assembly. No hybrid revision has been confirmed by a received print.
