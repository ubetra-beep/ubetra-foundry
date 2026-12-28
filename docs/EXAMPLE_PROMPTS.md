# Example prompts

Copy-paste templates for Ubetra Foundry. The skill enforces ergonomic defaults, keep-out zones, thread engagement, blind-hole skin, and 360° QA. Leave those rules out of the prompt. Collect missing measurements with [`AGENT_INTAKE_SCRIPT.md`](AGENT_INTAKE_SCRIPT.md). Load [`skills/ubetra-commercial-readiness/SKILL.md`](../skills/ubetra-commercial-readiness/SKILL.md) at intake and before export. Designs come from a functional brief, own-body photos, and measurements — not from copying a commercial product. The ringed Celtic meshes for Prompt 1 live in [`examples/celtic-ringed-cage/`](../examples/celtic-ringed-cage/). Supported materials: `PA12`, `PA12 S`, `316L Stainless`, `Ti-6Al-4V Titanium`.

## Prompt 1 (New Custom Cage + Ring)

```
Use `ubetra-foundry` to design an ornate Celtic wireframe cage with a 20° downward bend, a 47.6 mm oval ball-trap ring, and a two-screw M4 top lock (4 mm+ thread contact) for Ti-6Al-4V:
- Coverage length: 68 mm top / 60 mm bottom
- Rear shaft entrance: 36 × 32 mm
- Coronal neck-down: 29 × 26 mm (63° headlock)
- Internal head: 35 × 32 mm
- Glans length: 25 mm (tip to corona along the top)
- Headlock adjustment: 0 mm (+ toward tip, − toward base)
```

## Prompt 1b (Headlock placement from glans length)

Use this when the wearer measurement for glans length is known, or when the lip needs a small shift without changing coverage length.

```
Keep coverage length and the front tip unchanged. Place the headlock from these two controls:
- Glans length: [mm] measured along the top from the tip back to the ridge behind the glans (corona)
- Headlock adjustment: [mm], default 0. Positive moves the lip toward the tip; negative moves it toward the base.
Measure backward from the inside of the front tip, following the dorsal curve if the cage bends downward. Move the solid headlock band with the lip. Report the resulting lip Y and dorsal arc, and show the side section. If the position does not fit, stop and say so; do not clamp it.
```

Replace the bracketed values. Details: [`HEADLOCK_CONTROLS.md`](HEADLOCK_CONTROLS.md).

## Prompt 2 (Markup Revision)

Upload a screenshot of a render with the defects circled, then send:

```
Revise the current cage from this markup. Keep everything I didn't mark unchanged.
```

After the revision, re-verify 360° 6-axis views and dihedral angles before export.

## Prompt 3 (Removable Spiked Clamshell Addon)

```
Add a removable two-piece bolted spiked clamshell around the finished cage. Install it only after the cage is seated and locked. Build the clamshell from the finished cage SDF with verified slide-in clearance and zero internal contact during installation.

- Protrusion depth: [mm] from the outer cage surface
- Minimum tip diameter: ≥ 1 mm
- Fasteners: external M3 or M4 machine screws through clevis/barrel lugs
- Keep the base cage interior smooth
```

Replace the bracketed protrusion depth with the requested value.

## Prompt 3b (Optional barrel lock, later projects)

Use only when a later project asks for a barrel lock instead of a security screw. Leave Prompt 1 and the current ring/clamshell defaults unchanged.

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
