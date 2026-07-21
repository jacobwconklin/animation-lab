# Animation Lab — AI Prompts

This project is a **sprite-based animation tool** built with Python and Streamlit.
Users upload images as sprites, position them on a canvas across keyframes, apply per-frame
scene effects, and export the result as a `.gif`.

The program was built step-by-step using a Generative AI coding tool (IBM Bob). Each prompt
below corresponds to one lab step. Use them in order, sending each prompt to your AI tool and
confirming the result before moving to the next.

---

## Prompt 1 — Project Scaffold

Create a new Streamlit Python web app with the following customizations:

- **App title:** _________
- **Main Background color:** _________
- **Primary color:** _________
- **Page icon** (an emoji that fits the theme): _________

This will be an app for creating animations. I will give you more instructions, for now create a blank application. You will need `streamlit`, `Pillow`, `opencv-python`, and `numpy`. Tell me how to install them and run the application.

---

## Prompt 2 — Canvas & Sprite Upload

Add a sidebar to the app with a section for canvas settings — width, height, and frames per
second — using sensible defaults. Store these settings so they persist as the user interacts
with the app. In the main area, show the canvas preview full-width but not too tall to not fit on my screen /window.

Below that, add a section in the sidebar where the user can name a sprite and upload one or
more image files for it. When they click "Add Sprite", save the sprite to memory and
automatically clear the file uploader so it is empty and ready for the next upload. In the
main area, show all uploaded sprites as small thumbnail previews with a button to remove each
one.

---

## Prompt 3 — Keyframe Editor

Add a "Keyframes" section to the sidebar. The app should start with keyframe 0 already
created. Include an "Add Keyframe" button that appends a new keyframe after the last existing
one. Each keyframe in the list should show an editable frame number field (so the user can
change it after creation), a button to copy that keyframe (duplicating all its sprite
placements to a new keyframe at frame+1), and a button to remove it. Let the user click a
keyframe to select it as the one they are editing — the selected keyframe should be visually
highlighted so it is obvious which one is active. Keep the list sorted by frame number at all
times. Store all keyframe data in memory.

In the main area, keep the canvas preview full-width. Everything else — sprite thumbnails,
the placement editor for the active keyframe, and the scene effects panel (to be added soon) — goes in the
sidebar below the keyframe list, so the sidebar scrolls independently and the canvas preview
never moves.

In the placement editor, each placed sprite should appear as a collapsible item. When
collapsed, only the placement's name is visible. When expanded, show editable fields for X
position, Y position, scale, layer order (higher numbers appear on top), and a remove button.
The name field should also be editable inside the expanded view. When adding a new placement,
show a name field above the sprite picker — if left blank, default the name to the sprite's
name. Draw sprites in layer order when compositing so that higher-layer sprites appear on top.

---

## Prompt 4 — Multi-Frame Sprites

Update the sprite upload so that when a user uploads multiple image files under one sprite
name, all of those images are stored as an ordered sequence. When rendering a frame, cycle
through the sprite's images automatically based on the frame number so that multi-image
sprites animate (like a walk cycle) while single-image sprites stay still.

---

## Prompt 5 — Scene Effects

Add a scene effects panel below the placement editor for the currently selected keyframe.
Include controls for blur, brightness, contrast, grayscale, and sepia. Store the effect
settings per keyframe in memory and apply them to the canvas preview at render time.

---

## Prompt 6 — Animation Rendering & Export

Add an export section below the canvas. When the user has at least 2 keyframes, show a
"Render Animation" button. When clicked, generate every frame between the first and last
keyframe by smoothly interpolating each sprite's position and size between keyframes. Apply
the stored effects to each frame as well.

Note: the same sprite image may be placed in the scene more than once at different positions.
Make sure every placement is rendered independently in the exported animation — do not
deduplicate or skip placements just because they share the same source sprite.

Once rendered, let the user download the result as a `.gif` file directly from the app.