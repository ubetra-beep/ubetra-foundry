---
name: ubetra-foundry-hybrid
aliases: [hybrid-cage, hybrid-clamshell]
description: Use after Ubetra Foundry intake selects a hybrid cage: an inner cage, a separate curved base ring with a top locking lug, and a smooth two-piece clamshell. Manual SDF construction guide with screenshots. Shared intake, materials, QA, watermarking, and delivery stay in ubetra-foundry. The bundled generator does not automatically build this assembly.
---

# Ubetra Foundry — Hybrid Cage

Load [`skills/ubetra-foundry/SKILL.md`](../ubetra-foundry/SKILL.md) first, then [`skills/ubetra-commercial-readiness/SKILL.md`](../ubetra-commercial-readiness/SKILL.md). This skill is a manual construction guide for the hybrid assembly. Materials, the SDF pipeline, shared QA, watermarking, delivery, the optional barrel lock, and the Ko-fi close stay in the shared skill.

The bundled `generate.py` path does **not** automatically build the hybrid ring, locking lug, or two-piece clamshell. Build those parts in the same analytic SDF pipeline, by hand, using the sequence below.

No hybrid revision has been confirmed by a received print. Treat print outcomes as untested until a physical part is inspected.

This repository update includes screenshots and documentation only. Do not add hybrid meshes, geometry arrays, or other model data.

## Status labels

- **Final rule:** kept in the latest delivered hybrid revision.
- **Superseded:** tried earlier and replaced. Do not repeat it.
- **Suggestion:** discussed or offered, never decided or built.
- **Recommendation:** advice that has not been tested on a print.
- **Untested:** designed, but not yet confirmed by a physical test print.

Every dimension below is an **example value** from the latest hybrid revision unless it is marked as a rule. Scale example values to the user's own measurements.

## What the hybrid is

The inner cage is an existing finished cage. In the worked example it is a ringless filigree cage, and the same clamshell also fits a solid version of that cage. The cage itself has no ring lock.

A **separate curved base ring** sits behind the assembly. Its top carries a forward-reaching **locking lug** that lies on top of the cage. Two **clamshell halves** close around the cage from the left and right. At the top they form a hood that wraps over the lug, so the ring cannot be pulled away once the halves are bolted together. The clamshell also extends the tube rearward, behind the cage, to set the internal length.

The hybrid clamshell is smooth, with no spikes. It is part of the locking assembly. It is distinct from the optional removable spiked post-install addon described in the shared skill.

Assembly order: put on the ring, seat the inner cage, close the two clamshell halves around both, install the clamshell bolts. Removal reverses this.

![Assembled front three-quarter view and side profile of the hybrid cage](../../media/hybrid/hybrid_assembled_overview.png)

*Assembled front and side views. The inner cage sits inside two smooth clamshell halves. The curved base ring stands behind the tube, and the clamshell entrance stays in front of the ring. The cage angles down.*

![Eight views of the assembled hybrid cage](../../media/hybrid/hybrid_multi_angle_views.png)

*Eight views: right, left, top, bottom, front, rear, front-below three-quarter, and rear-below three-quarter. Use this set as the inspection pattern for a new hybrid assembly.*

## Inputs to collect

- The finished inner cage geometry (its outer surface SDF) and, if the clamshell must fit more than one cage, every cage it must fit.
- When building a **new** inner cage, collect `anatomy.glans_length_mm` and `anatomy.headlock_adjust_mm` and place that cage's headlock with the shared rule. A finished inner cage already carries its own lip; do not rebuild it unless the user asks.
- Ring size and style. Example: `#3`, 47.6 mm ID, Curved/Ergo.
- Target internal length from the clamshell rear entrance to the cage front inside. Example: about 80 mm.
- Target underside ball gap between the ring and the bottom of the clamshell or cage. Example: about 8 mm.
- Target side gap between the ring and the clamshell tube. Example: 2–4 mm.
- Bolt hardware and insert type.
- Material and print process.
- Whether spikes or pointed features are wanted. Default: none. **Final rule for the current design:** no spikes.

If ring size or style is omitted, ask before building the ring.

## Coordinate and reference setup

