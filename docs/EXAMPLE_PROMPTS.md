# Example prompts

Copy-paste templates for Ubetra Foundry. The skill enforces ergonomic defaults, keep-out zones, thread engagement, blind-hole skin, and 360° QA. Leave those rules out of the prompt. Collect missing measurements with [`AGENT_INTAKE_SCRIPT.md`](AGENT_INTAKE_SCRIPT.md). The ringed Celtic meshes for Prompt 1 live in [`examples/celtic-ringed-cage/`](../examples/celtic-ringed-cage/). Supported materials: `PA12`, `PA12 S`, `316L Stainless`, `Ti-6Al-4V Titanium`.

## Prompt 1 (New Custom Cage + Ring)

```
Use `ubetra-foundry` to design an ornate Celtic wireframe cage with a 20° downward bend, a 47.6 mm oval ball-trap ring, and a two-screw M4 top lock (4 mm+ thread contact) for Ti-6Al-4V:
- Coverage length: 68 mm top / 60 mm bottom
- Rear shaft entrance: 36 × 32 mm
- Coronal neck-down: 29 × 26 mm (63° headlock)
- Internal head: 35 × 32 mm
```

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

## Prompt 4 (Studio Showcase Render)

```
From the finished STL meshes, generate a mirror-polished titanium studio render in Blender Cycles. Use a dark studio backdrop, a three-quarter hero camera, and a second 6-axis contact sheet. If a motion pass is requested, also produce a robotic wire-welding animation of the same cage.
```
