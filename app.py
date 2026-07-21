import streamlit as st
from PIL import Image, ImageFilter, ImageEnhance
import numpy as np
import copy
import io

st.set_page_config(
    page_title="IBM BOB Animation Studio",
    page_icon="📷",
    layout="wide",
)

# ── Session state defaults ────────────────────────────────────────────────────
if "canvas_width" not in st.session_state:
    st.session_state.canvas_width = 1280
if "canvas_height" not in st.session_state:
    st.session_state.canvas_height = 720
if "fps" not in st.session_state:
    st.session_state.fps = 24
if "sprites" not in st.session_state:
    st.session_state.sprites = {}          # { sprite_name: [PIL.Image, ...] }
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0
# keyframes: list of dicts  { "frame": int, "placements": [...], "effects": {...} }
# placement: { "id": int, "name": str, "sprite": str, "x": int, "y": int,
#              "scale": float, "layer": int }
# effects:   { "blur": float, "brightness": float, "contrast": float,
#              "grayscale": bool, "sepia": bool }
DEFAULT_EFFECTS = {"blur": 0.0, "brightness": 1.0, "contrast": 1.0,
                   "grayscale": False, "sepia": False}

if "keyframes" not in st.session_state:
    st.session_state.keyframes = [{"frame": 0, "placements": [], "effects": copy.copy(DEFAULT_EFFECTS)}]
if "selected_kf" not in st.session_state:
    st.session_state.selected_kf = 0      # index into sorted keyframes
if "placement_counter" not in st.session_state:
    st.session_state.placement_counter = 0


# ── Helpers ───────────────────────────────────────────────────────────────────
def sorted_keyframes():
    return sorted(st.session_state.keyframes, key=lambda k: k["frame"])


def next_placement_id():
    st.session_state.placement_counter += 1
    return st.session_state.placement_counter


def kf_by_index(idx):
    """Return the keyframe at position idx in the sorted list."""
    return sorted_keyframes()[idx]


def add_keyframe():
    kfs = sorted_keyframes()
    next_frame = (kfs[-1]["frame"] + 1) if kfs else 0
    st.session_state.keyframes.append({"frame": next_frame, "placements": [], "effects": copy.copy(DEFAULT_EFFECTS)})
    st.session_state.selected_kf = len(st.session_state.keyframes) - 1


def copy_keyframe(idx):
    kfs = sorted_keyframes()
    src = kfs[idx]
    new_frame = src["frame"] + 1
    new_placements = copy.deepcopy(src["placements"])
    new_effects = copy.deepcopy(src.get("effects", copy.copy(DEFAULT_EFFECTS)))
    st.session_state.keyframes.append({"frame": new_frame, "placements": new_placements, "effects": new_effects})
    # Select the new keyframe (it will be last after sort if frame+1 is unique)
    new_kfs = sorted(st.session_state.keyframes, key=lambda k: k["frame"])
    for i, k in enumerate(new_kfs):
        if k["frame"] == new_frame and k["placements"] == new_placements:
            st.session_state.selected_kf = i
            break


def remove_keyframe(idx):
    kfs = sorted_keyframes()
    target = kfs[idx]
    st.session_state.keyframes = [k for k in st.session_state.keyframes if k is not target]
    total = len(st.session_state.keyframes)
    if total == 0:
        st.session_state.keyframes = [{"frame": 0, "placements": []}]
        st.session_state.selected_kf = 0
    else:
        st.session_state.selected_kf = max(0, min(idx, total - 1))


def apply_effects(img_rgb: Image.Image, effects: dict) -> Image.Image:
    """Apply scene effects to a composited RGB image."""
    img = img_rgb.copy()

    if effects.get("grayscale"):
        img = img.convert("L").convert("RGB")

    if effects.get("sepia"):
        gray = np.array(img.convert("L"), dtype=np.float32)
        r = np.clip(gray * 1.08, 0, 255)
        g = np.clip(gray * 0.85, 0, 255)
        b = np.clip(gray * 0.66, 0, 255)
        img = Image.fromarray(np.stack([r, g, b], axis=2).astype(np.uint8))

    blur_r = effects.get("blur", 0.0)
    if blur_r > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius=blur_r))

    brightness = effects.get("brightness", 1.0)
    if brightness != 1.0:
        img = ImageEnhance.Brightness(img).enhance(brightness)

    contrast = effects.get("contrast", 1.0)
    if contrast != 1.0:
        img = ImageEnhance.Contrast(img).enhance(contrast)

    return img


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_effects(efx_a, efx_b, t):
    """Linearly interpolate float effects; snap booleans past the midpoint."""
    return {
        "blur":       lerp(efx_a["blur"],       efx_b["blur"],       t),
        "brightness": lerp(efx_a["brightness"], efx_b["brightness"], t),
        "contrast":   lerp(efx_a["contrast"],   efx_b["contrast"],   t),
        "grayscale":  efx_b["grayscale"] if t >= 0.5 else efx_a["grayscale"],
        "sepia":      efx_b["sepia"]      if t >= 0.5 else efx_a["sepia"],
    }