- Use the inner cage's own coordinate frame. X is lateral, Y runs toward the front, Z is up.
- Compute an **outer envelope SDF** of the cage: the distance to the cage outer surface, negative inside the outer skin. For a filigree cage, the envelope is the smooth outer hull, not each strut. Following the filigree surface produced unprintable comb-shaped slivers.
- If the clamshell must fit several cages, build a **universal envelope** as the smooth minimum (`smin`, blend about 0.5 mm) of each cage's envelope SDF. The cavity then clears the largest cage everywhere. **Final rule.**
- Store the rear bore profile of the cage (radius versus angle around the tube axis) so the rear sleeve bore can follow the cage's rear opening shape.

## Curved base ring and locking lug

### Ring body — final rules

- Start from an ergonomic curved ring of the requested size. Example: `#3`, 47.6 mm ID, curved style.
- Orient the curve correctly: the lower arc sweeps **backward** (toward the body), and the assembly bends **down**. Check orientation in side view before detailing.
- Tilt the ring relative to the cage axis to tune the bottom ball gap. Example: about 19.5° backward tilt gave a bottom ball gap of about 8.0 mm. An earlier target of about 5 mm was slightly too small and was increased to about 8 mm.
- Shift the ring body rearward along Y so the clamshell tube entrance sits **in front of** the ring. Example shift: 14.5 mm.
- Keep the ring's rear-top taper smooth. Mesh bounds must extend past the part so a flat vertical cut or knife edge cannot appear at the rear top.
- Round off points. Soften a pointed lower outer tip slightly and symmetrically, without changing the inner opening. Example: the bottom outer tip was raised and broadened by about 1.3 mm with a smooth fillet; the inner opening and sides were untouched.
- Keep the ring smooth, with no sharp points anywhere.

**Superseded:** an early revision had the ring reversed front-to-back and the assembly bent upward. A clipped rear-top edge was later restored to the smooth taper.

### Locking lug — final rules

- The lug starts at the top of the ring and runs forward over the top of the cage. It must lock in multiple directions so it cannot wiggle, lift, or pinch.
- Shape: a narrower neck that flares into a wider head, with a dovetail cross-section (wider at the bottom than at the top) so the hood cannot lift off vertically.
- Example values: thickness 6.6 mm (at least 6.5 mm); neck width 15.2 mm at the bottom and 12.4 mm at the top; head width 21.2 mm at the bottom and 17.6 mm at the top; the head widens over about 4 mm of Y; the front end is rounded (about 2.6 mm radius shrink); the rear root is buried in the ring and rounded (about 3.2 mm corner).
- The lug underside follows a straight ramp down from the ring top and lands on the cage top plus a small clearance (about 0.40 mm).
- Keep the rear crest of the lug from rising above the ring body top. Add a rounded shoulder blend where the lug meets the ring crest.
- Smooth-union the lug to the ring (blend about 2.6 mm) and the shoulder (about 1.8 mm).
- The lug neck is the bending-critical section. Keep it thick (at least 6.5 mm) and well filleted at the root. Treat earlier analysis numbers as estimates, not test data.

**Superseded:** an earlier lug about 4.0 mm thick, with a narrower head, was replaced by the reinforced lug of at least 6.5 mm. A ring-to-clamshell joint that was only strong enough in titanium was replaced by wrapping material over the top of the multi-axis lug.

## Clamshell outer body

Build one solid outer body, then split it into left and right halves.

1. **Main shell around the cage.** Outer surface = universal cage envelope offset outward by (clearance + wall). Example: clearance parameter 0.50 mm (about 0.4 mm actual after blending and smoothing), wall 2.95 mm. These hybrid walls are thicker than the shared PA12 floor of 2.40 mm; keep the shared floor as the minimum, and use the thicker hybrid values where the locking shell needs them. Limit the front with a rounded front lip that leaves the cage's front opening exposed. Example front limit Y = 76.0. Thicken the bottom (example +3.0 mm below z ≈ −19) and the front (example +1.3 mm beyond y ≈ 66) so the belly and front lip are not thin.
2. **Rear extension sleeve.** Behind the cage rear rim, fill the space between the cage rear opening and the new rear entrance with material, leaving a bore. The sleeve outer wall is thicker than the main shell. Example: 3.35 mm. **Final rule.**
3. **Rear entrance face.** The entrance face of the assembled tube follows the edge of the ring facing it, all the way around the tube:
   - It passes through the entry station at the centerline. Example: entry Y = 0.40 at the centerline z = −5.3, which gives about 80 mm internal length.
   - It tilts with the ring angle: `y_entry(x, z) = Y_ENTRY + tan(|tilt|) × (CZ − z) + curve_x`, with `curve_x ≈ 0.0020 × x²` for the gentle lateral curve of the ring sweep.
   - Apply the tilt both below and above the centerline so the face follows the ring all the way around.
   - Measure the cut normal to the tilted plane: `(y_entry − y) × cos(|tilt|)`.
   - **Superseded:** an earlier version kept the upper part near the entry station.
