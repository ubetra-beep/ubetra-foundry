# Third-party notices

This repository is licensed under the GNU General Public License v3.0. See [`LICENSE`](LICENSE).

The following third-party material is included under its own terms.

## Interface and Burg Wächter ME/2 models

- **Work:** Interface and Burg Wächter ME/2 models (drop-in barrel-lock interface, faithful lock, subtractive boolean lock, and preview)
- **Creator:** newbie-sub on Printables; credited as Reddit user u/newbie-sub
- **Source:** https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models
- **License:** Creative Commons Attribution-NonCommercial-ShareAlike (CC BY-NC-SA)
- **License URI:** https://creativecommons.org/licenses/by-nc-sa/4.0/
- **Location:** [`hardware/optional-barrel-lock/`](hardware/optional-barrel-lock/)
- **Files:** unmodified `interface_female_male_ends.step`, `burg_wachter_me2_faithful_lock.step`, `burg_wachter_me2_subtractive_boolean.step`, and `preview_interface_and_lock.png`
- **GPL-3.0 exception:** these assets keep CC BY-NC-SA. They are not relicensed under the repository GPL-3.0 license. Full license text is in [`hardware/optional-barrel-lock/LICENSE`](hardware/optional-barrel-lock/LICENSE).

Credit Reddit user u/newbie-sub. Source: https://www.printables.com/model/1828456-interface-and-burg-wachter-me2-models

## Mercury `hg_sdf`

- **Work:** HG_SDF, a GLSL library for building signed distance bounds
- **Copyright:** Copyright (c) 2011-2021 Mercury Demogroup
- **Source:** https://mercury.sexy/hg_sdf/hg_sdf.glsl
- **Project page:** https://mercury.sexy/hg_sdf/
- **Upstream license:** dual-licensed MIT OR CC-BY-NC-4.0 (`SPDX-License-Identifier: MIT OR CC-BY-NC-4.0`)
- **License used here:** MIT option of that dual license
- **Used by:** `uround` and `iround` in [`skills/ubetra-foundry/scripts/sdf_ops.py`](skills/ubetra-foundry/scripts/sdf_ops.py), which follow the public `hg_sdf` operators `fOpUnionRound` and `fOpIntersectionRound`

### MIT License

Copyright (c) 2011-2021 Mercury Demogroup

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