def build_virtual_keyframe(kf_a, kf_b, frame_num):
    """
    Return a synthetic keyframe dict at frame_num by interpolating between
    kf_a and kf_b.  Every placement is matched by id; placements that only
    exist in one boundary keyframe are included without interpolation.
    """
    fa, fb = kf_a["frame"], kf_b["frame"]
    t = (frame_num - fa) / (fb - fa) if fb != fa else 0.0

    # Index placements by id for quick lookup
    a_by_id = {p["id"]: p for p in kf_a["placements"]}
    b_by_id = {p["id"]: p for p in kf_b["placements"]}
    all_ids = list(a_by_id.keys()) + [pid for pid in b_by_id if pid not in a_by_id]

    placements = []
    for pid in all_ids:
        if pid in a_by_id and pid in b_by_id:
            pa, pb = a_by_id[pid], b_by_id[pid]
            placements.append({
                "id":     pid,
                "name":   pa["name"],
                "sprite": pa["sprite"],
                "x":      lerp(pa["x"],     pb["x"],     t),
                "y":      lerp(pa["y"],     pb["y"],     t),
                "scale":  lerp(pa["scale"], pb["scale"], t),
                "layer":  pa["layer"],   # keep source layer ordering
            })
        elif pid in a_by_id:
            placements.append(copy.copy(a_by_id[pid]))
        else:
            placements.append(copy.copy(b_by_id[pid]))

    efx_a = kf_a.get("effects", copy.copy(DEFAULT_EFFECTS))
    efx_b = kf_b.get("effects", copy.copy(DEFAULT_EFFECTS))

    return {
        "frame":      frame_num,
        "placements": placements,
        "effects":    lerp_effects(efx_a, efx_b, t),
    }


def render_animation() -> bytes:
    """
    Render every integer frame between the first and last keyframe,
    interpolating placements and effects between adjacent keyframes.
    Returns raw GIF bytes.
    """
    kfs = sorted_keyframes()
    first, last = kfs[0]["frame"], kfs[-1]["frame"]
    frame_duration_ms = max(1, round(1000 / st.session_state.fps))

    frames_out = []
    for fn in range(first, last + 1):
        # Find the surrounding keyframe pair
        kf_a = kf_b = None
        for i in range(len(kfs) - 1):
            if kfs[i]["frame"] <= fn <= kfs[i + 1]["frame"]:
                kf_a, kf_b = kfs[i], kfs[i + 1]
                break
        if kf_a is None:
            # fn is exactly the last keyframe
            vkf = kfs[-1]
        elif kf_a["frame"] == fn:
            vkf = kf_a
        else:
            vkf = build_virtual_keyframe(kf_a, kf_b, fn)

        img = composite_canvas(vkf)
        frames_out.append(img.convert("P", palette=Image.ADAPTIVE, colors=256))

    buf = io.BytesIO()
    frames_out[0].save(
        buf,
        format="GIF",
        save_all=True,
        append_images=frames_out[1:],
        loop=0,
        duration=frame_duration_ms,
        optimize=False,
    )
    buf.seek(0)
    return buf.read()


def composite_canvas(kf):
    """Composite all placements for a keyframe onto a black canvas, then apply effects."""
    w = st.session_state.canvas_width
    h = st.session_state.canvas_height
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    placements = sorted(kf["placements"], key=lambda p: p["layer"])
    for p in placements:
        sprite_frames = st.session_state.sprites.get(p["sprite"])
        if not sprite_frames:
            continue
        frame_idx = kf["frame"] % len(sprite_frames)
        img = sprite_frames[frame_idx].copy().convert("RGBA")
        new_w = max(1, int(img.width * p["scale"]))
        new_h = max(1, int(img.height * p["scale"]))
        img = img.resize((new_w, new_h), Image.LANCZOS)
        canvas.alpha_composite(img, dest=(int(p["x"]), int(p["y"])))
    result = canvas.convert("RGB")
    effects = kf.get("effects", DEFAULT_EFFECTS)
    return apply_effects(result, effects)