4. **Dorsal wrap (hood) over the lug.** A rounded cover over the lug, offset from the lug by the lug clearance (about 0.30 mm) plus wall. Example cover wall allowance about 3.2–3.4 mm. The material wraps **over the top** of the lug so the joint is strong enough in PA12 as well as in titanium. Blend it into the shell.
   - Make the pocket under the hood an **open-bottom U-channel**: the pocket opens downward onto the cage top, so no thin floor sliver is left between the lug and the cage.
   - Keep the **rear of the hood** blunt, not a feathered thin tongue, and keep at least about **2.5 mm** wall there. Slope the rear of the hood so it meets the ring crest cleanly.
   - Fill small gaps under the dorsal wrap between the ring's front upper curve and the clamshell rear-top sleeve, while keeping assembly clearance (zero overlap).
   - **Superseded:** a clamshell that wrapped back around the ring engagement, or pushed back into the ring, caused thin clamshell sections. The clamshell tube must stay completely in front of the ring, with a contour-matched side gap.
5. **Bolt bosses.** Add rounded lateral bosses on the top for the clamshell bolts. Smooth-union them.
6. **Ring clearance cuts.**
   - Around the ring body at the sides and top, keep at least about 0.55–0.65 mm clearance.
   - In the ventral ball-gap zone (bottom, example z < −17 and |x| < 18), open the clearance smoothly toward the target ball gap (example about 8 mm), following the ring contour. Blend about 1.8 mm.
   - Hard safety clearance to the full ring + lug + root fillet: at least 0.55 mm to the ring body SDF and 0.35 mm to the ring+lug SDF, except where the designed gaps above are larger.

The 2.5 mm hood-rear wall and the later top-sleeve lip measurement are different features. See the interior section below.

## Clamshell interior, rear sleeve bore, and cage interface

![Inside of the clamshell halves and the top junction with the ring](../../media/hybrid/hybrid_clamshell_inside.png)

*Inside of the clamshell halves and top junction. Each half shows the cage cavity, internal step, and tapered rear sleeve bore. The left half also shows the top lug pocket and bolt bosses. The belly seam uses a flush stepped overlap, and the bottom rear opens into a rounded ventral split. The hood wraps over the ring locking lug.*

1. **Cage cavity.** Carve the universal envelope plus clearance, limited to the region in front of the cage rear rim. The cage rear rim is slanted: example y ≈ 15.3 at the top (z ≈ +12) to y ≈ 21.8–22.0 at the bottom (z ≈ −24). So the cavity start follows that slant: `y_cs = 14.8 + 5.2 × clip((10 − z)/34, 0, 1)`.
2. **Rear sleeve bore.** Behind the cage, the bore follows the cage rear opening profile, enlarged and tapered:
   - `bore radius(θ) = cage rear-opening radius(θ) + extra(y, θ)/2`.
   - `extra` is a **diametral** addition that is largest at the entrance and smaller where the sleeve meets the cage back.
   - **Final rule:** +2.4 mm at the cage back, flaring to +4.0 mm at the entrance, on the sides and bottom. The top of the bore stays at +0.8 mm at the cage back flaring to +2.0 mm at the entrance, because widening the top would thin the wall under the lug pocket floor below about 1.1 mm. Blend from the widened bore to the unchanged top bore over the upper sides.
   - `extra(y) = EXTRA_ENT + (EXTRA_BACK − EXTRA_ENT) × t`, `t = clip((y − y_entry)/(Y_CAGE_BACK − y_entry), 0, 1)`.
   - Result in the example: entrance inner diameter at the sides 37.88 → 39.85 mm; entrance inner circumference (partial) 118.7 → 122.4 mm.
   - **Superseded:** the original request of +0.8 mm at the cage back, flaring to +2.0 mm at the entrance, was replaced on the sides and bottom.
