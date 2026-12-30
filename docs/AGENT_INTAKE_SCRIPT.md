# Agent intake script

Copy-ready conversation for any agent using `ubetra-foundry`. Load [`skills/ubetra-foundry/SKILL.md`](../skills/ubetra-foundry/SKILL.md) and [`skills/ubetra-commercial-readiness/SKILL.md`](../skills/ubetra-commercial-readiness/SKILL.md) first. Ask the provenance gate, then **three short rounds**. Do not dump every question at once. After Round 1 records the cage type, load the matching type skill. After Round 3, print the confirmation block, then run the `--draft` (0.4 mm) build, or the hybrid manual SDF draft when the type is hybrid.

## Provenance gate (before Round 1)

Ubetra Foundry builds a custom device from:

1. A functional explanation of what is needed (ergonomics, goals, constraints).
2. Pictures of the user's own body parts, for anatomical fit reference.
3. Actual measurements the device will be fitted to.

Do not use this workflow to steal or copy other people's designs.

Suggested wording:

```
This design is built from what you need, photos of your own anatomy, and measurements.
I will not copy an existing commercial product or remix a non-free 3D file.
- What should the device do, and what constraints matter?
- Can you share photos of your own anatomy for fit, plus measurements in mm?
- Are you asking me to replicate a commercial product, or to import an STL/STEP/OBJ/3MF/CAD file?
```

If the user uploads product photos, listings, or brand/model names and asks to clone them, emit `NOT_PRODUCT_READY` and stop. If they import a 3D file, require the author / creator name, a source URL or provenance link, and a license on the commercial-safe allowlist: `CC0`, `Public Domain`, `CC-BY`, `MIT`, `Apache-2.0`, `BSD`, `GPL-3.0`, or `Self-authored / Original`. Missing provenance, unknown or ambiguous licenses, NC licenses, All Rights Reserved, and answers such as "found on Thingiverse" are `NOT_PRODUCT_READY`. Then continue with Round 1 only when the brief is clean-room.

---

Supported materials, for now, are only:

| Material | Process | Density |
| :--- | :--- | :--- |
| `PA12` | MJF Nylon 12, vapor-smoothed | `1.01 g/cm³` |
| `PA12 S` | PA12 Smooth / sintered | `0.98 g/cm³` |
| `316L Stainless` | 316L stainless steel | `7.99 g/cm³` |
| `Ti-6Al-4V Titanium` | Ti-6Al-4V | `4.43 g/cm³` |

If the user names any other material, ask them to pick one of those four.

A matching CLI lives at `skills/ubetra-foundry/scripts/intake_wizard.py`.

Worked example: [`examples/celtic-ringed-cage/`](../examples/celtic-ringed-cage/).

---

## Round 1 — Cage Type, Material, Style & Retention

Ask these items together.

**1. Cage type** — pick one:

- `ringless` — piercing lock, no base ring. Then load [`skills/ubetra-foundry-ringless/SKILL.md`](../skills/ubetra-foundry-ringless/SKILL.md).
- `ringed` — base ring plus two-screw M4 top lock. Then load [`skills/ubetra-foundry-ringed/SKILL.md`](../skills/ubetra-foundry-ringed/SKILL.md).
- `hybrid` — inner cage, separate curved base ring with a top locking lug, and a smooth two-piece clamshell. Then load [`skills/ubetra-foundry-hybrid/SKILL.md`](../skills/ubetra-foundry-hybrid/SKILL.md). The bundled generator does not automatically build this assembly.

**2. Material** — pick one:

- `PA12`
- `PA12 S`
- `316L Stainless`
- `Ti-6Al-4V Titanium`

Apply the matching rules without asking again unless the user objects:

| Material | Wall | Thread prep | Finish |
| :--- | :--- | :--- | :--- |
| `PA12` / `PA12 S` | 2.40 mm | Ø4.1 mm bore for an M4 E-Z LOK wire insert | vapor / sinter finish |
| `316L Stainless` / `Ti-6Al-4V Titanium` | 1.90 mm | Ø3.3 mm M4×0.7 tap drill | mirror-polish filleting |

**3. Shell style** — pick one:

- `Solid`
- `Titanium Filigree / Organic Lattice`
- `Ornate / Celtic Wireframe`
- `Voronoi Organic Filigree` (optional breathable cellular shell; PA12 / PA12 S → `pa12s_vapor`, titanium → `titanium_dmls`, minimum-mass titanium → `titanium_dmls_light`; see [`VORONOI_FILIGREE.md`](VORONOI_FILIGREE.md))

**4. Retention / hardware** — match the cage type:

