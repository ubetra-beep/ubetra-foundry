# Ubetra Foundry. Copyright 2026 UBETRA.
# Licensed under GPL-3.0. Additional terms under section 7(b): see NOTICE.md
"""Headless VTK renderer producing numbered multi-angle grids and piercing close-ups.

Matches the visual style of v5.13 (offscreen VTK + LightKit + Phong shading + PIL labels).
"""
import os
import tempfile
import numpy as np
import trimesh
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
from PIL import Image, ImageDraw, ImageFont


GREY = (0.72, 0.74, 0.76)
GOLD = (0.85, 0.68, 0.25)


def _to_poly(m):
    V = np.asarray(m.vertices, np.float64)
    F = np.asarray(m.faces, np.int64)
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(V), deep=True))
    cells = np.hstack([np.full((len(F), 1), 3, np.int64), F]).ravel()
    ca = vtk.vtkCellArray()
    ca.SetCells(len(F), numpy_to_vtkIdTypeArray(np.ascontiguousarray(cells), deep=True))
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(ca)
    n = vtk.vtkPolyDataNormals()
    n.SetInputData(pd)
    n.ComputePointNormalsOn()
    n.SplittingOff()
    n.Update()
    return n.GetOutput()


def _actor(pd, color, opacity=1.0):
    mp = vtk.vtkPolyDataMapper()
    mp.SetInputData(pd)
    ac = vtk.vtkActor()
    ac.SetMapper(mp)
    p = ac.GetProperty()
    p.SetColor(*color)
    p.SetOpacity(opacity)
    p.SetSpecular(0.35)
    p.SetDiffuse(0.75)
    p.SetAmbient(0.18)
    p.SetInterpolationToPhong()
    return ac


def _render_view(pds, path, focal, direction, up=(0, 0, 1), dist=240, size=(900, 680), clip=None):
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    for pd, color, op in pds:
        data = pd
        if clip is not None:
            c = vtk.vtkClipPolyData()
            c.SetInputData(pd)
            pl = vtk.vtkPlane()
            pl.SetOrigin(*clip[0])
            pl.SetNormal(*clip[1])
            c.SetClipFunction(pl)
            c.Update()
            data = c.GetOutput()
        ren.AddActor(_actor(data, color, op))
    d = np.array(direction, float)
    d /= np.linalg.norm(d) + 1e-12
    cam = ren.GetActiveCamera()
    f = np.array(focal, float)
    cam.SetFocalPoint(*f)
    cam.SetPosition(*(f + d * dist))
    cam.SetViewUp(*up)
    ren.ResetCameraClippingRange()
    lk = vtk.vtkLightKit()
    lk.AddLightsToRenderer(ren)
    w = vtk.vtkRenderWindow()
    w.SetOffScreenRendering(1)
    w.AddRenderer(ren)
    w.SetSize(*size)
    w.SetMultiSamples(4)
    w.Render()
    g = vtk.vtkWindowToImageFilter()
    g.SetInput(w)
    g.Update()
    wr = vtk.vtkPNGWriter()
    wr.SetFileName(path)
    wr.SetInputConnection(g.GetOutputPort())
    wr.Write()
    w.Finalize()
    return path


def _font(sz):
    try:
        return ImageFont.truetype("DejaVuSans.ttf", sz)
    except Exception:
        return ImageFont.load_default()


def _label(path, text, sz=22):
    im = Image.open(path).convert("RGB")
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, im.width, int(sz * 1.65)], fill=(245, 245, 245))
    dr.text((10, 4), text, fill="black", font=_font(sz))
    return im


