# Provenance and commercial-readiness checklist

Run this at design intake and again before signing off on a draft, revision, or final 3MF/STL export. Follow [`../SKILL.md`](../SKILL.md).

Clean-room inputs required:

1. Functional explanation of what is needed (ergonomics, goals, constraints).
2. Pictures of the user's own body parts, for anatomical fit reference only.
3. Actual measurements the device will be fitted to.

Do not use this workflow to steal or copy other people's designs.

## Checklist

```
[ ] Brief states a functional need (ergonomics, goals, constraints), not a product to copy
[ ] Fit comes from the user's own measurements; own-body photos used only as anatomy reference
[ ] No request to replicate, clone, reverse-engineer, or closely imitate a commercial product
[ ] No third-party product photos, listings, or brand/model names used as geometry sources
[ ] No imported STL/STEP/OBJ/3MF/SCAD/CAD with a missing, unknown, NC, All Rights Reserved, or otherwise non-allowlisted license
[ ] Any imported file has author, source URL or provenance link, and a license on the commercial-safe allowlist (`CC0`, `Public Domain`, `CC-BY`, `MIT`, `Apache-2.0`, `BSD`, `GPL-3.0`, or `Self-authored / Original`)
[ ] Optional barrel-lock assets from hardware/optional-barrel-lock/ are unused, or the project is non-commercial and keeps CC BY-NC-SA with credit to u/newbie-sub and https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models
[ ] Mesh, spec, and renders contain no third-party logos, brand names, or wordmarks
[ ] Silhouette, lattice, ring, and lock are original parametric work, not traced trade dress
[ ] Distinctive commercial locking or mechanical features were not copied
[ ] Markup revisions only change circled regions of Ubetra Foundry renders
[ ] Status block emitted; flagged items either absent or adjusted and re-checked
```

## Status

- `COMMERCIALLY_SAFE` — every box passes; continue Foundry QA and export.
- `NEEDS_ADJUSTMENTS` — list each flagged element, the risk, and the concrete change; re-check after the rebuild.
- `NOT_PRODUCT_READY` — stop the clone or restricted-file path; do not export a commercial deliverable.

This checklist is a process gate. It is not legal advice.
