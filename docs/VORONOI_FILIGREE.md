# Voronoi Organic Filigree

Optional build path for an organic, breathable, glass-smooth cellular cage or shell. Use it when the wearer wants an open Voronoi lattice instead of a solid wall, a regular titanium filigree, or a Celtic wireframe.

The path works on any solid envelope / cavity SDF pair, or on a watertight mesh. It is not a replacement for the standard solid generator. Keep rims, openings, and lock or screw bosses solid.

## When to choose it

Choose **Voronoi Organic Filigree** when:

- The brief asks for an organic cellular look with through-pores for air and cleaning.
- The part must stay one watertight body with a single continuous air volume so powder can escape.
- Rims, openings, and hardware bosses must stay glass-smooth, with no Voronoi scallops on the lips.

Stay with **Solid**, **Titanium Filigree / Organic Lattice**, or **Ornate / Celtic Wireframe** when the brief wants a closed wall, a regular strut lattice, or interlaced bars.

## Process presets

Two first-class presets live in `skills/ubetra-foundry/scripts/voronoi_presets.py`.

| Preset | Process | Working grid | Cell spacing | Strut target / floor | Through-pore target | Finish notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `pa12s_vapor` | HP MJF PA12 S + vapor smoothing | 0.12 mm | ~4.45 mm | 1.6–1.8 mm / ≥ 1.2 mm | ~1.5–4.0 mm, median ~2.7 mm, none below 0.8–1.0 mm | Leave 0.05–0.10 mm extra on functional bores before vapor smoothing. Fill blind cups below 1.0 mm. |
| `titanium_dmls` | DMLS Ti-6Al-4V (4.43 g/cm³) + surface polishing | 0.10 mm | ~2.55 mm | 0.9–1.2 mm / ≥ 0.8 mm | ~0.8–2.5 mm, median ~1.4–1.8 mm | Smaller pores stay open for powder evacuation and polishing-media flow. Deburr, then tumble, media-blast, or electropolish. |

`PA12` uses `pa12s_vapor`. `316L Stainless` uses the `titanium_dmls` geometry preset unless a custom override is supplied. Titanium is stiffer, prints smaller holes cleanly, and uses a narrower rim-fade margin than PA12 S.

Both presets keep:

- Continuous float SDFs for the whole run. Do not rebuild the working field by thresholding to a binary mask and running an EDT.
- Cubic spline resampling onto the working grid.
- Site pruning plus a smoothstep fade-to-solid across rims, openings, and lock or screw bosses.
- Continuous Gaussian fill of shallow blind pockets below the preset minimum.
- Non-shrinking Taubin fairing (40 passes, 0.50 / −0.52), manifold quadric simplification, and a short Taubin polish.
- Zero enclosed voids.

## Pipeline

1. Start from `outer_sdf` (negative inside the outer hull) and `cavity_sdf` (negative inside the cavity), matching the Foundry body builder. The shell is `max(outer_sdf, -cavity_sdf)`.
2. Resample those float fields onto the preset working grid with cubic splines.
3. Lightly Gaussian-smooth the continuous base fields. Do not threshold them.
4. Place Poisson-disk sites on the wall mid-surface, Lloyd-relax them, then prune sites near rims, openings, and bosses.
5. Evaluate a smooth open-cell Voronoi wall SDF and intersect it with the envelope.
6. Fade the Voronoi cut to solid across rims and keep-outs so lips stay smooth.
7. Fill shallow blind dimples by subtracting a Gaussian bump from the continuous field.
8. Marching cubes, keep the largest shell, Taubin-fair, simplify, and polish.
9. Run Voronoi QA: watertightness, single body, zero enclosed voids, pore-diameter distribution, strut thickness, and dihedral smoothness.

## CLI

Demo shell:

```bash
python skills/ubetra-foundry/scripts/voronoi_filigree.py \
  --preset pa12s_vapor --demo-shell --quality draft --out voronoi_pa12_v1

python skills/ubetra-foundry/scripts/voronoi_filigree.py \
  --preset titanium_dmls --demo-shell --quality draft --out voronoi_ti_v1
```

Envelope NPZ (`xs`, `ys`, `zs`, `grid_mm`, `outer_sdf`, `cavity_sdf`, optional `shell_sdf`, `opening_sdf`, `keepout_sdf`):

```bash
python skills/ubetra-foundry/scripts/voronoi_filigree.py \
  --preset pa12s_vapor --sdf-npz envelope.npz --quality final --out cage_voronoi_v1
```

Watertight mesh:

```bash
python skills/ubetra-foundry/scripts/voronoi_filigree.py \
  --preset titanium_dmls --mesh solid_shell.stl --quality final --out cage_voronoi_ti_v1
```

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
- Through-pore diameters inside the preset band, with no pores below the hard minimum
- No remaining blind cups below the fill threshold
- Strut thickness at or above the preset floor
- Dihedral smoothness after Taubin fairing
- Solid, unscalloped rims and bosses
- Functional bores include the preset bore allowance

Then run the shared Foundry 360° 6-axis inspection, watermark, and 3MF-first delivery.

## Materials

| Material | Density | Voronoi preset |
| :--- | :--- | :--- |
| `PA12` | 1.01 g/cm³ | `pa12s_vapor` |
| `PA12 S` | 0.98 g/cm³ | `pa12s_vapor` |
| `316L Stainless` | 7.99 g/cm³ | `titanium_dmls` geometry, unless overridden |
| `Ti-6Al-4V Titanium` | 4.43 g/cm³ | `titanium_dmls` |
