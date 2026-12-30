# Ubetra Foundry skills

Agent skills in this repository use `SKILL.md` with YAML front matter (`name`, `aliases`, `description`).

| Skill | Path | When to load |
| :--- | :--- | :--- |
| `ubetra-foundry` | [`ubetra-foundry/SKILL.md`](ubetra-foundry/SKILL.md) | Shared entry point for every custom cage: intake, materials, SDF pipeline, QA, watermarking, and delivery. Alias: `parametric-chastity-cage`. |
| `ubetra-foundry-ringless` | [`ubetra-foundry-ringless/SKILL.md`](ubetra-foundry-ringless/SKILL.md) | After intake selects a ringless cage held by a piercing lock. |
| `ubetra-foundry-ringed` | [`ubetra-foundry-ringed/SKILL.md`](ubetra-foundry-ringed/SKILL.md) | After intake selects a ringed cage with a base ring and two-screw M4 top lock. |
| `ubetra-foundry-hybrid` | [`ubetra-foundry-hybrid/SKILL.md`](ubetra-foundry-hybrid/SKILL.md) | After intake selects a hybrid cage: inner cage, curved base ring with locking lug, and smooth two-piece clamshell. Manual SDF construction; the bundled generator does not emit this assembly. |
| `ubetra-commercial-readiness` | [`ubetra-commercial-readiness/SKILL.md`](ubetra-commercial-readiness/SKILL.md) | Design intake, any product photo or imported 3D file, and every pre-export sign-off. Reports `COMMERCIALLY_SAFE`, `NEEDS_ADJUSTMENTS`, or `NOT_PRODUCT_READY`. |

Load `ubetra-foundry` and `ubetra-commercial-readiness` for a Foundry design session. After Round 1 records the cage type, also load the matching type skill. Intake questions live in [`docs/AGENT_INTAKE_SCRIPT.md`](../docs/AGENT_INTAKE_SCRIPT.md). The end-to-end process is [`docs/PROCESS.md`](../docs/PROCESS.md). Optional Voronoi Organic Filigree, including the `pa12s_vapor`, `titanium_dmls`, and `titanium_dmls_light` presets, is documented in [`docs/VORONOI_FILIGREE.md`](../docs/VORONOI_FILIGREE.md). Keep nose and rear rims flush and symmetrically rounded, with no raised lip beads. Default ring-lock hardware stays the two-screw M4 security top lock. For later projects that ask for a barrel lock instead of a security screw, see [`hardware/optional-barrel-lock/`](../hardware/optional-barrel-lock/). Credit Reddit user u/newbie-sub. Source: https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models
