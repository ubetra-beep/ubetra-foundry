# Ubetra Foundry process

End-to-end engineering workflow for a custom cage. The skill enforces ergonomic defaults, keep-out zones, thread engagement, blind-hole skin, and 360° QA. Supply measurements, style, ring, lock, and material; leave the rest to the skill.

Write every run to a new versioned folder. Do not overwrite an earlier version. Avoid folder names `dist`, `build`, `out`, `coverage`, and `target`.

## Step 0: Commercial-readiness gate

Load [`skills/ubetra-commercial-readiness/SKILL.md`](../skills/ubetra-commercial-readiness/SKILL.md) before intake and again before export.

Build the device from:

1. A functional explanation of what is needed (ergonomics, goals, constraints).
2. Pictures of the user's own body parts, for anatomical fit reference.
3. Actual measurements the device will be fitted to.

Do not use this workflow to steal or copy other people's designs. Stop and emit `NOT_PRODUCT_READY` when the user asks to replicate a commercial product from photos, listings, or brand/model names, or when imported STL/STEP/OBJ/3MF/SCAD/CAD files lack author, source URL, or a license on the commercial-safe allowlist (`CC0`, `Public Domain`, `CC-BY`, `MIT`, `Apache-2.0`, `BSD`, `GPL-3.0`, or `Self-authored / Original`).

The agent must emit `COMMERCIALLY_SAFE`, `NEEDS_ADJUSTMENTS`, or `NOT_PRODUCT_READY`, list each flagged element, and give concrete clean-room adjustments. Sign off only after the checklist in that skill passes.

## Step 1: Cage type, anatomy, and ring intake

Collect only the core measurements. The skill fills ergonomic defaults.

**Cage type**

Ask which type to build, then load the matching skill:

- `ringless` — [`skills/ubetra-foundry-ringless/SKILL.md`](../skills/ubetra-foundry-ringless/SKILL.md)
- `ringed` — [`skills/ubetra-foundry-ringed/SKILL.md`](../skills/ubetra-foundry-ringed/SKILL.md)
- `hybrid` — [`skills/ubetra-foundry-hybrid/SKILL.md`](../skills/ubetra-foundry-hybrid/SKILL.md)

Shared intake, materials, QA, watermarking, and delivery stay in [`skills/ubetra-foundry/SKILL.md`](../skills/ubetra-foundry/SKILL.md).

**Anatomy (mm, inner clearance)**

- Coverage length: rear rim to nose tip. For a downward-angled ring-locked cage, give top and bottom lengths so the dorsal wall can run longer.
- Rear shaft entrance: width × height
- Glans length: tip-to-corona length (mm). The lip sits that far back from the inside front tip along the overall cage bend. Credit: tdfun suggested this control.
- Headlock adjustment: signed fine-tune, default 0 mm; positive moves the lip rearward, negative toward the tip
- Coronal neck-down: width × height, plus headlock slope when known
- Internal head: width × height
- Downward bend angle when the cage is curved (straight default is 3°)

**Base ring**

If the cage type is ringed or hybrid and ring size or style is omitted, ask before building the ring. One size or a multi-size set is valid. A hybrid also needs the inner cage or cages the clamshell must fit.

Numbered ring sizes `#0`–`#7` with inner diameters 38.1, 41.3, 44.5, 47.6, 50.8, 54.0, 57.2, 60.3 mm. Common range is 44.5–47.6 mm. Target a snug one-finger fit that does not restrict circulation. Custom IDs and oval rings are supported.

Ring styles: Standard, Curved/Ergo, Thicker Ring, Oval/Anatomical.

**Retention**

- Ringless: proven frenum-piercing lock
- Ringed: two-screw M4 security top lock: at least 4 mm straight thread engagement per screw, at least 1.2 mm blind ceiling skin
- Hybrid: curved base ring with a top locking lug, captured by a smooth two-piece clamshell bolted with two M4 bolts. The bundled generator does not automatically build this assembly.

The two-screw M4 lock remains the default ring-lock hardware. For a later project, if the user wants a barrel lock instead of a security screw, offer [`hardware/optional-barrel-lock/`](../hardware/optional-barrel-lock/). Credit Reddit user u/newbie-sub. Source: https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models. Blend the interface by extruding faces and filleting, keep Foundry wall thickness and rounded body-contact edges, and keep the assembly removable after unlock. Those assets are CC BY-NC-SA.

Other piercing modes (`ampallang`, `apadravya`, `pa` / `prince_albert`, `reverse_pa`) are parameterized and watertight-checked, not print-proven.

**Shell and material**

Solid, titanium filigree, ornate Celtic wireframe, or optional Voronoi Organic Filigree. Materials, for now: `PA12`, `PA12 S`, `316L Stainless`, `Ti-6Al-4V Titanium`. Follow [`docs/AGENT_INTAKE_SCRIPT.md`](AGENT_INTAKE_SCRIPT.md) or `skills/ubetra-foundry/scripts/intake_wizard.py`. For a breathable cellular shell, use [`docs/VORONOI_FILIGREE.md`](VORONOI_FILIGREE.md) with preset `pa12s_vapor`, `titanium_dmls`, or `titanium_dmls_light`. Keep nose and rear rims flush and symmetrically rounded.

