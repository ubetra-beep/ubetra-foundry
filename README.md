# Ubetra Foundry

Companion hardware-design skill and process to **UBETRA**, tested with Grok Bot.

> Private early-access share for invited reviewers.

## Showcase

<!-- VIDEO_PLACEHOLDER: drag-and-drop celtic_v2_robot_traced_v2.mp4 here in GitHub's README editor for inline HD playback -->

[Robotic-welding mirror-polished titanium cinematic (`media/celtic_v2_robot_traced_v2.mp4`)](media/celtic_v2_robot_traced_v2.mp4)

Ubetra Foundry turns a short anatomy brief into print-ready cage geometry. Agents follow [`docs/AGENT_INTAKE_SCRIPT.md`](docs/AGENT_INTAKE_SCRIPT.md) (or `skills/ubetra-foundry/scripts/intake_wizard.py`) so a first watertight build can start from a few prompts. Currently supported materials: `PA12`, `PA12 S`, `316L Stainless`, and `Ti-6Al-4V Titanium`. In two or three prompts the skill produces:

- Watertight 3MF/STL parametric cages in solid, titanium filigree, or ornate Celtic wireframe
- Ergonomic pressure-point-free base rings (Kink3D #0–#7 round, Curved/Ergo, XD, or Oval/Anatomical), with a longer dorsal wall on downward-angled cages for an anti-pinch ball gap
- A proven frenum-piercing lock, or a two-screw M4 security top lock with at least 4 mm straight thread engagement and at least 1.2 mm blind ceiling skin
- Automated 360° 6-axis sharp-edge and dihedral-angle QA before export
- Optional removable post-install modular addons, such as a two-piece bolted spiked clamshell with zero internal contact during installation

The bundled generator is an analytic signed-distance-field pipeline. Draft meshes use 0.4 mm voxels; final meshes use 0.22 mm voxels. Each run writes a new versioned folder, a QA report, and multi-angle renders.

## Quick Start (3 Prompts)

### 1. Install the skill

Copy `skills/ubetra-foundry/` into the skills directory used by your agent:

| Environment | Typical location |
| :--- | :--- |
| Grok Bot | The bot or project skills folder that Grok Bot loads for this workspace |
| Cursor | `.cursor/skills/ubetra-foundry/` in the project, or the user skills directory |
| Other agent frameworks | Any skills root the runtime scans for `SKILL.md` with YAML front matter |

The skill name is `ubetra-foundry` (alias `parametric-chastity-cage`). After install, the agent should load `skills/ubetra-foundry/SKILL.md`, follow [`docs/AGENT_INTAKE_SCRIPT.md`](docs/AGENT_INTAKE_SCRIPT.md), and run the bundled scripts under `skills/ubetra-foundry/scripts/`.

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

See `skills/ubetra-foundry/scripts/schema.json` for the JSON spec and `skills/ubetra-foundry/scripts/presets/` for starter files. Custom filigree, wireframe, bent-spine, ring-lock, and modular-insert assemblies are built in the same SDF pipeline (`sdf_ops.py`).

### 3. Intake, then a minimal copy-paste prompt

Ask the three rounds in [`docs/AGENT_INTAKE_SCRIPT.md`](docs/AGENT_INTAKE_SCRIPT.md), or run:

```bash
python3 skills/ubetra-foundry/scripts/intake_wizard.py --out spec.json
python3 skills/ubetra-foundry/scripts/intake_wizard.py \
  --non-interactive --preset celtic-ringed --out spec.json
```

Full templates live in [`docs/EXAMPLE_PROMPTS.md`](docs/EXAMPLE_PROMPTS.md). Prompt 1 matches the ringed Celtic example in [`examples/celtic-ringed-cage/`](examples/celtic-ringed-cage/):

```
Use `ubetra-foundry` to design an ornate Celtic wireframe cage with a 20° downward bend, a 47.6 mm oval ball-trap ring, and a two-screw M4 top lock (4 mm+ thread contact) for Ti-6Al-4V:
- Coverage length: 68 mm top / 60 mm bottom
- Rear shaft entrance: 36 × 32 mm
- Coronal neck-down: 29 × 26 mm (63° headlock)
- Internal head: 35 × 32 mm
```

Follow with a markup revision if needed, then an optional studio render. The skill enforces ergonomic defaults, keep-out zones, thread engagement, blind-hole skin, and 360° 6-axis QA; those rules stay out of the prompt.

## Workflow

The end-to-end process is in [`docs/PROCESS.md`](docs/PROCESS.md). Intake questions are scripted in [`docs/AGENT_INTAKE_SCRIPT.md`](docs/AGENT_INTAKE_SCRIPT.md):

1. Anatomy and ring intake
2. Fast draft pass, automated QA, then the final mesh
3. Markup-driven iteration
4. Optional modular addons
5. Slicer check, print weights, and optional Blender Cycles studio renders

Inspect every exported file in your slicer before print.

## Repository layout

```
README.md
LICENSE
docs/PROCESS.md
docs/EXAMPLE_PROMPTS.md
docs/AGENT_INTAKE_SCRIPT.md
examples/celtic-ringed-cage/   # ringed Celtic STLs, measurements, test prompt
skills/ubetra-foundry/SKILL.md
skills/ubetra-foundry/references/README.md
skills/ubetra-foundry/scripts/
skills/ubetra-foundry/scripts/intake_wizard.py
media/                  # showcase MP4 and PNG renders
```

## License

This repository is licensed under the GNU General Public License v3.0. See [`LICENSE`](LICENSE).