# ── Sidebar ───────────────────────────────────────────────────────────────────
st.sidebar.title("📷 IBM BOB Animation Studio")
st.sidebar.divider()

# ── Canvas Settings ───────────────────────────────────────────────────────────
st.sidebar.subheader("Canvas Settings")
st.session_state.canvas_width = st.sidebar.number_input(
    "Width (px)", min_value=1, max_value=7680,
    value=st.session_state.canvas_width, step=1,
)
st.session_state.canvas_height = st.sidebar.number_input(
    "Height (px)", min_value=1, max_value=4320,
    value=st.session_state.canvas_height, step=1,
)
st.session_state.fps = st.sidebar.number_input(
    "Frames per second", min_value=1, max_value=120,
    value=st.session_state.fps, step=1,
)

st.sidebar.divider()

# ── Sprites ───────────────────────────────────────────────────────────────────
st.sidebar.subheader("Sprites")
if st.session_state.sprites:
    for sname, sframes in list(st.session_state.sprites.items()):
        col_img, col_info, col_btn = st.sidebar.columns([1, 3, 1])
        with col_img:
            st.image(sframes[0], width=40)
        with col_info:
            st.caption(f"**{sname}** · {len(sframes)}f")
        with col_btn:
            if st.button("✕", key=f"del_sprite_{sname}"):
                del st.session_state.sprites[sname]
                # Remove placements that reference this sprite
                for kf in st.session_state.keyframes:
                    kf["placements"] = [p for p in kf["placements"] if p["sprite"] != sname]
                st.rerun()
else:
    st.sidebar.caption("No sprites yet.")

st.sidebar.subheader("Add Sprite")
sprite_name_input = st.sidebar.text_input("Sprite name", placeholder="e.g. Player, Background")
uploaded_files = st.sidebar.file_uploader(
    "Upload image(s)",
    type=["png", "jpg", "jpeg", "bmp", "webp"],
    accept_multiple_files=True,
    key=f"uploader_{st.session_state.uploader_key}",
)

def add_sprite():
    name = sprite_name_input.strip()
    if not name:
        st.sidebar.error("Please enter a sprite name.")
        return
    if not uploaded_files:
        st.sidebar.error("Please upload at least one image.")
        return
    frames = [Image.open(f).convert("RGBA") for f in uploaded_files]
    st.session_state.sprites[name] = frames
    st.session_state.uploader_key += 1

st.sidebar.button("Add Sprite", on_click=add_sprite)

st.sidebar.divider()

# ── Keyframes ─────────────────────────────────────────────────────────────────
st.sidebar.subheader("Keyframes")

kfs = sorted_keyframes()

for i, kf in enumerate(kfs):
    is_selected = (i == st.session_state.selected_kf)
    prefix = "▶ " if is_selected else "   "

    with st.sidebar.container():
        col_sel, col_num, col_copy, col_del = st.sidebar.columns([1, 3, 1, 1])

        with col_sel:
            label = "●" if is_selected else "○"
            if st.button(label, key=f"kf_sel_{i}", help="Select this keyframe"):
                st.session_state.selected_kf = i
                st.rerun()

        with col_num:
            new_frame_val = st.number_input(
                "Frame",
                min_value=0,
                value=kf["frame"],
                step=1,
                key=f"kf_num_{i}_{kf['frame']}",
                label_visibility="collapsed",
            )
            if new_frame_val != kf["frame"]:
                kf["frame"] = int(new_frame_val)
                st.rerun()

        with col_copy:
            if st.button("⧉", key=f"kf_copy_{i}", help="Duplicate keyframe"):
                copy_keyframe(i)
                st.rerun()

        with col_del:
            if st.button("✕", key=f"kf_del_{i}", help="Remove keyframe"):
                remove_keyframe(i)
                st.rerun()

st.sidebar.button("＋ Add Keyframe", on_click=add_keyframe)

st.sidebar.divider()

# ── Placement Editor ──────────────────────────────────────────────────────────
active_kf = kf_by_index(st.session_state.selected_kf)
st.sidebar.subheader(f"Placements — Frame {active_kf['frame']}")