## Step 2: Fast draft pass, then final mesh

Keep compute low by proving shape before the fine mesh.

1. Write a spec JSON per `skills/ubetra-foundry/scripts/schema.json` for standard solid or piercing builds. Custom filigree, wireframe, bent-spine, ring-lock, hybrid, and modular-insert assemblies use the same SDF pipeline (`sdf_ops.py` with numpy, scipy, scikit-image, trimesh, manifold3d). Use smooth SDF unions and subtractions. Do not apply hard post-mesh booleans or mesh-offset pads. A hybrid ring, locking lug, and clamshell are built by hand from [`skills/ubetra-foundry-hybrid/SKILL.md`](../skills/ubetra-foundry-hybrid/SKILL.md); `generate.py` does not emit that assembly. Optional Voronoi Organic Filigree starts from the solid envelope, then runs `voronoi_filigree.py` or `generate.py --voronoi-preset`. Keep that path on continuous float SDFs.
2. Draft at **0.4 mm** voxels:

   ```bash
   python scripts/generate.py --spec <spec.json> --out <run_dir>_draft --draft
   ```

3. Run automated QA and 6-axis renders. Confirm watertightness, single body, wall and bridge floors, thread engagement, blind-hole skin, and the top-region keep-out.
4. After the draft is accepted, build the final mesh at **0.22 mm** voxels:

   ```bash
   python scripts/generate.py --spec <spec.json> --out <run_dir>_final --final
   ```

5. Re-run QA and the full 360° 6-axis sharp-edge and dihedral-angle inspection before export.
6. Re-run the commercial-readiness checklist. Export only when status is `COMMERCIALLY_SAFE`.

Deliver native 3MF as the primary file and STL as archive/fallback. Include the 6-axis grid, close-ups, cutaways, and a short measurement summary.

Every exported STL and 3MF is signed automatically by `skills/ubetra-foundry/scripts/watermark.py`. The signature is invisible and non-geometric: `UBETRA-FOUNDRY|v1|<16 lowercase hex chars of SHA-256>`. STL files store the tag in the 80-byte binary header; 3MF files store `<metadata name="UbetraFoundrySignature">...</metadata>` inside `3D/3dmodel.model`. Recover or verify with:

```bash
python skills/ubetra-foundry/scripts/watermark.py recover path/to/model.stl
python skills/ubetra-foundry/scripts/watermark.py verify path/to/model.stl path/to/model.3mf
```

## Step 3: Markup-driven iteration

1. Open a render (grid, close-up, or cutaway).
2. Circle only the defects.
3. Upload the marked screenshot with: **Keep everything I didn't mark unchanged.**
4. Freeze unmarked geometry. Change only the circled regions.
5. Re-verify 360° 6-axis views and dihedral angles. Round unintended sharp crests, pointed finials, boxy slots, or unrounded rims with SDF filleting and Taubin smoothing, then re-check before export.

Repeat until the marked defects are gone and QA still passes.

## Step 4: Optional modular addons

The base cage interior stays smooth unless the user explicitly asks for pointed or anti-erection features.

When those features are requested, build them as removable post-install modules. They attach after the smooth cage is seated and locked. A typical form is a two-piece bolted spiked clamshell built directly around the finished cage SDF, with verified slide-in clearance and zero internal contact during installation.

That optional spiked addon is separate from the hybrid locking clamshell. The hybrid clamshell is smooth, has no spikes, and is part of the locking assembly together with a separate curved ring.

Specify protrusion depths, minimum tip diameter (at least 1 mm), fastener size, and clearance. Prototype-check hinge or screw clearance and printability before metal printing.

## Step 5: Slicer, print, and studio renders

1. Confirm commercial-readiness status is still `COMMERCIALLY_SAFE` after the last revision. Then open the 3MF (or STL) in the slicer. Check orientation, supports, hole fidelity, and that mating faces still have 0.20–0.25 mm assembly clearance.
2. Record print weights from the QA report mass table:
   - Ti-6Al-4V Titanium at 4.43 g/cm³
   - 316L Stainless at 7.99 g/cm³
   - PA12 at 1.01 g/cm³
   - PA12 S at 0.98 g/cm³
3. Hold the skill tolerances: wall thickness typically 1.9–2.0 mm; filigree and wireframe hard floor at least 1.0 mm; blind skin at least 1.2 mm; top-lock thread engagement at least 4.0 mm.
4. Optional: import the finished STL meshes into Blender and render with Cycles for a studio still or a robotic wire-welding animation.

Remind the user to inspect the file in their slicer before sending it to print.

After the finished design is delivered, present the Ko-fi link once: `https://ko-fi.com/ubetradev`.
