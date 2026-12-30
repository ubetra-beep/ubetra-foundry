---
name: ubetra-foundry-ringed
aliases: [ringed-cage, ball-trap-cage]
description: Use after Ubetra Foundry intake selects a ringed cage with a base or ball-trap ring and the two-screw M4 top lock. Construction, ring geometry, shell styles, and ringed-specific rules. Shared intake, materials, QA, watermarking, and delivery stay in ubetra-foundry.
---

# Ubetra Foundry — Ringed Cage

Load [`skills/ubetra-foundry/SKILL.md`](../ubetra-foundry/SKILL.md) first, then [`skills/ubetra-commercial-readiness/SKILL.md`](../ubetra-commercial-readiness/SKILL.md). This skill covers only the ringed construction path. Materials, the SDF pipeline, QA, watermarking, delivery, the optional barrel lock, and the Ko-fi close stay in the shared skill.

A ringed cage is a cage plus a base or ball-trap ring, held by the two-screw M4 top lock.

A worked example lives in [`examples/celtic-ringed-cage/`](../../examples/celtic-ringed-cage/).

## When to use this skill

Use this skill when intake records cage type `ringed`, or when retention is a ball-trap base ring with the two-screw M4 security top lock.

Do not use this skill for a piercing-only ringless cage, or for a hybrid assembly whose ring is a separate curved part captured by a two-piece clamshell.

## Inputs

Collect everything needed for the cage, plus:

- Glans length (`anatomy.glans_length_mm`) and headlock adjustment (`anatomy.headlock_adjust_mm`). Ringed cages use these directly, the same way a ringless cage does.
- Ring size(s) and style. If they are omitted, ask before building the ring.
- Bend angle: 15–25° downward when the cage is curved.
- Top and bottom coverage lengths.

Ring sizes, styles, and the mandatory ring prompt are in the shared skill. Keep overall coverage length and the front tip fixed. Place the headlock lip by walking backward from the frontmost inside tip by `glans_length_mm + headlock_adjust_mm` along the overall cage bend. Credit: tdfun suggested the glans-length headlock control. Full placement rules stay in [`skills/ubetra-foundry/SKILL.md`](../ubetra-foundry/SKILL.md).

## Construction sequence

1. Build the cage as in the ringless skill, including headlock placement from `glans_length_mm` and `headlock_adjust_mm`, but with a downward bend and **no piercing lock** unless one is requested.
2. **Longer top than bottom.** When a ring-locked cage angles downward, extend the dorsal (top) wall further back toward the ring than the ventral (bottom) wall. The rear entrance plane becomes angled rather than perpendicular. This opens an underside ring-to-cage ball gap, typically about 8–12 mm depending on anatomy and ring style, so the scrotum and perineal skin are not pinched. This rule is not required on a ringless device.
3. Build the ring as a closed loop with a wide, generously rounded body-facing cross-section: stadium/pill or contoured D-shape, about 7.5–9 mm axial width × 5.5–7 mm radial thickness. Give every inner and body-facing edge a full semicircular or large-radius fillet. Relieve the rear inner edge slightly. Never use thin wire rings or sharp-cornered flat bands. Rings must not create pressure points.
4. Add a top mounting tab on the ring that extends forward onto a solid, low-profile top pad on the cage. Blend the tab into the ring with generous fillets.
5. Two M4 security screws pass through recessed counterbores in the ring tab into blind top bosses in the cage. Each screw needs at least 4.0 mm of straight thread engagement and at least 1.2 mm of ceiling skin above the cavity. Mating faces get 0.20–0.25 mm assembly clearance. Trim the tab underside by the cage offset plus the mating clearance, and re-check after smoothing.
6. Add a raised top spine if needed so the blind bores reach 4 mm engagement.

`generate.py` builds standard solid and piercing cages. A ringed Celtic or other custom ring-lock assembly is built in the same SDF pipeline; it is not a one-command `generate.py` hybrid or ring export.

## Example ringed Celtic values

These values come from the repository example. They are measurements of that cage, not universal defaults.

| Feature | Measured |
| :--- | :--- |
| Downward bend | 20.0° |
| Rear bevel | 13.22° |
| Dorsal / ventral wall length | 68.67 mm / 60.43 mm |
| Oval ring inner W × H | 51.06 × 44.11 mm |
| Equivalent round ID | 47.64 mm |
| Ring section | 8.27 mm axial × 6.20 mm radial |
| Underside ball gap | 13.15 mm |
| Tab-to-cage clearance | 0.33 mm |
| Screw spacing | 10.2 mm |

## Shell styles

- **Solid:** smooth interior, no narrowing.
- **Titanium filigree:** solid narrow neck plus an extended coronal-lip band (about 16 mm solid span, centered on the solved headlock lip). Half-wall semicircular edge rounding (`R ≈ 0.5 × local wall`, capped about 1.1 mm). Bridge hard minimum 1.0 mm, target 1.5–2.3 mm. Full half-wall rounding on both inner and outer skins, about 1.0 mm in-plane corner rounding, and volume-preserving Taubin smoothing so every strut has a pill or stadium cross-section.
- **Celtic wireframe:** rounded interlaced bars (target at least 1.5 mm, floor 1.0 mm) joined to solid bands. No flat-sided slots or pointed finials. Every bar junction and collar transition stays fully rounded.
- **Solid keep-out zones:** top rear ring pad, top head crest, rear entrance rim, front tip border, drainage slot border, and screw bosses.
- **Voronoi Organic Filigree (optional):** organic open-cell shell from [`docs/VORONOI_FILIGREE.md`](../../docs/VORONOI_FILIGREE.md). Use `pa12s_vapor` for PA12 / PA12 S, `titanium_dmls` for titanium, and `titanium_dmls_light` for minimum-mass titanium. Keep the same solid keep-out zones, including the top lock pad and screw bosses. Keep nose and rear rims flush and symmetrically rounded, with no raised lip beads.

## Hardware

Default ring-lock hardware stays the two-screw M4 security top lock. Offer the optional barrel lock only for a later project that asks for a barrel lock instead of a security screw. Keep the credit, source, and CC BY-NC-SA terms from the shared skill. The barrel lock is not part of the current ringed design.

## QA and delivery

Run the shared QA, watermark, 3MF-first delivery, and Ko-fi close from [`skills/ubetra-foundry/SKILL.md`](../ubetra-foundry/SKILL.md). Sign the ring with the same watermark step used for the cage. Confirm the headlock lip against `glans_length_mm` and `headlock_adjust_mm`. Report the ring-to-cage ball gap, tab-to-cage clearance, thread engagement, and blind-hole skin.
