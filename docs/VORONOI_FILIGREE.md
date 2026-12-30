# Voronoi Organic Filigree

Optional build path for an organic, breathable, glass-smooth cellular cage or shell. Use it when the wearer wants an open Voronoi lattice instead of a solid wall, a regular titanium filigree, or a Celtic wireframe.

The path works on any solid envelope / cavity SDF pair, or on a watertight mesh. It is not a replacement for the standard solid generator. Keep rims, openings, and lock or screw bosses solid.

## When to choose it

Choose **Voronoi Organic Filigree** when:

- The brief asks for an organic cellular look with through-pores for air and cleaning.
- The part must stay one watertight body with a single continuous air volume so powder can escape.
- Rims, openings, and hardware bosses must stay glass-smooth, with no Voronoi scallops and no raised lip beads.

Stay with **Solid**, **Titanium Filigree / Organic Lattice**, or **Ornate / Celtic Wireframe** when the brief wants a closed wall, a regular strut lattice, or interlaced bars.

## Process presets

Three first-class presets live in `skills/ubetra-foundry/scripts/voronoi_presets.py`.

| Preset | Process | Working grid | Cell spacing | Strut target / floor | Through-pore target | Finish notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `pa12s_vapor` | HP MJF PA12 S + vapor smoothing | 0.12 mm | ~4.45 mm | 1.6–1.8 mm / ≥ 1.2 mm | ~1.5–4.0 mm, median ~2.7 mm, none below 0.8–1.0 mm | Leave 0.05–0.10 mm extra on functional bores before vapor smoothing. Fill blind cups below 1.0 mm. |
| `titanium_dmls` | DMLS Ti-6Al-4V (4.43 g/cm³) + surface polishing | 0.12 mm default; `--grid-mm 0.10` on 32 GB+ machines | ~2.55 mm | 0.9–1.2 mm / ≥ 0.8 mm | ~0.8–2.5 mm, median ~1.4–1.8 mm | Smaller pores stay open for powder evacuation and polishing-media flow. Deburr, then tumble, media-blast, or electropolish. |
| `titanium_dmls_light` | Minimum-mass DMLS Ti-6Al-4V | 0.12 mm default; `--grid-mm 0.10` on 32 GB+ machines | ~4.2 mm open cell; ~2.6 mm in pressure zones | 0.9–1.0 mm / ≥ 0.80 mm | ~0.9–3.8 mm | Zero external wall thickening and zero raised lip beads. Use when the brief asks for the lightest safe titanium lattice. |

`PA12` uses `pa12s_vapor`. `316L Stainless` uses the `titanium_dmls` geometry preset unless a custom override is supplied. Titanium is stiffer, prints smaller holes cleanly, and uses a narrower rim-fade margin than PA12 S.

The default `titanium_dmls` final grid is **0.12 mm** so a full cage fits in 16 GB RAM. Pass `--grid-mm 0.10` only on 32 GB+ machines.

All presets keep:

- Continuous float SDFs for the whole run. Do not rebuild the working field by thresholding to a binary mask and running an EDT.
- Pre-cut openings, including a nose slot and the rear entrance, through smoothing and `shell_sdf` reconstruction. A rebuild from `max(outer_sdf, -cavity_sdf)` alone is not allowed to seal those cuts.
- Cubic spline resampling onto the working grid.
- Site pruning plus a smoothstep fade-to-solid across rims, openings, and lock or screw bosses.
- Flush rims: default `lip_bead_mm` is `0.0`. Do not add raised internal or external beads on the nose opening or rear entrance.
- Symmetric bullnose rounding on both the inside and outside edges of entrances and nose openings. A 90° inner corner is not acceptable. Smooth local wall thickening near a rim is allowed only when it stays flush, with no lip or step.
- Tight keep-out fade so solid bosses do not balloon beyond the keep-out radius.
- Optional graded site spacing: finer near rims, thin walls, and specified pressure zones; wider in open areas. `titanium_dmls_light` enables this by default. Other presets stay uniform unless `--graded-spacing` or a spacing field is supplied.
- Optional fastener / lock bore cuts (cylinder plus optional counterbore or pocket) applied after Voronoi field evaluation so the bore walls stay clean.
- Continuous Gaussian fill of shallow blind pockets below the preset minimum.
- Non-shrinking Taubin fairing (40 passes, 0.50 / −0.52), manifold quadric simplification, and a short Taubin polish.
- Zero enclosed voids.

## Pipeline

