# Headlock controls

Two anatomy controls place the rounded headlock lip (the coronal waist constriction). Use them in the skill, in `generate.py` specs, and in any app that wraps this generator.

## Parameters

| JSON field | Meaning | Default |
| :--- | :--- | :--- |
| `anatomy.glans_length_mm` | Wearer measurement along the **top**, from the tip back to the ridge behind the glans (corona). | Required for new designs. If omitted, the generator uses `min(26, 0.38 × coverage length)` and records a warning. |
| `anatomy.headlock_adjust_mm` | Signed fine-tune of the lip. | `0` |

### Adjustment direction

- **Positive** `headlock_adjust_mm` moves the lip **forward toward the tip**. The chamber in front of the lip gets shorter.
- **Negative** `headlock_adjust_mm` moves the lip **backward toward the base**. That chamber gets longer.
- Typical fine-tune is a few millimetres. Values beyond about ±8 mm still run if they fit, with a warning.

Target dorsal arc from the inside of the front tip to the lip:

```
target_dorsal_arc_mm = glans_length_mm - headlock_adjust_mm
```

## Placement rules

1. Keep overall `coverage_length_mm` and the front tip fixed when these controls change.
2. Measure **backward from the inside of the cage front tip** (`coverage_length_mm - wall_thickness_mm`).
3. If the cage bends downward, follow the **downward bend** of the cage axis (the dorsal path length is longer than the straight Y gap).
4. Put the rounded lip at that arc station, then apply the adjustment.
5. Move the solid headlock band with the lip. The band is about 16 mm along the cage, centered on the lip. Filigree and wireframe keep-out zones use the same band.
6. Use this placement for ringless, ringed, and hybrid cages, and for solid, filigree, and wireframe styles. Custom SDF assemblies should call the same resolver (`body.resolve_headlock_placement` or `headlock.py`) so every export shares one geometry.
7. If the requested station does not fit (too close to the rear sleeve, the front opening, or the tip), `generate.py` exits with a **Headlock placement error**. It does not silently clamp the lip to 44% of the inner length.

## What the generator reports

Every `generate.py` run prints the placement and writes it to `report.json` under `headlock` / `body.headlock`:

- `headlock_y_mm` — lip station from the rear rim
- `headlock_dorsal_arc_from_inner_tip_mm` — measured dorsal arc, should match the target
- `headlock_from_inner_tip_y_mm` — straight Y gap to the inner tip
- `headlock_band_y_min_mm` / `headlock_band_y_max_mm`
- `warnings`

It also writes `headlock_section.png`, a side section of the exported mesh with the lip, band, glans peak, and inner tip marked.

Preview placement without meshing:

```bash
python skills/ubetra-foundry/scripts/headlock.py \
  --spec skills/ubetra-foundry/scripts/presets/example_frenum.json
```

## Piercing interaction

- Default **frenum** piercing sits at `headlock_y_mm - 3 mm`, so it follows a moved lip.
- Default ventral window sits at `headlock_y_mm - 4 mm`.
- An explicit `piercing.y_mm`, `dist_from_tip_mm`, or `dist_from_base_mm` stays where the spec put it. After moving the headlock, re-check that the hardware still sits in the intended zone. The generator warns when a frenum station is no longer under the lip, or when a tip-referenced piercing lands behind the lip.
- Tip-referenced piercings (`dist_from_tip_mm`) stay measured from the nose, which does not move when glans length changes.

## Compatibility

| Spec contents | Behavior |
| :--- | :--- |
| `glans_length_mm` present | New placement. `headlock_adjust_mm` defaults to 0. |
| `glans_length_mm` and `waist_y_mm` both present | Glans length wins. `waist_y_mm` is ignored and a warning is recorded. |
| only `waist_y_mm` | Legacy rear-rim waist station. Prefer migrating to glans length. |
| neither | Default glans length, new placement, warning. |

Older generator copies treated `glans_length_mm` as optional and only indirectly affected the waist, then silently clamped the waist at 44% of the inner length. That clamp is removed.

`waist_y_mm` on `example_frenum.json` was a legacy station. The preset now uses `glans_length_mm: 25` and `headlock_adjust_mm: 0`. Default frenum hardware follows the new lip.

## Integrating into another app

Send millimetres. Keep coverage length independent of glans length.

Minimal anatomy fragment:

```json
{
  "anatomy": {
    "coverage_length_mm": 68,
    "shaft_width_in_mm": 36,
    "shaft_height_in_mm": 32,
    "glans_width_in_mm": 35,
    "glans_height_in_mm": 32,
    "glans_length_mm": 25,
    "headlock_adjust_mm": 0,
    "downward_bend_deg": 20
  }
}
```

Suggested UI:

1. Numeric **Glans length (mm)** — help text: “Measure along the top from the tip back to the ridge behind the glans.”
2. Numeric **Headlock adjustment (mm)** — default 0, help text: “Positive moves the lip toward the tip; negative moves it toward the base.”
3. After preview or generate, show `headlock_y_mm` and `headlock_dorsal_arc_from_inner_tip_mm`, and the side-section image.
4. Surface generator errors verbatim when the lip does not fit. Do not clamp in the app.

Intake CLI flags: `--glans-length` and `--headlock-adjust`. The wizard writes `anatomy_mm.glans_length` and `anatomy_mm.headlock_adjust`; map those onto `anatomy.glans_length_mm` and `anatomy.headlock_adjust_mm` before calling `generate.py`.