def _sheet(ims, cols, title, path, tsz=28):
    W, H = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    g = Image.new("RGB", (cols * W + 20, rows * H + tsz * 2 + 12), "white")
    ImageDraw.Draw(g).text((12, 10), title, fill="black", font=_font(tsz))
    for i, im in enumerate(ims):
        g.paste(im.resize((W, H)), (10 + (i % cols) * W, tsz * 2 + (i // cols) * H))
    g.save(path)
    return path


def _ortho_basis(axis_dir):
    a = np.asarray(axis_dir, dtype=np.float64)
    a /= np.linalg.norm(a) + 1e-12
    if abs(a[0]) > 0.7:
        e1 = np.array([0.0, 1.0, 0.0])
        e1 = e1 - np.dot(e1, a) * a
        e1 /= np.linalg.norm(e1) + 1e-12
        e2 = np.cross(a, e1)
    else:
        ref = np.array([0.0, 1.0, 0.0]) if abs(a[1]) < 0.85 else np.array([1.0, 0.0, 0.0])
        e1 = np.cross(a, ref)
        e1 /= np.linalg.norm(e1) + 1e-12
        e2 = np.cross(a, e1)
    return a, e1, e2


def _make_screw_mesh(p_info):
    if p_info.get("type") == "none":
        return None
    origin = np.asarray(p_info["origin"], dtype=np.float64)
    a, _, _ = _ortho_basis(p_info["axis_dir"])
    hw = p_info["hardware"]
    u_cb = p_info["u_cb_floor"]
    head_h = max(hw["counterbore_depth_mm"], 2.0)
    head_r = 0.5 * hw["counterbore_diameter_mm"] - 0.15
    shaft_r = 0.5 * hw["major_diameter_mm"]
    sl = hw["length_mm"]

    c_head = trimesh.creation.cylinder(radius=head_r, height=head_h, sections=64)
    c_head.apply_translation([0, 0, u_cb - 0.5 * head_h])
    c_shaft = trimesh.creation.cylinder(radius=shaft_r, height=sl, sections=64)
    c_shaft.apply_translation([0, 0, u_cb + 0.5 * sl])
    sc = trimesh.util.concatenate([c_head, c_shaft])

    z_axis = np.array([0.0, 0.0, 1.0])
    dot = float(np.clip(np.dot(z_axis, a), -1.0, 1.0))
    if abs(dot - 1.0) > 1e-6:
        if abs(dot + 1.0) < 1e-6:
            R = trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0])
        else:
            ax = np.cross(z_axis, a)
            ang = np.arccos(dot)
            R = trimesh.transformations.rotation_matrix(ang, ax)
        sc.apply_transform(R)
    sc.apply_translation(origin)
    return _to_poly(sc)


def render_all(mesh, out_dir, p_info, title_prefix="Parametric Cage"):
    """Render grid.png (12 views) and closeups.png (piercing close-ups & axis sections)."""
    pd = _to_poly(mesh)
    b = np.asarray(mesh.bounds)
    center = 0.5 * (b[0] + b[1])
    span = float(np.linalg.norm(b[1] - b[0]))
    dist_std = max(180.0, span * 2.5)
    L_y = b[1, 1] - b[0, 1]
    nose_foc = (0.0, b[1, 1] - 0.14 * L_y, center[2] - 4.0)
    rear_foc = (0.0, b[0, 1] + 0.15 * L_y, center[2])

    with tempfile.TemporaryDirectory() as tmp:
        views = [
            ("01_34front", (0.72, 0.85, 0.35), "1. 3/4 front", (0, 0, 1), dist_std, None, center),
            ("02_right", (1, 0.02, 0.04), "2. right side (+X)", (0, 0, 1), dist_std * 0.92, None, center),
            ("03_left", (-1, 0.02, 0.04), "3. left side (-X)", (0, 0, 1), dist_std * 0.92, None, center),
            ("04_top", (0.02, 0.12, 1), "4. top (dorsal)", (0, 1, 0), dist_std * 0.95, None, center),
            ("05_bottom", (0.02, 0.12, -1), "5. underside (ventral)", (0, 1, 0), dist_std * 0.95, None, center),
            ("06_front", (0, 1, 0.05), "6. front / nose", (0, 0, 1), dist_std * 0.72, None, center),
            ("07_rear", (0, -1, 0.10), "7. rear, into bore", (0, 0, 1), dist_std * 0.78, None, rear_foc),
            ("08_cutaway", (1, 0.15, 0.05), "8. center cutaway (x=0)", (0, 0, 1), dist_std * 0.92, ((0, center[1], 0), (-1, 0, 0)), center),
            ("09_nose", (0.7, 0.9, 0.25), "9. nose oblique", (0, 0, 1), dist_std * 0.60, None, nose_foc),
            ("10_34rear", (-0.55, -0.85, 0.25), "10. 3/4 rear", (0, 0, 1), dist_std, None, center),
            ("11_nose_bot", (0.35, 0.75, -0.7), "11. nose underside", (0, 1, 0), dist_std * 0.62, None, nose_foc),
        ]

        if p_info.get("type") != "none":
            orig = np.asarray(p_info["origin"], float)
            a, e1, e2 = _ortho_basis(p_info["axis_dir"])
            views.append(("12_axis", tuple(e2), "12. section on piercing axis", tuple(e1), 72.0, (tuple(orig), tuple(-e2)), tuple(orig)))
        else:
            views.append(("12_midsec", (0, -1, 0), "12. mid-body section", (0, 0, 1), dist_std * 0.65, ((0, center[1], 0), (0, 1, 0)), center))

        cells = []
        for name, d, title, up, dist, clip, foc in views:
            p = _render_view([(pd, GREY, 1.0)], os.path.join(tmp, f"{name}.png"), foc, d, up=up, dist=dist, clip=clip)
            cells.append(_label(p, title, 22))
        grid_path = os.path.join(out_dir, "grid.png")
        _sheet(cells, 3, f"{title_prefix} — numbered views", grid_path, 28)

        close_path = os.path.join(out_dir, "closeups.png")
        if p_info.get("type") != "none":
            orig = np.asarray(p_info["origin"], float)
            a, e1, e2 = _ortho_basis(p_info["axis_dir"])
            sc_pd = _make_screw_mesh(p_info)
            p_entry = orig + p_info["u_boss_outer"] * a
            p_entry_in = orig + p_info["u_entry_inner"] * a
            p_far_in = orig + p_info["u_far_inner"] * a
            p_far_out = orig + p_info["u_far_outer_original"] * a

            # Clip plane behind the piercing along +e1 so we look directly into the cavity from -e1
            clip_open = (tuple(orig + 5.0 * e1), tuple(-e1))

            ims = []
            # 1. Counterbore outside
            p = _render_view([(pd, GREY, 1.0)], os.path.join(tmp, "c1.png"), p_entry, -a - 0.3 * e1 + 0.2 * e2, up=e2, dist=30)
            ims.append(_label(p, "1. entry boss + counterbore (outside)", 22))

            # 2. Entry bore exit from inside (keep geometry on +e1 side, camera on -e1 looking +a)
            clip_rear = (tuple(orig - 5.0 * e1), tuple(e1))
            p = _render_view([(pd, GREY, 1.0)], os.path.join(tmp, "c2.png"), p_entry_in, a - 0.5 * e1 + 0.35 * e2, up=e2, dist=24, clip=clip_rear)
            ims.append(_label(p, "2. tap-drill bore exit (inside)", 22))

            # 3 & 4. Far wall swell & inside entry
            if p_info.get("has_far_wall"):
                p = _render_view([(pd, GREY, 1.0)], os.path.join(tmp, "c3.png"), p_far_out, a + 0.1 * e1 - 0.60 * e2, up=e2, dist=38)
                ims.append(_label(p, "3. far wall smooth outer swell", 22))
                p = _render_view([(pd, GREY, 1.0)], os.path.join(tmp, "c4.png"), p_far_in, -a - 0.5 * e1 + 0.35 * e2, up=e2, dist=22, clip=clip_rear)
                ims.append(_label(p, "4. far-hole entry (inside)", 22))
            else:
                p = _render_view([(pd, GREY, 1.0)], os.path.join(tmp, "c3.png"), p_entry, -a + 0.6 * e1 + 0.2 * e2, up=e2, dist=36)
                ims.append(_label(p, "3. entry boss oblique", 22))
                p = _render_view([(pd, GREY, 1.0)], os.path.join(tmp, "c4.png"), orig, e1, up=e2, dist=48, clip=(tuple(orig), tuple(-e1)))
                ims.append(_label(p, "4. longitudinal section through piercing", 22))

            # 5 & 6. Axis sections with gold virtual screw
            clip_ax = (tuple(orig), tuple(-e2))
            actors_sc = [(pd, GREY, 1.0), (sc_pd, GOLD, 1.0)] if sc_pd is not None else [(pd, GREY, 1.0)]
            p = _render_view(actors_sc, os.path.join(tmp, "c5.png"), p_entry_in, e2, up=e1, dist=30, clip=clip_ax)
            ims.append(_label(p, "5. axis section: entry boss + counterbore + screw", 21))

            if p_info.get("has_far_wall"):
                p = _render_view(actors_sc, os.path.join(tmp, "c6.png"), p_far_in, e2, up=e1, dist=26, clip=clip_ax)
                lbl = "6. axis section: blind end + outer skin + screw" if p_info.get("blind_far_hole") else "6. axis section: far-wall clearance hole"
                ims.append(_label(p, lbl, 21))
            else:
                p = _render_view([(pd, GREY, 1.0)], os.path.join(tmp, "c6.png"), p_entry_in, e2, up=e1, dist=18, clip=clip_ax)
                ims.append(_label(p, "6. axis section zoom: bore fillets", 21))

            _sheet(ims, 3, f"{title_prefix} — piercing & fillet close-ups", close_path, 28)
        else:
            close_path = None

    return grid_path, close_path


def render_headlock_section(mesh, out_dir, body_info, title_prefix="Parametric Cage"):
    """Write a side-section PNG that marks the solved headlock lip for visual checks."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    headlock = (body_info or {}).get("headlock") or {}
    path = os.path.join(out_dir, "section_side.png")

    # Sample the mid-plane of the mesh so the plot follows the exported geometry.
    bounds = np.asarray(mesh.bounds, dtype=np.float64)
    y0, y1 = float(bounds[0, 1]), float(bounds[1, 1])
    z0, z1 = float(bounds[0, 2]), float(bounds[1, 2])
    ys = np.linspace(y0, y1, 420)
    # Ray along +Z at x=0 for each Y; collect first/last hits as outer silhouette,
    # then a second pass through the cavity is approximated from vertex slices.
    verts = np.asarray(mesh.vertices, dtype=np.float64)
    band = np.abs(verts[:, 0]) <= 0.85
    slice_v = verts[band]

    fig, ax = plt.subplots(figsize=(10.2, 5.4), dpi=120)
    if len(slice_v):
        ax.scatter(slice_v[:, 1], slice_v[:, 2], s=1.2, c="#6b7280", alpha=0.35, linewidths=0)

    lip_y = headlock.get("headlock_lip_y_mm")
    lip_z = headlock.get("headlock_lip_z_mm")
    tip_y = headlock.get("inside_tip_y_mm")
    band_rear = headlock.get("headlock_band_y_rear_mm")
    band_front = headlock.get("headlock_band_y_front_mm")
    if band_rear is not None and band_front is not None:
        ax.axvspan(float(band_rear), float(band_front), color="#93c5fd", alpha=0.28, label="solid headlock band")
    if lip_y is not None:
        ax.axvline(float(lip_y), color="#1d4ed8", lw=1.6, label="headlock lip")
        if lip_z is not None:
            ax.plot([float(lip_y)], [float(lip_z)], "o", color="#1d4ed8", ms=7)
    if tip_y is not None:
        ax.axvline(float(tip_y), color="#047857", lw=1.2, ls="--", label="inside front plane")

    dorsal = headlock.get("headlock_dorsal_from_tip_mm")
    glans = headlock.get("glans_length_mm")
    adjust = headlock.get("headlock_adjust_mm")
    caption = (
        f"{title_prefix} — side section (x≈0)\n"
        f"lip Y={lip_y} mm, dorsal from inside tip={dorsal} mm, "
        f"glans={glans} mm, adjust={adjust} mm (+adjust moves lip rearward)"
    )
    ax.set_title(caption, fontsize=10)
    ax.set_xlabel("Y (mm), rear → tip")
    ax.set_ylabel("Z (mm), dorsal up")
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlim(y0 - 2.0, y1 + 2.0)
    ax.set_ylim(z0 - 2.0, z1 + 2.0)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="lower left", fontsize=8)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path
