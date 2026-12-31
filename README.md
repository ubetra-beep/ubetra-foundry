# Ubetra Foundry

Companion hardware-design skill and process to **UBETRA**, tested with Grok Bot.

> Private early-access share for invited reviewers.

Ubetra Foundry is free and open-source. If you find this useful, tips are welcome:

**[Buy me a coffee on Ko-fi](https://ko-fi.com/ubetradev)**

## Showcase

[![Hybrid ring + clamshell assembly showcase](media/hybrid_assembly_v2.webp)](media/hybrid_assembly_v2.mp4)

*Hybrid ring + clamshell assembly: Ti piercing tube, M4 security bolt, ring, clamshell, 2x M4 security set screws. [Open full MP4 (`media/hybrid_assembly_v2.mp4`)](media/hybrid_assembly_v2.mp4).*

[![Voronoi growth cinematic](media/voronoi_growth_titanium.webp)](media/voronoi_growth_titanium.mp4)

*Voronoi growth cinematic: titanium Voronoi Organic Filigree (`--voronoi-preset titanium_dmls_light`) growing organically, rendered in Blender Cycles on a Colab GPU. [Open full MP4 (`media/voronoi_growth_titanium.mp4`)](media/voronoi_growth_titanium.mp4).*

Ubetra Foundry turns a short anatomy brief into print-ready cage geometry. Agents follow [`docs/AGENT_INTAKE_SCRIPT.md`](docs/AGENT_INTAKE_SCRIPT.md) (or `skills/ubetra-foundry/scripts/intake_wizard.py`) so a first watertight build can start from a few prompts. Designs are built from a functional brief, pictures of the user's own body parts, and measurements. [`skills/ubetra-commercial-readiness/SKILL.md`](skills/ubetra-commercial-readiness/SKILL.md) checks at intake and before export whether the output is commercially safe or not product-ready because of third-party IP risk. Currently supported materials: `PA12`, `PA12 S`, `316L Stainless`, and `Ti-6Al-4V Titanium`. Intake asks which cage type to build:

| Type | What it is | Skill |
| :--- | :--- | :--- |
| Ringless | Cage held by a piercing lock | [`skills/ubetra-foundry-ringless/SKILL.md`](skills/ubetra-foundry-ringless/SKILL.md) |
| Ringed | Cage plus base ring, held by the two-screw M4 top lock | [`skills/ubetra-foundry-ringed/SKILL.md`](skills/ubetra-foundry-ringed/SKILL.md) |
| Hybrid | Inner cage, separate curved base ring with a top locking lug, and a smooth two-piece clamshell | [`skills/ubetra-foundry-hybrid/SKILL.md`](skills/ubetra-foundry-hybrid/SKILL.md) |

[`skills/ubetra-foundry/SKILL.md`](skills/ubetra-foundry/SKILL.md) stays the shared entry point for intake, materials, QA, watermarking, and delivery. In two or three prompts the skills produce:

- Watertight 3MF/STL parametric cages in solid, titanium filigree, ornate Celtic wireframe, or optional Voronoi Organic Filigree
- Ergonomic pressure-point-free base rings (numbered sizes `#0`–`#7` with inner diameters `38.1 mm`–`60.3 mm`, round, Curved/Ergo, Thicker Ring, or Oval/Anatomical), with a longer dorsal wall on downward-angled ringed cages for an anti-pinch ball gap
- A proven frenum-piercing lock, or a two-screw M4 security top lock with at least 4 mm straight thread engagement and at least 1.2 mm blind ceiling skin
- A hybrid construction guide for a curved ring, locking lug, and smooth clamshell. The bundled generator does not automatically build that assembly. Reference screenshots are in [`media/hybrid/`](media/hybrid/).
- Automated 360° 6-axis sharp-edge and dihedral-angle QA before export
- Optional removable post-install modular addons, such as a two-piece bolted spiked clamshell with zero internal contact during installation. That optional spiked addon is separate from the hybrid locking clamshell.
- Optional barrel-lock hardware for later projects, when a user wants a barrel lock instead of a security screw: [`hardware/optional-barrel-lock/`](hardware/optional-barrel-lock/). Credit Reddit user u/newbie-sub. Source: https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models. Those assets are CC BY-NC-SA.

The bundled generator is an analytic signed-distance-field pipeline. Draft meshes use 0.4 mm voxels; final meshes use 0.22 mm voxels. Each run writes a new versioned folder, a QA report, and multi-angle renders. Hybrid rings and clamshells are built by hand in that same pipeline.

Optional **Voronoi Organic Filigree** builds an organic, breathable cellular cage or shell from a solid envelope. Use preset `pa12s_vapor` for HP MJF PA12 S with vapor smoothing, `titanium_dmls` for DMLS Ti-6Al-4V with surface polishing, or `titanium_dmls_light` for a minimum-mass titanium lattice. Nose and rear rims stay flush and symmetrically rounded, with no raised lip beads. The default titanium final grid is 0.12 mm; `--grid-mm 0.10` is for 32 GB+ machines. Details: [`docs/VORONOI_FILIGREE.md`](docs/VORONOI_FILIGREE.md).

## Quick Start (3 Prompts)

## How to point Grok Bot at this repo

Grok Bot is the primary way to use this repository. Cursor remains available as a local-agent path (see the install table below).

1. **Get access.** This repo is private. The owner invites you as a GitHub collaborator, and you accept that invitation.
2. **Open a chat with Grok Bot** and paste `https://github.com/ubetra-beep/ubetra-foundry`.
3. **Send this copy-paste setup prompt:**

   > Use the Ubetra Foundry skills in https://github.com/ubetra-beep/ubetra-foundry. Read README.md, then load skills/ubetra-foundry/SKILL.md and skills/ubetra-commercial-readiness/SKILL.md, and follow docs/AGENT_INTAKE_SCRIPT.md. After the cage type is chosen, also load skills/ubetra-foundry-ringless/SKILL.md, skills/ubetra-foundry-ringed/SKILL.md, or skills/ubetra-foundry-hybrid/SKILL.md. Save those skills so you can use them again, and keep the bundled generator scripts from skills/ubetra-foundry/scripts/ available. Do not change this repository.

4. **If Grok Bot asks to connect GitHub or grant access to the repo,** accept using the GitHub account that has collaborator access.
5. **Confirm** that Grok Bot loaded `skills/ubetra-foundry/SKILL.md` and `skills/ubetra-commercial-readiness/SKILL.md`, will follow `docs/AGENT_INTAKE_SCRIPT.md`, and will load the matching type skill after the cage type is chosen.
6. **Start a design** by answering the 3-round intake, or paste the starter prompt from [`examples/celtic-ringed-cage/README.md`](examples/celtic-ringed-cage/README.md):

   ```
   Use ubetra-foundry to design an ornate Celtic wireframe cage with a 20° downward bend, a 47.6 mm oval ball-trap ring, and a two-screw M4 security top lock (4 mm+ thread contact) for Ti-6Al-4V:
   - Coverage length: 68 mm top / 60 mm bottom
   - Rear shaft entrance: 36 × 32 mm
   - Glans length: 28 mm dorsal, tip to corona
   - Headlock adjustment: 0 mm
   - Coronal neck-down: 29 × 26 mm (63° headlock)
   - Internal head: 35 × 32 mm
   ```

7. **Answer the provenance gate, then the intake rounds:** functional need; own-body photos; measurements; material limited to `PA12`, `PA12 S`, `316L Stainless`, `Ti-6Al-4V Titanium`; style; hardware; ring size.
8. **Review draft renders,** request any revisions, and inspect the exported 3MF/STL in a slicer before printing.
9. **Future chats:** mention the saved skill with `/` or `@`, or paste the repo URL again.

If Grok Bot says it cannot find the repository, the GitHub account connected to Grok Bot does not have collaborator access to this private repo.

### 1. Install the skill

Copy `skills/ubetra-foundry/`, `skills/ubetra-foundry-ringless/`, `skills/ubetra-foundry-ringed/`, `skills/ubetra-foundry-hybrid/`, and `skills/ubetra-commercial-readiness/` into the skills directory used by your agent:

| Environment | Typical location |
| :--- | :--- |
| Grok Bot | The bot or project skills folder that Grok Bot loads for this workspace |
| Cursor | `.cursor/skills/ubetra-foundry/`, the three type-skill folders, and `.cursor/skills/ubetra-commercial-readiness/` in the project, or the user skills directory |
| Other agent frameworks | Any skills root the runtime scans for `SKILL.md` with YAML front matter |

The shared design skill name is `ubetra-foundry` (alias `parametric-chastity-cage`). The type skills are `ubetra-foundry-ringless`, `ubetra-foundry-ringed`, and `ubetra-foundry-hybrid`. The commercial-readiness skill name is `ubetra-commercial-readiness`. After install, the agent should load the shared design skill and the commercial-readiness skill, follow [`docs/AGENT_INTAKE_SCRIPT.md`](docs/AGENT_INTAKE_SCRIPT.md), load the matching type skill, and run the bundled scripts under `skills/ubetra-foundry/scripts/`. Skill index: [`skills/README.md`](skills/README.md).

Copy the scripts into a fresh working folder for each project. Write outputs to a new versioned directory; do not overwrite an earlier version.

### 2. Python environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install numpy scipy scikit-image trimesh manifold3d vtk Pillow matplotlib
```

Required packages: `numpy`, `scipy`, `scikit-image`, `trimesh`, `manifold3d`, `vtk`, `Pillow`, `matplotlib`.

Draft build (0.40 mm voxels):

```bash
python skills/ubetra-foundry/scripts/generate.py \
  --spec skills/ubetra-foundry/scripts/presets/example_frenum.json \
  --out cage_v1_draft --draft
```

Final build (0.22 mm voxels):

```bash
python skills/ubetra-foundry/scripts/generate.py \
  --spec skills/ubetra-foundry/scripts/presets/example_frenum.json \
  --out cage_v1_final --final
```

See `skills/ubetra-foundry/scripts/schema.json` for the JSON spec and `skills/ubetra-foundry/scripts/presets/` for starter files. Custom filigree, wireframe, bent-spine, ring-lock, and modular-insert assemblies are built in the same SDF pipeline (`sdf_ops.py`). The hybrid ring, locking lug, and clamshell are a manual construction described in [`skills/ubetra-foundry-hybrid/SKILL.md`](skills/ubetra-foundry-hybrid/SKILL.md).

Optional Voronoi Organic Filigree:

```bash
python skills/ubetra-foundry/scripts/voronoi_filigree.py \
  --preset pa12s_vapor --demo-shell --quality draft --out voronoi_pa12_v1
python skills/ubetra-foundry/scripts/generate.py \
  --spec skills/ubetra-foundry/scripts/presets/example_frenum.json \
  --out cage_voronoi_v1 --final --voronoi-preset pa12s_vapor
```

Headlock placement uses `anatomy.glans_length_mm` (tip-to-corona length) and `anatomy.headlock_adjust_mm` (default 0; positive moves the lip rearward). The generator starts at the frontmost inside tip and walks backward by `glans_length_mm + headlock_adjust_mm` along the overall cage bend, ignoring local corona and glans contour. On a straight cage the lip Y is approximately inside-tip Y minus glans length minus the adjustment. Overall length and the tip stay fixed. The solved station is written to `report.json` plus `section_side.png`. Credit: tdfun suggested this control. Apps that wrap the skill should collect both values, omit legacy `waist_y_mm` on new designs, and treat a placement error as a request to change the measurement rather than clamping. Intake accepts glans lengths 16–50 mm; the generator also requires `glans_length_mm + headlock_adjust_mm` of at least 14 mm and a 16 mm rear sleeve.

### 3. Intake, then a minimal copy-paste prompt

Ask the three rounds in [`docs/AGENT_INTAKE_SCRIPT.md`](docs/AGENT_INTAKE_SCRIPT.md), or run:

```bash
python3 skills/ubetra-foundry/scripts/intake_wizard.py --out spec.json
python3 skills/ubetra-foundry/scripts/intake_wizard.py \
  --non-interactive --preset celtic-ringed --out spec.json
python3 skills/ubetra-foundry/scripts/intake_wizard.py \
  --non-interactive --preset hybrid-clamshell --out spec.json
```

Full templates live in [`docs/EXAMPLE_PROMPTS.md`](docs/EXAMPLE_PROMPTS.md). Prompt 1 matches the ringed Celtic example in [`examples/celtic-ringed-cage/`](examples/celtic-ringed-cage/):

```
Use `ubetra-foundry` to design an ornate Celtic wireframe cage with a 20° downward bend, a 47.6 mm oval ball-trap ring, and a two-screw M4 top lock (4 mm+ thread contact) for Ti-6Al-4V:
- Coverage length: 68 mm top / 60 mm bottom
- Rear shaft entrance: 36 × 32 mm
- Glans length: 28 mm dorsal, tip to corona
- Headlock adjustment: 0 mm
- Coronal neck-down: 29 × 26 mm (63° headlock)
- Internal head: 35 × 32 mm
```

Follow with a markup revision if needed, then an optional studio render. The skill enforces ergonomic defaults, keep-out zones, thread engagement, blind-hole skin, and 360° 6-axis QA; those rules stay out of the prompt.

## Workflow

The end-to-end process is in [`docs/PROCESS.md`](docs/PROCESS.md). Intake questions are scripted in [`docs/AGENT_INTAKE_SCRIPT.md`](docs/AGENT_INTAKE_SCRIPT.md):

1. Commercial-readiness gate, then cage type, anatomy, and ring intake
2. Fast draft pass, automated QA, then the final mesh
3. Markup-driven iteration
4. Optional modular addons
5. Commercial-readiness re-check, slicer check, print weights, and optional Blender Cycles studio renders

Inspect every exported file in your slicer before print.

## Repository layout

```
README.md
LICENSE
NOTICE.md
.github/FUNDING.yml
docs/PROCESS.md
docs/EXAMPLE_PROMPTS.md
docs/AGENT_INTAKE_SCRIPT.md
docs/VORONOI_FILIGREE.md
examples/celtic-ringed-cage/   # ringed Celtic STLs, measurements, test prompt
hardware/optional-barrel-lock/ # optional ME/2 barrel-lock interface for later projects
skills/README.md
skills/ubetra-foundry/SKILL.md
skills/ubetra-foundry/references/README.md
skills/ubetra-foundry/scripts/
skills/ubetra-foundry/scripts/intake_wizard.py
skills/ubetra-foundry/scripts/watermark.py
skills/ubetra-foundry/scripts/voronoi_filigree.py
skills/ubetra-foundry/scripts/voronoi_presets.py
skills/ubetra-foundry/scripts/voronoi_qa.py
skills/ubetra-foundry-ringless/SKILL.md
skills/ubetra-foundry-ringed/SKILL.md
skills/ubetra-foundry-hybrid/SKILL.md
skills/ubetra-commercial-readiness/SKILL.md
skills/ubetra-commercial-readiness/references/CHECKLIST.md
media/                  # showcase MP4s, looping WebP previews, PNG renders, and hybrid screenshots
media/hybrid/           # hybrid assembled, multi-angle, clamshell, and cross-section screenshots
```

## License

This repository is licensed under the GNU General Public License v3.0. See [`LICENSE`](LICENSE).
Author attribution and the project notice are in [`NOTICE.md`](NOTICE.md).
The optional barrel-lock STEP files and preview in [`hardware/optional-barrel-lock/`](hardware/optional-barrel-lock/) are a third-party exception: they remain CC BY-NC-SA. Credit Reddit user u/newbie-sub. Source: https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models. See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

Tips welcome: **[ko-fi.com/ubetradev](https://ko-fi.com/ubetradev)**