kf_frame = active_kf["frame"]
for p in active_kf["placements"]:
    with st.sidebar.expander(p["name"], expanded=False):
        p["name"] = st.text_input("Name", value=p["name"], key=f"p_name_{kf_frame}_{p['id']}")
        p["x"] = st.number_input("X", value=p["x"], step=1, key=f"p_x_{kf_frame}_{p['id']}")
        p["y"] = st.number_input("Y", value=p["y"], step=1, key=f"p_y_{kf_frame}_{p['id']}")
        p["scale"] = st.number_input(
            "Scale", value=p["scale"], min_value=0.01, step=0.1,
            format="%.2f", key=f"p_scale_{kf_frame}_{p['id']}"
        )
        p["layer"] = st.number_input(
            "Layer", value=p["layer"], step=1, key=f"p_layer_{kf_frame}_{p['id']}"
        )
        if st.button("Remove placement", key=f"p_del_{kf_frame}_{p['id']}"):
            active_kf["placements"] = [x for x in active_kf["placements"] if x["id"] != p["id"]]
            st.rerun()

if st.session_state.sprites:
    st.sidebar.subheader("Add Placement")
    new_p_name = st.sidebar.text_input(
        "Placement name (optional)", key="new_p_name",
        placeholder="Defaults to sprite name",
    )
    sprite_choice = st.sidebar.selectbox(
        "Sprite", options=list(st.session_state.sprites.keys()), key="new_p_sprite"
    )

    def add_placement():
        name = st.session_state.new_p_name.strip() or sprite_choice
        active_kf["placements"].append({
            "id": next_placement_id(),
            "name": name,
            "sprite": sprite_choice,
            "x": 0,
            "y": 0,
            "scale": 1.0,
            "layer": len(active_kf["placements"]),
        })

    st.sidebar.button("Add to Canvas", on_click=add_placement)
else:
    st.sidebar.caption("Upload a sprite to add placements.")

st.sidebar.divider()

# ── Scene Effects ─────────────────────────────────────────────────────────────
st.sidebar.subheader(f"Scene Effects — Frame {active_kf['frame']}")

# Backfill effects key for keyframes created before this feature
if "effects" not in active_kf:
    active_kf["effects"] = copy.copy(DEFAULT_EFFECTS)

fx = active_kf["effects"]
fx["blur"] = st.sidebar.slider(
    "Blur", min_value=0.0, max_value=20.0, value=float(fx["blur"]), step=0.5,
    key=f"fx_blur_{active_kf['frame']}"
)
fx["brightness"] = st.sidebar.slider(
    "Brightness", min_value=0.0, max_value=3.0, value=float(fx["brightness"]), step=0.05,
    key=f"fx_bright_{active_kf['frame']}"
)
fx["contrast"] = st.sidebar.slider(
    "Contrast", min_value=0.0, max_value=3.0, value=float(fx["contrast"]), step=0.05,
    key=f"fx_contrast_{active_kf['frame']}"
)
fx["grayscale"] = st.sidebar.checkbox(
    "Grayscale", value=bool(fx["grayscale"]),
    key=f"fx_gray_{active_kf['frame']}"
)
fx["sepia"] = st.sidebar.checkbox(
    "Sepia", value=bool(fx["sepia"]),
    key=f"fx_sepia_{active_kf['frame']}"
)

# ── Main area — canvas only ───────────────────────────────────────────────────
st.markdown(
    """
    <style>
    [data-testid="stImage"] img {
        max-height: 70vh;
        width: 100% !important;
        object-fit: contain;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("📷 IBM BOB Animation Studio")

w = st.session_state.canvas_width
h = st.session_state.canvas_height
canvas_img = composite_canvas(active_kf)
st.image(canvas_img, use_container_width=True,
         caption=f"Frame {active_kf['frame']}  |  {w} × {h}  |  {st.session_state.fps} fps")

# ── Export ────────────────────────────────────────────────────────────────────
st.divider()
st.subheader("Export")

kfs_sorted = sorted_keyframes()
if len(kfs_sorted) >= 2:
    total_frames = kfs_sorted[-1]["frame"] - kfs_sorted[0]["frame"] + 1
    st.caption(
        f"{len(kfs_sorted)} keyframes  ·  {total_frames} rendered frames  "
        f"·  {st.session_state.fps} fps"
    )
    if st.button("🎬 Render Animation"):
        with st.spinner(f"Rendering {total_frames} frames…"):
            gif_bytes = render_animation()
        st.success(f"Done — {total_frames} frames rendered.")
        st.download_button(
            label="⬇ Download animation.gif",
            data=gif_bytes,
            file_name="animation.gif",
            mime="image/gif",
        )
else:
    st.caption("Add at least 2 keyframes to enable export.")
