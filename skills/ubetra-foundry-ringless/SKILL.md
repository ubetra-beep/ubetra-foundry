---
name: ubetra-foundry-ringless
aliases: [ringless-cage, piercing-locked-cage]
description: Use after Ubetra Foundry intake selects a ringless cage held by a piercing lock. Construction, piercing hardware, and ringless-specific rules. Shared intake, materials, QA, watermarking, and delivery stay in ubetra-foundry.
---

# Ubetra Foundry — Ringless Cage

Load [`skills/ubetra-foundry/SKILL.md`](../ubetra-foundry/SKILL.md) first, then [`skills/ubetra-commercial-readiness/SKILL.md`](../ubetra-commercial-readiness/SKILL.md). This skill covers only the ringless construction path. Materials, the SDF pipeline, QA, watermarking, delivery, the optional barrel lock, and the Ko-fi close stay in the shared skill.

A ringless cage is held by a piercing lock. There is no base ring.

## When to use this skill

Use this skill when intake records cage type `ringless`, or when retention is a piercing lock and no base ring is requested.

Do not use this skill for a cage locked by a base ring and two-screw top lock, or for a hybrid assembly of inner cage, curved ring, and two-piece clamshell.

## Inputs

Collect, or confirm defaults for:

- Coverage length (rear rim to nose tip)
- Rear shaft entrance width × height
- Glans length (`anatomy.glans_length_mm`): tip-to-corona length. Intake accepts 16–50 mm.
- Headlock adjustment (`anatomy.headlock_adjust_mm`): signed fine-tune, default 0, range ±6 mm. Positive moves the lip rearward; negative moves it toward the tip.
- Coronal neck-down width × height and headlock slope
- Internal head width × height
- Piercing type and location
- Front opening shape
- Material

Example baselines used by the generator: rear entrance about 36 × 32 mm, internal head about 35 × 32 mm, headlock slope about 63–64°, straight bend default 3°. Scale every example value to the user's own measurements.

Ringless cages use `anatomy.glans_length_mm` and `anatomy.headlock_adjust_mm` directly. Keep overall coverage length and the front tip fixed. Start at the frontmost inside tip and walk backward by `glans_length_mm + headlock_adjust_mm` along the overall cage bend. On a straight cage the lip Y is approximately `inside_tip_Y − glans_length_mm − headlock_adjust_mm`. `glans_length_mm + headlock_adjust_mm` must stay at least 14 mm, and the lip must remain at least 16 mm forward of the rear rim. Do not silently clamp an unfit request. Default frenum Y is 3 mm behind the solved lip and follows a moved headlock. Credit: tdfun suggested the glans-length headlock control. Full placement rules stay in [`skills/ubetra-foundry/SKILL.md`](../ubetra-foundry/SKILL.md).

## Construction sequence

1. Build the inner cavity as a smooth loft along Y: rear sleeve (superellipse section with a rolled, slanted rim), coronal waist constriction placed from `glans_length_mm` and `headlock_adjust_mm`, glans chamber, and domed front. Use smooth C1/C2 interpolation between sections.
2. Offset the cavity outward by the wall thickness to get the outer skin. Keep the interior smooth, with no ridges or bumps.
3. Cut the front tip opening and any drainage slot. Round every rim.
4. Add the piercing lock. Cut every hole directly in the SDF with rounded intersections: about 0.6–0.8 mm fillets at hole mouths, about 0.4 mm where the counterbore floor meets the bore, and a rounded blind-hole bottom.
5. For a standard solid or piercing build, `generate.py` can emit the cage from a spec JSON. Custom filigree or wireframe shells still use the same SDF pipeline described in the shared skill. Optional Voronoi Organic Filigree uses [`docs/VORONOI_FILIGREE.md`](../../docs/VORONOI_FILIGREE.md) with `pa12s_vapor`, `titanium_dmls`, or `titanium_dmls_light`. Keep the rear rim, front opening, headlock band, and piercing bosses solid. Round the entrance and nose opening on both the inside and outside edges, with no raised lip beads.

### Frenum lock (proven)

A lateral M4 bolt sits under the coronal waist. Default frenum Y is 3 mm behind the solved headlock lip.

- Recessed Ø6.0 × 2.1 mm button-head counterbore.
- The bolt passes through a Ø4.0 mm OD × 0.5 mm wall titanium tube (3.0 mm bore).
- Threaded side: Ø4.1 mm bore for an M4 1D wire insert (PA12) or Ø3.3 mm bore for direct M4×0.7 tapping (titanium, carbide pre-drill).
- Far side: a blind pocket with a flat bottom and at least 1.2 mm skin, or a through pocket if requested.
- The bolt threads sit only near the head and do not thread into the tube. The shank through the tube is about 2.9 mm.
- If the far-wall pocket would break through, close it with a remaining wall rather than redesigning the lock. A remaining wall of about 5 mm is acceptable.

### Other piercing modes

Ampallang, apadravya, PA, and reverse PA are parameterized and watertight-checked. They are not print-proven. Say so to the user.

### Front opening

Keep the default front opening unless the user asks otherwise. A raindrop shape (round bottom, tapering upward, at least 3 mm wide at the top) is an option only.

## Ringless-specific rules

- The longer-top-than-bottom rule used on downward ring-locked cages is not required on a ringless device.
- Keep the rear recess from flaring down. Keep the oval back-tube height constant until it ramps to the neck.
- Keep the head smooth, without bulbous spots.
- Skip the base-ring questions. A ringless cage has no ring.

## Hardware

Default hardware is the proven frenum lock: M4 button head, titanium tube Ø4.0 × 0.5 mm, and the material-matched insert or tap bore from the shared skill. The two-screw M4 top lock is the ringed default, not the ringless default. Offer the optional barrel lock only for a later project that asks for a barrel lock instead of a security screw, and keep the credit and CC BY-NC-SA terms in the shared skill.

## QA and delivery

Run the shared QA, watermark, 3MF-first delivery, and Ko-fi close from [`skills/ubetra-foundry/SKILL.md`](../ubetra-foundry/SKILL.md). Confirm the headlock lip in `section_side.png` against `glans_length_mm` and `headlock_adjust_mm`. Report that non-frenum piercing modes are parameterized and not print-proven.