3. **Cage/clamshell interface step.** Where the narrower sleeve bore meets the larger cage cavity, there is an internal step at the cage rear rim. Reduce and smooth it: widen the bore as above and blend the transition (smooth intersection with blend about 1.8 mm). Keep the step itself, because it acts as the cage's axial stop. Example result: radial rise from bore to cavity at the side 3.04 → 2.19 mm; maximum slope at the side 7.84 → 3.55.
4. **Rear lip rounding.** Round the rear entrance lip generously, inside and outside. Blend the lip more (about 1.5 mm fillet) than the interior (about 0.6 mm fillet). Those numbers are fillet radii, not wall thicknesses.
5. **Outer rim.** Let the outer surface follow the widened bore so the rim wall stays about 3.35 mm. **Superseded:** an earlier revision tapered the outer wall from 3.35 to 2.35 mm over the last 7 mm to soften the rim. That made the rim thin, so it was removed.
6. **Inside-top gap at skin contact.** At the inside top, where the clamshell meets the ring near skin, leave a slight gap so the two parts cannot pinch skin. Taper the gap so it opens toward the skin side and closes again higher up. The clamshell still comes close to the ring above the ring extension (the lug), where there is no skin. Example: inside-top gap to the ring about 0.93 mm at the rear face (z 14–17), tapering back to about 0.55 mm at z 18.5; above the ring extension (z 20.5–23.5) 0.35–0.59 mm, unchanged. Implementation: a local clearance that rises from 0.55 mm to about 0.8 mm inside a smooth window (z about 9–20.6, y < 5, |x| < 12).
   - After this relief, the **top sleeve rear lip** on the latest revision measured about **1.47 mm median thickness**. That lip is the rear edge of the top sleeve beside the ring. It is not the hood rear wall, which still keeps at least about 2.5 mm.
   - **Superseded:** a larger relief (about 1.35 mm plus an extra flare) feathered the rear lip of the top sleeve down to about 0.2–0.5 mm. Reducing the relief to 0.8 mm with no extra flare restored the rounded lip of about 1.47 mm median thickness.
   - After any local relief, re-measure the nearby lip and wall thickness.

## Gaps and anti-pinch rules

![Cross-sections of the hybrid assembly showing the designed gaps](../../media/hybrid/hybrid_cross_sections_gaps.png)

*Cross-sections showing gaps. The sagittal section shows the ring tilt, lug, top wrap, and ball gap. The top-junction zoom shows the lug pocket, inside-top skin gap, and sleeve lip. The horizontal section shows cage clearance, the tapered sleeve, and the side gap to the ring. The bottom section shows the rounded ventral split behind the cage.*

| Gap | Example value (latest) | Rule |
| :--- | :--- | :--- |
| Clamshell cavity to inner cage | minimum surface distance about 0.49–0.53 mm (filigree cage), about 0.32–0.35 mm (solid cage) | No overlap (intersection volume 0). The cage is not clamped tightly. |
| Cage axial play | about 0.6–0.9 mm each way, limited by the internal step | Keep the step as a stop |
| Ring to clamshell, sides | about 3.75 mm | Keep within 2–4 mm; contour-matched |
| Ring to clamshell, inside top (skin contact) | about 0.55–0.93 mm, tapered | Slight gap so skin is not pinched; contact allowed above the ring extension |
| Bottom ball gap (ring to underside) | about 7.96–8.2 mm | About 8 mm. About 5 mm was too small. |
| Lug to hood pocket | about 0.30 mm | Assembly clearance, no rattle beyond that |
| Left/right seam | 0.10 mm nominal; 0.30 mm in the overlap | Flush outside |
| Clamshell behind ring | tube entrance in front of the ring at the sides | Never push back into the ring |

**Rattling.** The latest revision has no dedicated contact points between the clamshell and the cage. The cage sits in a smooth cavity with a gap all around and touches only after shifting slightly.

**Suggestion:** small, rounded contact pads inside the clamshell were offered and not built. If the user reports rattling after test-fitting, thin stick-on material may be used, but most stick-on bumpers are thicker than these gaps and would stop the halves from closing.

## Seams and splits

### Left/right seam — final rules

