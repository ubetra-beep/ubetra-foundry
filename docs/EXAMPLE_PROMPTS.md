# Example prompts

Copy-paste templates for Ubetra Foundry. The skill enforces ergonomic defaults, keep-out zones, thread engagement, blind-hole skin, and 360° QA. Leave those rules out of the prompt. Collect missing measurements with [`AGENT_INTAKE_SCRIPT.md`](AGENT_INTAKE_SCRIPT.md). Load [`skills/ubetra-foundry/SKILL.md`](../skills/ubetra-foundry/SKILL.md) and [`skills/ubetra-commercial-readiness/SKILL.md`](../skills/ubetra-commercial-readiness/SKILL.md) at intake and before export. After the cage type is chosen, also load the matching type skill. Designs come from a functional brief, own-body photos, and measurements — not from copying a commercial product. The ringed Celtic meshes for Prompt 1 live in [`examples/celtic-ringed-cage/`](../examples/celtic-ringed-cage/). Supported materials: `PA12`, `PA12 S`, `316L Stainless`, `Ti-6Al-4V Titanium`.

## Prompt 1 (New Custom Cage + Ring)

This prompt is a ringed cage. Load `ubetra-foundry-ringed` after the shared entry skill.

```
Use `ubetra-foundry` and `ubetra-foundry-ringed` to design an ornate Celtic wireframe cage with a 20° downward bend, a 47.6 mm oval ball-trap ring, and a two-screw M4 top lock (4 mm+ thread contact) for Ti-6Al-4V:
- Coverage length: 68 mm top / 60 mm bottom
- Rear shaft entrance: 36 × 32 mm
- Glans length: 28 mm dorsal, tip to corona
- Headlock adjustment: 0 mm (positive moves the lip rearward)
- Coronal neck-down: 29 × 26 mm (63° headlock)
- Internal head: 35 × 32 mm
```

Credit: tdfun suggested the glans-length headlock control.

## Prompt 2 (Markup Revision)

Upload a screenshot of a render with the defects circled, then send:

```
Revise the current cage from this markup. Keep everything I didn't mark unchanged.
```

After the revision, re-verify 360° 6-axis views and dihedral angles before export.

## Prompt 1a (Optional Voronoi Organic Filigree)

Use this only when the brief asks for an organic, breathable cellular shell. Load the shared skill, the matching type skill, and [`docs/VORONOI_FILIGREE.md`](VORONOI_FILIGREE.md). PA12 / PA12 S uses `pa12s_vapor`. Ti-6Al-4V uses `titanium_dmls`, or `titanium_dmls_light` when the brief asks for minimum safe mass. Keep nose and rear rims flush and symmetrically rounded, with no raised lip beads.

```
Use `ubetra-foundry` to design a Voronoi Organic Filigree cage with a proven frenum piercing lock for PA12 S, preset pa12s_vapor:
- Coverage length: 68 mm
- Rear shaft entrance: 36 × 32 mm
- Glans length: 26 mm dorsal, tip to corona
- Headlock adjustment: 0 mm
- Coronal neck-down: 29 × 26 mm (63° headlock)
- Internal head: 35 × 32 mm
Keep rims, openings, and screw bosses solid. Require watertightness, one body, and zero enclosed voids.
```

For titanium, keep the same measurements, set material to `Ti-6Al-4V Titanium`, and use preset `titanium_dmls`. Use `titanium_dmls_light` only when the brief asks for the lightest safe titanium lattice.

## Prompt 1b (Ringless Frenum Cage)

```
Use `ubetra-foundry` and `ubetra-foundry-ringless` to design a solid cage with a proven frenum piercing lock for PA12:
- Coverage length: 68 mm
- Rear shaft entrance: 36 × 32 mm
- Glans length: 26 mm dorsal, tip to corona
- Headlock adjustment: 0 mm
- Coronal neck-down: 29 × 26 mm (63° headlock)
- Internal head: 35 × 32 mm
```

## Prompt 1c (Hybrid Cage)

The bundled generator does not automatically build the hybrid assembly. Follow the hybrid skill for the manual SDF construction. Screenshots of the latest revision are in [`media/hybrid/`](../media/hybrid/).

```
Use `ubetra-foundry` and `ubetra-foundry-hybrid` to design a hybrid cage for PA12:
- Inner cages: a finished ringless filigree cage, and a matching solid cage
- If building a new inner cage: glans length 26 mm dorsal, tip to corona; headlock adjustment 0 mm
- Ring: #3, 47.6 mm ID, Curved / Ergo
- Internal length: 80 mm
- Underside ball gap: 8 mm
- Ring-to-clamshell side gap: 3 mm
- Smooth two-piece clamshell, no spikes
```

## Prompt 3 (Removable Spiked Clamshell Addon)

This optional post-install addon is separate from the hybrid locking clamshell.

```
Add a removable two-piece bolted spiked clamshell around the finished cage. Install it only after the cage is seated and locked. Build the clamshell from the finished cage SDF with verified slide-in clearance and zero internal contact during installation.

- Protrusion depth: [mm] from the outer cage surface
- Minimum tip diameter: ≥ 1 mm
- Fasteners: external M3 or M4 machine screws through clevis/barrel lugs
- Keep the base cage interior smooth
```

Replace the bracketed protrusion depth with the requested value.

## Prompt 3b (Optional barrel lock, later projects)

Use only when a later project asks for a barrel lock instead of a security screw. Leave Prompt 1 and the current ringed, hybrid, and optional spiked-clamshell defaults unchanged.

```
For this later project, use the optional barrel lock instead of the default security screw.
Follow hardware/optional-barrel-lock/README.md.
Credit Reddit user u/newbie-sub.
Source: https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models
Keep Foundry wall thickness, rounded body-contact edges, and a removable locked assembly.
Those STEP files are CC BY-NC-SA and stay under that license.
```

## Prompt 4 (Commercial-readiness check)

```
Run ubetra-commercial-readiness on the current brief, references, and mesh. Report COMMERCIALLY_SAFE, NEEDS_ADJUSTMENTS, or NOT_PRODUCT_READY. List each flagged element, why it is an IP or commercial risk, and the concrete clean-room adjustment. Do not export unless the provenance checklist passes.
```

If the user asks to clone a commercial product from photos or a non-free 3D file, do not run Prompt 1. Emit `NOT_PRODUCT_READY` and ask for the functional need, own-body photos, and measurements.

## Prompt 5 (Studio Showcase Render)

```
From the finished STL meshes, generate a mirror-polished titanium studio render in Blender Cycles. Use a dark studio backdrop, a three-quarter hero camera, and a second 6-axis contact sheet. If a motion pass is requested, also produce a robotic wire-welding animation of the same cage.
```
