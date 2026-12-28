# Celtic ringed cage example

Watertight reference meshes for a ringed Celtic wireframe cage. This is the shareable example. A later personal cage is more refined and is not included here.

## Test Prompt

```text
Use ubetra-foundry to design an ornate Celtic wireframe cage with a 20° downward bend, a 47.6 mm oval ball-trap ring, and a two-screw M4 security top lock (4 mm+ thread contact) for Ti-6Al-4V:
- Coverage length: 68 mm top / 60 mm bottom
- Rear shaft entrance: 36 × 32 mm
- Coronal neck-down: 29 × 26 mm (63° headlock)
- Internal head: 35 × 32 mm
- Glans length: 25 mm (tip to corona along the top)
- Headlock adjustment: 0 mm (+ toward tip, − toward base)
```

The same brief is Round 1–2 of [`docs/AGENT_INTAKE_SCRIPT.md`](../../docs/AGENT_INTAKE_SCRIPT.md). Generate a matching spec with:

```bash
python3 skills/ubetra-foundry/scripts/intake_wizard.py \
  --non-interactive --preset celtic-ringed --out spec.json
```

## Files

| File | Role |
| :--- | :--- |
| `celtic_cage_v2.stl` | Cage body, Celtic wireframe, two blind M4 bosses |
| `celtic_ring_v2_47_6_oval.stl` | 47.6 mm oval ball-trap ring with top lock tab |
| `measure_celtic_v2.json` | Verified dimensions, volumes, and mass |

Both STLs are watertight, single-body meshes.

## Hardware BOM

- 2× M4×8 mm button-head pin-Torx security screws
- Cage bosses: Ø3.30 mm blind tap bores, 5.75 mm straight thread engagement
- Blind ceiling skin: ≥ 1.75 mm above the inner cavity
- Ring tab: Ø4.24 mm clearance holes with Ø7.90 mm counterbores for the button heads
- Screw center spacing: 10.2 mm

## Key verified dimensions

From `measure_celtic_v2.json` (0.22 mm voxels):

| Feature | Measured |
| :--- | :--- |
| Downward bend | 20.0° |
| Rear bevel | 13.22° |
| Dorsal / ventral wall length | 68.67 mm / 60.43 mm |
| Rear entrance ID | 36.28 × 31.66 mm |
| Coronal waist ID | 29.00 × 26.30 mm |
| Internal head ID | 35.29 × 32.30 mm |
| Headlock transition (design) | 63.1° |
| Front tip opening | 13.74 mm |
| Wireframe bar minor diameter | 2.23 mm min, 2.40 mm median (2.50 mm design) |
| Oval ring inner W × H | 51.06 × 44.11 mm |
| Equivalent round ID | 47.64 mm (design 47.6 mm) |
| Ring section | 8.27 mm axial × 6.20 mm radial |
| Underside ball gap (3D min) | 13.15 mm |
| Mating clearance, ring tab to cage | 0.33 mm |

## Mass by material

Volumes: cage 11205.2 mm³, ring 8768.3 mm³, combined 19973.5 mm³.

| Material | Density | Cage | Ring | Combined |
| :--- | :--- | ---: | ---: | ---: |
| `PA12` | 1.01 g/cm³ | 11.32 g | 8.86 g | 20.17 g |
| `PA12 S` | 0.98 g/cm³ | 10.98 g | 8.59 g | 19.57 g |
| `316L Stainless` | 7.99 g/cm³ | 89.53 g | 70.06 g | 159.59 g |
| `Ti-6Al-4V Titanium` | 4.43 g/cm³ | 49.64 g | 38.84 g | 88.48 g |

`PA12 S` masses are volume × 0.98 g/cm³. The JSON records PA12, 316L, and Ti-6Al-4V directly.

Inspect the STLs in a slicer before print. Metal bosses in this example use the Ø3.30 mm tap drill; a PA12 or PA12 S print of the same shape needs Ø4.1 mm insert bores instead.