1. Start from `outer_sdf` (negative inside the outer hull) and `cavity_sdf` (negative inside the cavity), matching the Foundry body builder. Keep the original opened `shell_sdf` when it already contains nose, rear, or window cuts.
2. Resample those float fields onto the preset working grid with cubic splines.
3. Lightly Gaussian-smooth the continuous base fields. Rebuild the closed envelope, then re-apply the preserved opening cuts and a symmetric rim fillet. Do not threshold the fields.
4. Place Poisson-disk sites on the wall mid-surface, Lloyd-relax them, then prune sites near rims, openings, and bosses. Graded spacing may tighten the disk radius near pressure zones.
5. Evaluate a smooth open-cell Voronoi wall SDF and intersect it with the opened envelope.
6. Fade the Voronoi cut to solid across rims and keep-outs so lips stay smooth and flush.
7. Round entrance and nose rims with the same bullnose on the inner and outer edges. Do not add a proud bead.
8. Apply optional bore cuts, then fill shallow blind dimples by subtracting a Gaussian bump from the continuous field.
9. Marching cubes, keep the largest shell, Taubin-fair, simplify, and polish.
10. Run Voronoi QA: watertightness, single body, zero enclosed voids, through-pore vs blind-pocket classification, exact counts below the hard minimum and above the maximum cap, strut thickness, and dihedral smoothness.

## CLI

Demo shell:

```bash
python skills/ubetra-foundry/scripts/voronoi_filigree.py \
  --preset pa12s_vapor --demo-shell --quality draft --out voronoi_pa12_v1

python skills/ubetra-foundry/scripts/voronoi_filigree.py \
  --preset titanium_dmls --demo-shell --quality draft --out voronoi_ti_v1

python skills/ubetra-foundry/scripts/voronoi_filigree.py \
  --preset titanium_dmls_light --demo-shell --quality draft --out voronoi_ti_light_v1
```

Envelope NPZ (`xs`, `ys`, `zs`, `grid_mm`, `outer_sdf`, `cavity_sdf`, optional `shell_sdf`, `opening_sdf`, `keepout_sdf`, `spacing_grade_sdf`):

```bash
python skills/ubetra-foundry/scripts/voronoi_filigree.py \
  --preset pa12s_vapor --sdf-npz envelope.npz --quality final --out cage_voronoi_v1
```

Watertight mesh:

```bash
python skills/ubetra-foundry/scripts/voronoi_filigree.py \
  --preset titanium_dmls --mesh solid_shell.stl --quality final --out cage_voronoi_ti_v1
```

Fine titanium grid on a 32 GB+ machine:

```bash
python skills/ubetra-foundry/scripts/voronoi_filigree.py \
  --preset titanium_dmls --sdf-npz envelope.npz --quality final --grid-mm 0.10 --out cage_voronoi_ti_fine_v1
```

Optional graded spacing and bore cuts:

```bash
python skills/ubetra-foundry/scripts/voronoi_filigree.py \
  --preset titanium_dmls --sdf-npz envelope.npz --quality final --graded-spacing \
  --bores-json bores.json --out cage_voronoi_ti_bores_v1
```

Each bore object may include `origin_mm`, `axis`, `diameter_mm`, optional `length_mm`, and optional `counterbore_diameter_mm` / `counterbore_depth_mm` or pocket equivalents.

From a Foundry spec, after the solid envelope exists:

```bash
python skills/ubetra-foundry/scripts/generate.py \
  --spec spec.json --out cage_voronoi_v1 --final --voronoi-preset pa12s_vapor
```

`--draft` uses the preset draft grid. `--final` uses the production working grid. You can also set `shell.voronoi_preset` in the spec JSON.

Quality modes: `smoke` (tests), `draft`, `final`. Write each run to a new versioned folder.

## QA gates

Before export, confirm:

- `watertight == True` and one body
- Zero enclosed voids; one continuous air volume for powder escape
- Through-pores and blind pockets classified separately from exterior air, cavity air, and opening air
- Exact counts of through-pores below the hard minimum and above the maximum cap, not only a boolean on the single smallest pore
- Through-pore diameters inside the preset band
- No remaining blind cups below the fill threshold
- Strut thickness at or above the preset floor
- Dihedral smoothness after Taubin fairing
- Solid, unscalloped, flush rims and bosses, with symmetric rounding and no raised bead
- Functional bores include the preset bore allowance
- Nose and rear openings remain open after smoothing and Voronoi generation

Draft and final QA fail when pore counts or bounds violate the preset limits. Then run the shared Foundry 360° 6-axis inspection, watermark, and 3MF-first delivery.

## Materials

| Material | Density | Voronoi preset |
| :--- | :--- | :--- |
| `PA12` | 1.01 g/cm³ | `pa12s_vapor` |
| `PA12 S` | 0.98 g/cm³ | `pa12s_vapor` |
| `316L Stainless` | 7.99 g/cm³ | `titanium_dmls` geometry, unless overridden |
| `Ti-6Al-4V Titanium` | 4.43 g/cm³ | `titanium_dmls`, or `titanium_dmls_light` when the brief asks for minimum safe mass |