- Split on the vertical mid-plane (`x = 0`) with a small nominal gap (0.10 mm).
- On the belly (bottom), use an internal **stepped overlap**: one half carries a lap that extends past the mid-plane under the other half, so the outside stays flush with zero protrusion. Example: lap 2.4 mm, overlap gap 0.30 mm.
- In the example the left half is the overlapping (male) side on the belly and the right half receives it. The overlap runs along the belly from about y 24.5 to y 68.
- Blend the step depth along Y: no extra step at the rear, increasing forward, so both lap halves stay at least about 1.7 mm thick.
- Use smooth (C1) transitions in the seam weights to avoid non-manifold marching-cubes edges.

**Superseded:** a constant deep step left a feather under 0.5 mm on one lip; no step left a thin lap roof.

**Suggestion:** making both halves male and female 50/50 (alternating) was discussed and not adopted. The seam was left unchanged.

### Ventral split at the bottom rear — final rules

- Behind the cage, open the bottom center seam so skin cannot be pinched between the halves.
- Start about 1 mm forward of the cage's bottom rear edge with a rounded U-shaped tip. Example: cage bottom rear edge y ≈ 21, U-tip at y ≈ 22, measured width about 3.06 mm at y = 20.5.
- Widen smoothly rearward to about 10 mm at the rear entrance (measured 10.03 mm in the previous revision, 10.79 mm in the latest where the widened entrance meets it).
- Round all edges of the split (about 1.5 mm). Compensate the nominal half-widths (about +0.65 mm) for the rounding so the measured gap matches the target.
- Move the stepped belly overlap forward of the split.

### Earlier closures — superseded

- A bottom interlocking hinge (pin and cheeks on one half, hook on the other) protruded too much below the cage.
- A bottom tongue-and-key interlock replaced the hinge, and then the flush stepped overlap replaced that.

## Clamshell locking hardware — final rules

- **Two** M4 bolts across the top, through rounded bosses on both halves. Example positions: front boss y ≈ 45, z ≈ 15.5; rear boss y ≈ 8.5, z ≈ 27.8; boss outer radius about 6.4 mm; boss half-span about 9.4 mm.
- Through-bores of about Ø4.13–4.15 mm pass all the way through both halves, so an insert can be drilled and tapped through.
- Counterbore for the bolt head on the left side only: about Ø7.5 mm, depth about 4.2 mm, so the head sits recessed.
- Preferred inserts: M4 2D wire-thread inserts, if strong enough, with the drill and tap allowed to pass through. Fallback: brass heat-set inserts. **Untested:** insert strength has not been confirmed by a physical test.
- Keep at least about 2 mm of wall around the counterbore and bore.
- Place the front bolt tucked behind the coronal lip so it does not stick out.
- The cage's own piercing hardware is separate and unchanged.

**Superseded:** an earlier single top bolt with a tapped hole had thin walls around the counterbore (about 1.2 mm) and let the rear of the halves spread.

The default ringed hardware remains the two-screw M4 security top lock. The proven frenum lock remains the ringless default. Offer the optional barrel lock only for a later project that asks for a barrel lock instead of a security screw. It is not part of the current hybrid design. Keep the credit and license from the shared skill.

## Full construction sequence

1. Intake: cage type hybrid, inner cage(s), ring size/style, internal length, ball gap, side gap, hardware, material. If a new inner cage is being built, also collect `anatomy.glans_length_mm` and `anatomy.headlock_adjust_mm`.
2. Load the inner cage(s); build the universal outer envelope SDF and the rear bore profile.
3. Build the curved ring: correct orientation, backward tilt tuned to the ball gap, rearward shift so the tube entrance is in front of the ring, smooth rear taper, rounded lower tip.
4. Add the multi-axis locking lug on top of the ring, lying on the cage top with clearance.
5. Build the clamshell outer solid: main shell, filled rear sleeve with ring-following entrance face, dorsal hood over the lug, bolt bosses.
6. Cut ring clearances, including the larger ventral ball-gap relief and the tapered inside-top skin gap.
7. Carve the cage cavity and the tapered rear sleeve bore; smooth the interface step but keep the stop.
8. Cut the lug pocket as an open-bottom U-channel.
9. Cut the rounded ventral split.
10. Split into left and right halves with the flush stepped belly overlap; cut bolt bores and the counterbore.
11. Extract meshes (marching cubes), keep the largest body, fix normals, Taubin-smooth lightly (example λ 0.45, ν −0.47, 3 iterations).
12. Draft at coarse voxels, inspect, then final at 0.22 mm. Run QA.
13. Export 3MF (primary) and STL for each printable part, sign each file with the shared watermark, and write a README with measurements.