- Ringless: `Frenum Piercing Lock (Ø4 mm Ti tube + M4 bolt)` or `Other Piercing [parameterized, not yet print-proven]` (`ampallang`, `apadravya`, `pa` / `prince_albert`, `reverse_pa`)
- Ringed: `Ball-Trap Base Ring + Two-Screw M4 Security Top Lock`
- Hybrid: `Curved Base Ring + Two-Piece Clamshell`

If the user picks Other Piercing, say plainly that those modes are parameterized and watertight-checked, not print-proven.

Default ring-lock hardware is the two-screw M4 security top lock. For a **later** project, if the user wants a barrel lock instead of a security screw, offer the optional interface in [`hardware/optional-barrel-lock/`](../hardware/optional-barrel-lock/). Credit Reddit user u/newbie-sub. Source: https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models. Keep Foundry wall thickness, rounded body-contact edges, and a removable locked assembly. Those assets are CC BY-NC-SA. The barrel lock is not part of the current ringed or hybrid designs.

**5. Downward angle** — pick one:

- `Straight ~3°`
- `Curved downward 15°–25°` (ask for the exact angle; 20° is a good default)

On a **ringed** cage that curves downward, automatically keep the dorsal (top) wall longer than the ventral (bottom) wall and bevel the rear entrance. That opens the underside ball gap. Do not apply this rule to a piercing-locked cage with no ring. A hybrid assembly still bends down; the clamshell tube stays in front of the ring.

Suggested Round 1 wording:

```
To size the first watertight build I need these choices:
1. Cage type: ringless, ringed, or hybrid
2. Material: PA12, PA12 S, 316L Stainless, or Ti-6Al-4V Titanium
3. Style: Solid, Titanium Filigree / Organic Lattice, Ornate / Celtic Wireframe, or optional Voronoi Organic Filigree
4. Lock: matching the cage type (piercing lock, two-screw M4 top lock, or curved ring + two-piece clamshell)
5. Hang: Straight ~3°, or Curved downward 15°–25°
```

---

## Round 2 — Measurements & Ring Sizing (mm)

All numbers are **inner clearance**.

Ask:

- Coverage length: top / dorsal **and** bottom / ventral (mm)
- Rear shaft entrance: width × height
- Glans length: length from the tip back to the corona / ridge behind the glans (mm). The lip sits that far back from the inside front tip, following the overall cage bend. Credit: tdfun suggested this measurement for headlock placement. Intake accepts 16–50 mm; `glans length + adjustment` must stay at least 14 mm, and the lip must keep a 16 mm rear sleeve.
- Headlock adjustment: signed fine-tune in mm, default `0` (range `±6`). Positive moves the lip rearward; negative moves it toward the tip.
- Coronal waist neck-down: width × height, plus headlock angle (default ~63°)
- Internal head: width × height

Baselines if the user wants a starting point: rear 36 × 32 mm, waist 29 × 26 mm at 63°, head 35 × 32 mm, coverage 68 mm. On a downward ring-locked cage, split coverage (example: 68 mm top / 60 mm bottom).

**Mandatory base-ring prompt.** If the cage type is ringed or hybrid and ring dimensions were not given, ask before building the ring:

- Size: numbered `#0` 38.1 mm, `#1` 41.3 mm, `#2` 44.5 mm, `#3` 47.6 mm, `#4` 50.8 mm, `#5` 54.0 mm, `#6` 57.2 mm, `#7` 60.3 mm, or a custom ID. One size or a multi-size set is valid. Common range is 44.5–47.6 mm; target a snug one-finger fit that does not restrict circulation.
- Profile: `Standard`, `Curved / Ergo`, `Thicker Ring`, or `Oval / Anatomical`

Suggested Round 2 wording:

```
Measurements in mm, inner clearance:
- Coverage length: top ___ / bottom ___
- Rear shaft entrance: ___ × ___
- Glans length (tip to corona, along the top): ___ mm
- Headlock adjustment (default 0; + rearward / − toward tip): ___ mm
- Coronal neck-down: ___ × ___ at ___° headlock
- Internal head: ___ × ___
- Ring size (#0 38.1 mm … #7 60.3 mm, or custom) and profile (Standard / Curved-Ergo / Thicker Ring / Oval)
- Hybrid only: inner cage(s) the clamshell must fit, internal length, ball gap, and side gap
```

Skip the ring lines when the cage type is ringless. For a hybrid, also ask which inner cage or cages the clamshell must fit. Example hybrid targets, scaled to the user's measurements: internal length about 80 mm, ball gap about 8 mm, side gap 2–4 mm.

---

## Round 3 — Hardware Details, Openings & Optional Addons

**Threading & fastener prep.** Propose the material default from Round 1 and confirm:

- Metal (`316L Stainless`, `Ti-6Al-4V Titanium`): direct M4×0.7 tap, Ø3.30 mm bore, at least 4.0 mm straight thread engagement, at least 1.2 mm blind ceiling skin
- Plastic (`PA12`, `PA12 S`): Ø4.1 mm bore for an M4 E-Z LOK wire insert, at least 1.5×D engagement
- Ring-lock hardware default: 2× M4×8 mm button-head pin-Torx security screws, recessed counterbores in the ring tab, 0.20–0.25 mm mating clearance
- Hybrid clamshell hardware: 2× M4 bolts through the top bosses. Preferred inserts are M4 2D wire-thread inserts; brass heat-set inserts are the fallback. Insert strength is untested.
- Optional later-project alternative: barrel lock instead of a security screw, using [`hardware/optional-barrel-lock/`](../hardware/optional-barrel-lock/). Credit Reddit user u/newbie-sub. Source: https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models. Ask only when the user wants that option. Keep Foundry wall thickness, rounded body-contact edges, and unlockable assembly. CC BY-NC-SA applies to those assets.

**Openings**

- Front underside tip opening: ~14 mm default
- Optional cat-eye drainage slot: ~14 × 8 mm (ask yes/no)

**Optional addons**

- Removable post-install pieces only, for example a two-piece bolted spiked clamshell
- Never put sharp points on the interior as fixed features that contact tissue during install
- The base cage interior stays smooth unless the user explicitly asks for a removable addon
- The hybrid locking clamshell is smooth, with no spikes, and is not this optional addon

Suggested Round 3 wording:

```
Hardware and openings:
- Thread prep: [auto from material] — keep this?
- Front underside tip opening: 14 mm unless you want another width
- Cat-eye drainage slot ~14 × 8 mm? yes/no
- Removable post-install spiked clamshell? yes/no (skip for a hybrid locking clamshell)
- Keep the default lock for this cage type, unless this later project wants the optional barrel lock?
```

---

## Confirmation block

Print this compact summary and wait for a yes before generating:

```
=== Ubetra Foundry confirmation ===
Commercial:      [COMMERCIALLY_SAFE / NEEDS_ADJUSTMENTS / NOT_PRODUCT_READY]
Provenance:      functional brief + own-body photos + measurements
Imported files:  [none / author + source URL + allowlisted license]
Cage type:       [ringless / ringed / hybrid]
Type skill:      [matching SKILL.md]
Material:        [one of the four] ([density] g/cm³)
Style:           [Solid / Filigree / Celtic / Voronoi]
Retention:       [frenum / other / ring-lock / hybrid clamshell]
Lock hardware:   [type default / optional barrel lock]
Bend:            [Straight ~3° / Curved N°]
Coverage:        [top] mm top / [bottom] mm bottom
Rear entrance:   [W] × [H] mm
Glans length:    [mm] dorsal, tip to corona
Headlock adjust: [mm] (+ rearward / − toward tip)
Coronal waist:   [W] × [H] mm ([angle]°)
Internal head:   [W] × [H] mm
Ring:            [# or custom] [profile]     (omit if ringless)
Hybrid:          [inner cages, internal length, ball gap, side gap]  (omit unless hybrid)
Thread prep:     [Ø3.3 mm tap / Ø4.1 mm insert]
Tip opening:     [mm]
Next:            --draft 0.4 mm, 360° 6-axis QA, then --final 0.22 mm
                 (hybrid: manual SDF construction; generate.py does not emit that assembly)
===================================
```

Then:

1. Write a new versioned run folder.
2. Build `--draft` at 0.4 mm voxels.
3. Run watertight / single-body QA and the **360° 6-axis sharp-edge** inspection (`+X, -X, +Y, -Y, +Z, -Z` plus close-ups). Round unintended sharp crests, then re-check.
4. After the draft is accepted, build `--final` at 0.22 mm voxels and repeat QA before export.
5. Re-run the commercial-readiness checklist. Deliver 3MF (primary) and STL (archive) only when status is `COMMERCIALLY_SAFE`. Remind the user to inspect the file in the slicer.
6. After the finished design is delivered, present the Ko-fi link **once**: `https://ko-fi.com/ubetradev`. Do not repeat the tip request during the intake rounds.

CLI equivalent:

```bash
python3 skills/ubetra-foundry/scripts/intake_wizard.py --out spec.json
python3 skills/ubetra-foundry/scripts/intake_wizard.py \
  --non-interactive --preset celtic-ringed --out spec.json
python3 skills/ubetra-foundry/scripts/intake_wizard.py \
  --non-interactive --preset hybrid-clamshell --out spec.json
```
