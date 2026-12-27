# Optional barrel lock (future projects)

Optional alternative for **later** Ubetra Foundry projects when a user wants a barrel lock instead of a security screw. Current defaults stay the same: the ringed Celtic example and the bundled intake still use the two-screw M4 security top lock, or the proven frenum piercing lock.

Credit: Reddit user **u/newbie-sub**.

Source: [Interface and Burg Wächter ME/2 models](https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models) by newbie-sub on Printables.

![Preview of the lock interface and lock components](preview_interface_and_lock.png)

*Preview of the drop-in interface (female and male ends), the assembled junction, and the Burg Wächter ME/2 barrel lock. Credit: u/newbie-sub. Source: https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models*

## License

These third-party assets are licensed **Creative Commons Attribution-NonCommercial-ShareAlike (CC BY-NC-SA)**. See [`LICENSE`](LICENSE) and <https://creativecommons.org/licenses/by-nc-sa/4.0/>.

They are an **exception** to this repository's GNU General Public License v3.0. Do not relicense them as GPL-3.0. Attribution, NonCommercial, and ShareAlike terms stay with these files and with Adapted Material derived from them.

Commercial Foundry deliverables cannot treat these STEP files or this preview as a product-ready base. [`skills/ubetra-commercial-readiness/SKILL.md`](../../skills/ubetra-commercial-readiness/SKILL.md) still applies: NC-licensed CAD is `NOT_PRODUCT_READY` for commercial export. For a commercial project, design a clean-room interface from the user's own lock measurements and functional brief.

The rest of Ubetra Foundry remains GPL-3.0. See the repository [`LICENSE`](../../LICENSE), [`NOTICE.md`](../../NOTICE.md), and [`THIRD_PARTY_NOTICES.md`](../../THIRD_PARTY_NOTICES.md).

## Files

The three STEP files are unmodified copies of the supplied models. Internal STEP names are noted so later agents can tell the two `Cutout2 - Part 1` solids apart.

| File | Role | Internal STEP name |
| :--- | :--- | :--- |
| [`interface_female_male_ends.step`](interface_female_male_ends.step) | Drop-in interface between two separate parts | `Female End` and `Male End` |
| [`burg_wachter_me2_faithful_lock.step`](burg_wachter_me2_faithful_lock.step) | Faithful Burg Wächter ME/2 lock model, including the raised area over the core cylinder where the key enters | `Cutout2 - Part 1` |
| [`burg_wachter_me2_subtractive_boolean.step`](burg_wachter_me2_subtractive_boolean.step) | Subtractive boolean solid for cutting the lock cavity. Use printer offsets appropriate to the process. This solid is only the lock volume intended to sit in the junction | `Cutout2 - Part 1` |
| [`preview_interface_and_lock.png`](preview_interface_and_lock.png) | Preview of the interface and lock components | — |

SHA-256 of the unmodified copies:

```
0799878ad0b7e294ac00c136234583b53b251af519a8410b243d1ea1645b4844  interface_female_male_ends.step
9a0e53f28d12a95f1869eae57d3bda0dd47ed23634133a77a4e8e7d65953c0cd  burg_wachter_me2_faithful_lock.step
c4a3fb6bcda082ad8268108c1f1c317c4e40db6ad925b50ade6c0bd58dc5dd88  burg_wachter_me2_subtractive_boolean.step
4344bc37e63253995a9f805ad9cadd18ea048d4819a3231512b61275615d82d4  preview_interface_and_lock.png
```

Inspected solid envelopes (Open CASCADE / Gmsh, millimetres):

| Solid | Envelope | Notes |
| :--- | :--- | :--- |
| Female End + Male End | about 19.8 × 9.3 × 16.9 mm assembled span | Two closed solids in one STEP file |
| Faithful lock | about 7.8 × 10.1 × 19.4 mm | Z starts at −0.8 mm for the raised key-entry face |
| Subtractive lock | about 8.0 × 10.1 × 18.6 mm | Z starts at 0 mm; raised key-entry pad omitted; slightly larger XY for boolean clearance |

## How to use the interface

The source model is a bare-bones drop-in connection between two separate parts secured with a Burg Wächter ME/2 barrel lock. Blend it into the Foundry design by extruding faces and filleting.

From the Printables description, credited to u/newbie-sub:

- The original interface targets a minimal wall thickness of 1 mm, and 2 mm in the long direction where more stress is expected.
- A small cutout leaves room for the lock to rotate and exposes a bit of the lock's tooth. That cutout can optionally be filled by extruding the face.
- A hole on the far side helps clean out the cavity for SLS prints.
- One lock model is faithful to the Burg Wächter ME/2. The other is for subtractive boolean operations, using appropriate printer offsets.
- The subtractive version includes only the volume of the lock intended to be in the junction, not the small raised area over the core cylinder where the key enters.

## Foundry design requirements

When a future project uses this option, keep the repository's existing design requirements:

- **Wall thickness.** Follow Foundry walls: `PA12` / `PA12 S` 2.40 mm, `316L Stainless` / `Ti-6Al-4V Titanium` 1.90 mm. Filigree and wireframe keep the 1.0 mm hard floor. The source interface's 1 mm minimum is a starting CAD note; Foundry walls stay thicker.
- **Rounded body-contact edges.** Every body-facing edge, rim, and blended junction stays fully rounded. After extruding and filleting the interface into the cage or addon, run the 360° 6-axis sharp-edge inspection.
- **Removable / secure assembly.** The two parts must assemble, lock with the barrel lock, and unlock so the assembly can be taken apart. Keep mating clearance, a path for the lock to rotate, and a way to withdraw the lock. Optional post-install addons still attach only after the smooth base cage is seated.
- **Blind skin and keep-outs.** Preserve at least 1.2 mm skin above internal cavities, and keep the existing solid keep-out zones.

Default ring-lock hardware remains 2× M4 security screws with at least 4.0 mm straight thread engagement. Offer the barrel lock only when a later project asks for it.

## Attribution

Interface and Burg Wächter ME/2 models by newbie-sub, credited here as Reddit user u/newbie-sub.

Source: https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models

License: CC BY-NC-SA. Unmodified copies of the supplied STEP files and preview image.