## Lessons from superseded hybrid iterations

1. A bottom hinge protruded below the cage. Use a flush internal seam.
2. The ring was installed backwards, and the assembly bent up instead of down. Check orientation in side view before detailing.
3. A ball gap of about 5 mm was slightly too small. About 8 mm was accepted.
4. A ring-to-clamshell joint that was only strong enough in titanium was replaced by wrapping material over the top of a multi-axis lug.
5. One bolt allowed the rear halves to spread, and the counterbore walls were thin. Use two top bolts and thicker bosses.
6. Following the filigree cage surface produced unprintable comb-shaped slivers and thin pieces. Build from a smooth envelope, and a universal envelope when fitting more than one cage.
7. A clamshell wrapping back into the ring caused thin sections. Keep the tube in front of the ring with a 2–4 mm contour-matched side gap.
8. Thin walls and sharp points anywhere were rejected. Eliminate thin sections and round everything.
9. The rear-top of the ring was clipped flat by meshing bounds. Always check that mesh bounds extend past the part.
10. The lower ring curve was pointed. Soften points.
11. The rear tube rim was square. Round and taper lips, and keep the rim wall from thinning.
12. A small dorsal gap sat under the top wrap. Fill it while keeping clearance.
13. The bottom seam behind the cage could pinch. Add the rounded ventral split (about 3 mm widening to about 10 mm).
14. The cage/clamshell internal step was large and the entrance was narrow. Widen the entrance and smooth the step.
15. Top relief thinned the top sleeve lip. Limit relief and re-check lip thickness.
16. Seam step depth: a constant deep step or no step both left thin lips. Blend the step along the length.

## Hybrid QA additions

Run the shared QA first. Then check:

- Boolean intersection volume = 0 for every pair: left/right, left/ring, right/ring, each half vs each target cage, ring vs each target cage.
- Minimum distance from each half to each target cage.
- Internal length at the centerline.
- Entrance bore size and taper; interface step rise and slope.
- Ring-to-clamshell gaps at top, sides, lower sides, and bottom; bottom ball gap.
- Inside-top skin gap and the contact above the ring extension.
- Ventral split width at start, middle, and rear entrance.
- Top sleeve rear lip thickness after any relief, and hood rear wall thickness.
- Lug neck thickness and pocket clearance.
- Bolt bore and counterbore diameters; wall around them.
- Seam flushness from the outside (zero protrusion) and lap thickness.
- Mass by material for each part and total.

Example mass for ring plus both clamshell halves, excluding the inner cage: 75,400.6 mm³. PA12 76.2 g, PA12 S 73.9 g, Ti-6Al-4V 334.0 g, 316L 602.5 g.

Markup revisions follow the shared process: pin the starting revision, transcribe the markup, copy to a new version folder, change only marked items, keep everything unmarked unchanged, do not reproduce the marks, render grids, close-ups and comparisons, self-inspect, measure, and deliver.

## Export and printing

- Export native 3MF per part (primary) and STL (archive). Sign every file with `scripts/watermark.py`. For viewing, a combined assembly 3MF with each part as a separate colored object is useful, but it may need reduced mesh detail to fit attachment limits. Use the individual full-resolution files for printing.
- Remind the user to inspect files in the slicer.
- Production target for the hybrid is SLS PA12 / PA12 S, or metal. **Untested:** none of the hybrid revisions has been confirmed by a received print.
- **Home FDM fit-test — recommendation, not tested:**
  - PLA for dimensional stability; PETG for a tougher, slightly more flexible test piece.
  - Clamshell halves: stand upright with the flat front ends on the bed and rear entrances up; 5 mm brim.
  - Ring: body-facing back side down, tilted about 20° so the curved ring sits as level as possible; brim.
  - Same-material tree supports are enough. If a dedicated support-interface material is available, use it only at the support interface, especially in the lug pocket.
  - 0.16 mm layers, 4 wall loops, 15–20% infill.
  - Clear all supports from the lug pocket and bolt holes before judging fit.

## Delivery

Follow the shared delivery rules: commercial-readiness re-check, 3MF first, watermark on every exported part, slicer reminder, and the Ko-fi link once after the finished design is delivered.
