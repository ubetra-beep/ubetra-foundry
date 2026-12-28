# cagegen — Parametric SDF Chastity Cage Generator

A standalone, 100% analytic Signed Distance Field (SDF) generator for custom 3D-printable chastity cages driven by anatomy measurements, coverage length, and piercing geometry. Zero dependency on baked base meshes or external SDF caches.

## Pipeline
1. **Analytic Body SDF (`body.py` + `headlock.py`)**: Smooth C¹/C² `PchipInterpolator` loft across rear sleeve (superellipse with rolled slanted rim), coronal waist constriction, glans dome, optional ventral piercing trough, 3D front opening (`rounded_rect` / `stadium` / `cat_eye`), and optional ventral viewing/drain window. The waist / headlock lip is placed from `glans_length_mm` and `headlock_adjust_mm` by measuring dorsal arc length backward from the inner tip.
2. **Piercing Engine (`piercing.py`)**:
   - Conforming smooth-ramped entry boss via gradient-gated normal offset (zero overhang fins).
   - Rim-checked gradient-gated C² compact-support smooth outer swell on blind far walls (guarantees ≥ `target_min_skin_mm` behind the entire blind bottom rim with no double ridge).
   - All holes (counterbore, tap-drill bore, blind/through far hole) cut directly in the SDF with circular rounded intersection (`iround`) and rounded union (`uround`) for smooth, material-removal-only fillets.
3. **Manifold Extraction (`generate.py`)**: `skimage.measure.marching_cubes` → `manifold3d` single-body decomposition + `simplify(2e-3)` → watertight 3MF + STL (STL automatically omitted if >25 MB).
4. **Automated QA (`qa.py`)**: Watertightness, body count, volume, mass by material (Ti-6Al-4V, PA12, 316L), global & piercing-zone wall thickness, blind-hole skin thickness, full/partial thread engagement count (bore length ÷ pitch), measured hole diameters, and fillet curvature check → `report.json`.
5. **Headless VTK Renders (`render.py`)**: 12-view numbered multi-angle grid (`grid.png`) + 6-view piercing/fillet close-ups with virtual screw axis sections (`closeups.png`).

## Supported Piercing Modes

| Mode | Status | Geometry |
| :--- | :--- | :--- |
| `frenum` | **Proven / battle-tested** (v5.13 architecture) | Lateral bolt (+X) under coronal waist, smooth-ramped entry boss + counterbore + tap-drill bore, blind (with smooth C² outer swell) or through far wall, optional ventral trough & cat-eye window |
| `ampallang` | Newly parameterized | Horizontal through-glans lateral bolt (+X) with entry boss, filleted holes, blind/through far wall |
| `apadravya` | Newly parameterized | Vertical through-glans pin (dorsal +Z to ventral -Z, or flipped) with entry boss, filleted holes, blind/through far wall |
| `pa` / `prince_albert` | Newly parameterized | Ventral-to-meatus single-wall pin entering from -Z at configurable forward tilt |
| `reverse_pa` | Newly parameterized | Dorsal-to-meatus single-wall pin entering from +Z at configurable forward tilt |
| `none` | Newly parameterized | Ring-only / no piercing, optional dorsal rear ring-bar mounting pad with 2 pilot holes |

## Quick Start

Uses the existing venv at `/workspace/toybuilder/cage/venv`:

```bash
# Fast draft (~1 min incl. renders, 0.40 mm voxels) for shape & proportion check
/workspace/toybuilder/cage/venv/bin/python /workspace/toybuilder/cagegen/generate.py \
  --spec /workspace/toybuilder/cagegen/presets/example_frenum.json \
  --out /workspace/toybuilder/cagegen/out_draft --draft

# Final print-ready build (~90 s incl. renders, 0.22 mm voxels)
/workspace/toybuilder/cage/venv/bin/python /workspace/toybuilder/cagegen/generate.py \
  --spec /workspace/toybuilder/cagegen/presets/example_frenum.json \
  --out /workspace/toybuilder/cagegen/out_final --final
```

See `schema.json` for the complete JSON input specification and `presets/` for ready-to-edit examples. Print placement without meshing:

```bash
python skills/ubetra-foundry/scripts/headlock.py --spec skills/ubetra-foundry/scripts/presets/example_frenum.json
```

Integrator notes for the two headlock controls: [`docs/HEADLOCK_CONTROLS.md`](../../../docs/HEADLOCK_CONTROLS.md).
