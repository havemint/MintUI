# Test prompts for sd-gen

Run against your own server: `source cli/sd-gen.sh` (host from `$SD_HOST`, default 127.0.0.1).
Note: the video block uses the deprecated `--diffusion-fa`; current builds use `--flash-attn off,diffusion=on`.

sd-gen "Remove the background completely and replace it with a solid pure white background. Keep the coffee grinder exactly the same: same shape, colors, lighting and reflections. Clean, sharp edges." t3-nobg.png -i t3.png -S 42

---

# 1. Text rendering (usually the hardest part)
sd-gen 'a vintage enamel sign on a brick wall that reads "OPEN 24 HOURS", warm street light, shallow depth of field' t1.png -S 42

# 2. People and hands
sd-gen 'close-up portrait of an elderly fisherman mending a net, weathered hands, natural window light, 85mm photograph' t2.png -S 42

# 3. Product photo
sd-gen 'studio product shot of a matte black coffee grinder on a marble counter, soft rim light, minimal background, commercial photography' t3.png -S 42

# 4. Complex scene with many objects
sd-gen 'a cluttered inventor workshop at night: brass gears, a glowing blue vacuum tube, a sleeping orange cat on a workbench, rain on the window' t4.png -S 42

# 5. Illustration style
sd-gen 'flat vector illustration of a trail runner crossing a ridge at dawn, bold shapes, limited palette of teal, orange and cream' t5.png -S 42

# 6. Architecture / perspective
sd-gen 'modern concrete and timber house cantilevered over a forest ravine, golden hour, wide-angle architectural photograph' t6.png -S 42

---

# --- Text and typography ---
# 1. Long text and small print
sd-gen 'a hand-painted bakery storefront with the sign "FRESH BREAD DAILY" and a chalkboard menu listing "Croissant 2.50, Baguette 1.80, Espresso 2.00", morning light, photograph' s1.png -S 42

# 2. Cyrillic text (many models fail here)
sd-gen 'a vintage travel poster with the headline "ПЛОВДИВ" and the tagline "Градът на седемте хълма", art deco style, bold colors' s2.png -S 42

# --- Counting and spatial logic ---
# 3. Exact counts and positions
sd-gen 'a wooden table with exactly three red apples on the left, two green pears in the middle, and one yellow lemon on the right, a blue ceramic bowl behind them, top-down view' s3.png -S 42

# 4. Many people, small faces
sd-gen 'a busy farmers market from above, dozens of shoppers with colorful umbrellas, stalls of vegetables, rain, shallow puddles reflecting the stalls' s4.png -S 42 -r 1344x768

# --- Hands, anatomy and action ---
# 5. Complex hands
sd-gen 'a pianist mid-performance, both hands visible on the keys, dramatic side lighting, concert hall, long exposure motion blur on the fingers' s5.png -S 42

# --- Materials and light ---
# 6. Glass, reflections, caustics
sd-gen 'a glass of water and a crystal decanter on a mirror table, sunlight creating caustic patterns, macro photograph, ultra detailed' s6.png -S 42

# 7. Mirror and consistency
sd-gen 'a woman holding a red umbrella standing in front of a large mirror, the reflection shows her from behind, both consistent, moody lighting' s7.png -S 42

# --- Long, layered composition ---
# 8. Prompt-following under load
sd-gen 'an astronaut in a vintage orange suit, sitting at a diner counter on a desert planet with two moons, eating a stack of pancakes, a robot waitress pouring coffee, neon sign reading "MOON DINER" in the window, warm retro 1970s film look' s8.png -S 42 -r 1344x768

# --- Edit mode ---
# 9. Time-of-day change on an existing image
sd-gen 'Change the scene to night with a starry sky and lit windows. Keep the composition and every object in the same place.' s9.png -i t6.png -S 42

# 10. Object insertion with matching style
sd-gen 'Add a small red fox sitting on the foreground rocks, matching the existing lighting and perspective. Change nothing else.' s10.png -i t6.png -S 42

---

STYLE='risograph-style flat illustration, grainy print texture, limited palette of deep teal, burnt orange, cream and charcoal, bold simple shapes, soft paper texture, centered composition, no text'

i=1
while IFS= read -r subject; do
  sd-gen "$subject, $STYLE" "series-$(printf %02d $i).png" -r 1024x1024 -S 7 </dev/null
  i=$((i+1))
done <<'EOF'
a trail runner crossing a ridge at dawn
a lone alpine cabin with smoking chimney in fresh snow
a red fox curled up asleep under a pine tree
a mountain lake with a small wooden rowing boat
a hiker's backpack, boots and thermos resting on a rock
a night sky over a campsite with a glowing tent
a steam train crossing a stone viaduct in autumn
a lighthouse on a cliff during a storm
EOF

---

sd-gen "a young woman with a red beanie and teal jacket, risograph style" hero.png -S 7
sd-gen "The same woman, same outfit and style, now drinking coffee at a mountain cafe. Keep her face and clothing identical." hero-02.png -i hero.png -S 7

---

# 1. Isometric 3D diorama
sd-gen 'isometric 3D render of a tiny mountain village on a floating square island, miniature houses, pine trees, a small waterfall, soft studio lighting, clean pastel colors, tilt-shift depth of field, high detail' d1.png -S 42

# 2. Clay / plasticine look
sd-gen 'a cute 3D claymation fox wearing a tiny red scarf, plasticine texture with visible fingerprints, soft shadows, shallow depth of field, studio backdrop' d2.png -S 42

# 3. Glossy 3D icon
sd-gen 'a 3D rendered app icon of a rocket, soft glossy plastic, rounded edges, subtle gradient, ambient occlusion, centered on a plain light background, no text' d3.png -S 42

# 4. Product-style render with materials
sd-gen 'photorealistic 3D render of a translucent glass sneaker with brushed metal accents on a reflective black floor, studio lighting, ray-traced reflections, 85mm lens' d4.png -S 42

# 5. Low-poly / voxel
sd-gen 'low-poly 3D landscape of a lake at sunset, faceted geometric mountains, flat shaded triangles, warm orange and teal gradient sky' d5.png -S 42

# 6. Turnaround sheet (useful input for image-to-3D tools)
sd-gen 'character turnaround sheet of a stylized 3D robot explorer: front view, side view and back view side by side, same character, neutral A-pose, plain white background, even lighting, no shadows' d6.png -S 42 -r 1344x768

---

STYLE='studio product render, soft key light, seamless light grey background, 85mm lens, ultra detailed, no text'
i=1
while IFS= read -r idea; do
  sd-gen "$idea, $STYLE" "pd-concept-$(printf %02d $i).png" -r 1024x1024 -S -1 </dev/null
  i=$((i+1))
done <<'EOF'
a compact espresso machine, rounded monolithic body, matte sage green, brushed brass portafilter
a compact espresso machine, brutalist concrete and black steel, exposed gauge
a compact espresso machine, retro 1960s Braun-style design, cream plastic, orange dial
a compact espresso machine, translucent glass body showing the internals, minimal Scandinavian
EOF

---

# Color/material variants
sd-gen "Same product, same shape and camera angle. Change the body to matte terracotta ceramic with a walnut wood handle. Change nothing else." pd-terracotta.png -i pd-concept-01.png -S 42

# Lifestyle context
sd-gen "Place this exact product on a kitchen counter in a bright modern apartment, morning light, a cup and croissant nearby. Keep the product unchanged." pd-lifestyle.png -i pd-concept-01.png -S 42

# Different angles
sd-gen "Show the same product from a three-quarter rear view on the same grey background. Keep every design detail consistent." pd-rear.png -i pd-concept-01.png -S 42

---

# Exploded view
sd-gen 'exploded view technical illustration of a compact espresso machine, parts floating apart along a vertical axis, clean white background, thin leader lines, isometric' pd-exploded.png -S 42

# Sketch-to-render: give it a hand sketch as input
sd-gen "Turn this sketch into a photorealistic product render. Keep the exact silhouette and proportions. Matte black finish, studio lighting." pd-render.png -i my-sketch.png -S 42

# Packaging mockup (avoid relying on exact text)
sd-gen 'a minimalist cardboard packaging box for a coffee grinder on a table, embossed geometric pattern, soft shadow, no text' pd-box.png -S 42

---

# 1. Event flyer (A4-ish portrait)
sd-gen 'a vertical event flyer for a summer jazz night, bold headline "JAZZ ON THE ROOF", smaller line "Fri 12 July · 8 PM", a saxophone silhouette in warm orange and deep navy, grainy screen-print style, strong hierarchy, generous margins' f1.png -r 768x1088 -S 42

# 2. Sale banner (wide e-commerce strip)
sd-gen 'a wide promotional banner with the large text "SUMMER SALE -40%", bright coral and cream colors, playful geometric shapes, a pair of sunglasses and a palm leaf on the right, clean empty space on the left' f2.png -r 1536x512 -S 42

# 3. Website hero banner with room for your own text
sd-gen 'a wide website hero image of a modern co-working space with warm window light, plants, soft depth of field, the left third of the image calm and uncluttered for overlaid text, no text in the image' f3.png -r 1536x512 -S 42

# 4. Social post (4:5)
sd-gen 'an Instagram post design for a new coffee shop opening, headline "NOW OPEN", flat illustration of a steaming cup, terracotta and cream palette, rounded shapes, lots of breathing room' f4.png -r 864x1088 -S 42

# 5. Conference poster
sd-gen 'a minimalist conference poster for "FUTURE OF WEB 2026", bold sans-serif title top-left, abstract gradient mesh in violet and electric blue, a thin grid of lines, small text row at the bottom "Berlin · 14-15 Oct"' f5.png -r 768x1088 -S 42

# 6. Restaurant menu cover
sd-gen 'an elegant menu cover for an Italian trattoria, the word "Trattoria Bella" in a classic serif font, hand-drawn olive branch border, cream paper texture, dark green ink, centered layout' f6.png -r 768x1088 -S 42

---

# 1. Mascot concept: original character, 3D platformer style
sd-gen 'a 3D rendered game mascot: a small round otter explorer with oversized brass goggles, a patchwork scarf and tiny leather boots, expressive big eyes, glossy stylized fur, friendly pose, soft studio lighting, plain light background, stylized 3D animation look' g1.png -S 42

# 2. Turnaround sheet (front / side / back)
sd-gen 'character turnaround sheet of a stylized 3D otter explorer with brass goggles and a patchwork scarf: front, side and back views side by side, same character, neutral pose, plain white background, even lighting' g2.png -r 1344x768 -S 42

# 3. Expression sheet
sd-gen 'expression sheet of a stylized 3D otter explorer with goggles: six faces in a grid (happy, surprised, determined, sad, laughing, sleepy), consistent style, plain background' g3.png -r 1344x768 -S 42

# 4. Enemy design
sd-gen 'a grumpy walking acorn enemy for a 3D platformer, thorny cap helmet, tiny stubby legs, angry eyebrows, glossy plastic look, bright saturated colors, game concept art' g4.png -S 42

# 5. Level environment
sd-gen 'a colorful 3D platformer level: floating grass islands connected by wooden bridges, giant mushrooms, waterfalls falling into clouds, collectible glowing gems, bright blue sky, stylized low-saturation shadows, game screenshot' g5.png -r 1344x768 -S 42

# 6. Collectibles and UI icons
sd-gen 'a set of six 3D game collectible icons on a plain background: a golden acorn, a blue gem, a red heart, a green leaf token, a purple star, a silver key, glossy plastic style, consistent lighting, evenly spaced grid' g6.png -r 1344x768 -S 42

# 7. Pixel-art sprite sheet (2D)
sd-gen 'pixel art sprite sheet of an otter hero: idle, run, jump and fall poses in a row, 32-bit style, limited palette, transparent-looking plain background' g7.png -r 1344x768 -S 42

# 8. Keep the character consistent in new scenes
sd-gen 'The same otter character with goggles and patchwork scarf, now swimming through a glowing underwater cave. Keep the face, colors and proportions identical.' g8.png -i g1.png -S 42

---

# 1. Exterior concept render
sd-gen 'modern minimalist house with a cantilevered concrete and timber volume over a forest ravine, floor-to-ceiling glazing, golden hour, wide-angle architectural photograph, 24mm tilt-shift lens, ultra detailed' a1.png -r 1344x768 -S 42

# 2. Interior
sd-gen 'double-height living room with exposed oak beams, a stone fireplace, large steel-framed windows facing a garden, linen sofas, warm afternoon light, interior design photography' a2.png -r 1344x768 -S 42

# 3. Renovation concept (old structure, new use)
sd-gen 'a restored old stone barn converted into a home, weathered stone walls kept intact, a slim black steel-framed glass extension, a wooden terrace, soft overcast light, architectural photograph' a3.png -r 1344x768 -S 42

# 4. Elevation drawing
sd-gen 'architectural elevation drawing of a two-storey timber house, black linework on white, thin lines, hatching for materials, scale figure beside the door, clean technical drawing style' a4.png -r 1344x768 -S 42

# 5. Floor plan (concept only)
sd-gen 'architectural floor plan of a small two-bedroom house, top-down, black walls on white, labelled rooms "LIVING", "KITCHEN", "BED", "BATH", simple furniture symbols, clean technical drawing' a5.png -r 1024x1024 -S 42

# 6. Axonometric cutaway
sd-gen 'axonometric cutaway of a small three-level house showing the rooms, staircase and roof structure, clean white background, thin outlines, soft pastel fills' a6.png -S 42

# 7. Urban scale
sd-gen 'aerial view of a new low-rise riverside neighbourhood with courtyards, green roofs, pedestrian bridges and tree-lined streets, late afternoon light, architectural visualization' a7.png -r 1344x768 -S 42

---

# Sketch to render (keep the geometry)
sd-gen "Turn this sketch into a photorealistic architectural render. Keep the exact massing, openings and proportions. Timber cladding and concrete base, overcast light." a8.png -i my-sketch.png -S 42

# Same building, different conditions
sd-gen "Same building and camera angle, now at dusk with warm interior lights on and light snow. Change nothing else." a9.png -i a1.png -S 42

# Material variants
sd-gen "Same building, replace the timber cladding with dark charred wood and keep everything else identical." a10.png -i a1.png -S 42

---

sd-gen 'a flat website hero section screenshot filling the whole image, no device frame. Top navigation: logo "Taskly" on the left, links "Features" and "Pricing", and a purple button "Sign up" on the right. Left side: one very large bold headline on two lines reading "Plan your" and "week fast", below it a small subheadline "Tasks for busy teams", and a purple button "Start free". Right side: a clean phone app mockup with gray placeholder bars instead of text. Soft lavender to blue gradient, modern UI design, crisp sans-serif typography' w1c.png -r 1536x864 -S 42

sd-gen '<same prompt as above>' w1c8.png -r 1536x864 -S 42 -s 8

sd-gen 'a flat website hero background: soft lavender to blue gradient, a clean app mockup card on the right with gray placeholder bars and avatars, a large empty area on the left, no text anywhere' w1d.png -r 1536x864 -S 42

---

STYLE='flat modern illustration style, soft gradients, rounded shapes, palette of deep indigo, violet, warm coral and cream, subtle grain, clean and minimal, no text, no letters, no numbers'
H=${SD_HOST:-127.0.0.1}

# --- Hero and section backgrounds ---
# Hero illustration with empty space for copy
sd-gen "wide hero illustration of abstract floating dashboard cards, charts and a small rocket above soft clouds, large calm empty area on the left, $STYLE" el-hero.png -r 1536x512 -S 42 -H $H

# Subtle section background
sd-gen "a seamless abstract mesh gradient background, very low contrast, soft indigo and peach, fine grain, no objects, no text" el-bg.png -r 1536x512 -S 42 -H $H

# --- Feature illustrations (a matching set) ---
sd-gen "isometric illustration of a calendar with checked tasks and a clock, $STYLE" el-feature-1.png -r 1024x1024 -S 42 -H $H
sd-gen "isometric illustration of a chat window with speech bubbles and a paper plane, $STYLE" el-feature-2.png -r 1024x1024 -S 42 -H $H
sd-gen "isometric illustration of a shield with a lock and a cloud, $STYLE" el-feature-3.png -r 1024x1024 -S 42 -H $H

# --- People: testimonials / team ---
sd-gen "friendly headshot portrait of a smiling woman in her thirties, natural window light, soft neutral background, professional photograph, shoulders up" el-avatar-1.png -r 768x768 -S 42 -H $H
sd-gen "friendly headshot portrait of a middle-aged man with glasses and a warm smile, soft neutral background, professional photograph, shoulders up" el-avatar-2.png -r 768x768 -S 7 -H $H

# --- Utility illustrations ---
# 404 / empty state
sd-gen "a lost little astronaut floating next to a broken signpost with no writing, soft stars, $STYLE" el-404.png -r 1024x1024 -S 42 -H $H

# Newsletter / CTA banner
sd-gen "wide call-to-action banner background: a paper plane flying over soft hills with a sunrise gradient, calm empty area on the right, $STYLE" el-cta.png -r 1536x512 -S 42 -H $H

# --- Product and texture assets ---
# Floating app card (to place over a section)
sd-gen "a single floating rounded app card made of simple bars, a circular chart and a small avatar, soft drop shadow, plain light background, no text" el-card.png -r 1024x768 -S 42 -H $H

# Social share image (OG)
sd-gen "abstract social share image: bold geometric shapes and a big soft gradient circle, calm empty space for a title, $STYLE" el-og.png -r 1216x640 -S 42 -H $H

# Pattern tile
sd-gen "a seamless repeating pattern of small geometric shapes (circles, half-circles, dots) in indigo and coral on cream, flat design, no text" el-pattern.png -r 1024x1024 -S 42 -H $H

---

STYLE='single black icon glyph centered on a plain white background, flat monochrome, uniform thick rounded stroke, geometric and minimal, simple silhouette, generous padding, no shading, no gradients, no text'
H=${SD_HOST:-127.0.0.1}
mkdir -p icons

for name in "house" "magnifying glass" "shopping cart" "user profile" "heart" "bell" "gear" "envelope" "chat bubble" "calendar" "cloud upload" "camera" "lock" "download arrow" "trash bin" "pencil"; do
  file="icons/$(echo $name | tr ' ' '-').png"
  sd-gen "$name icon, line style, $STYLE" "$file" -r 512x512 -S 42 -H $H </dev/null
done

sd-gen 'a sheet of nine black line icons in a 3x3 grid on a white background: home, search, cart, user, heart, bell, gear, mail, calendar, uniform stroke weight, rounded caps, equal size, evenly spaced, no labels, no text' icon-sheet.png -r 1024x1024 -S 42

---

H=${SD_HOST:-127.0.0.1}
for style in "geometric monoline sans-serif, perfect circles and straight lines" "high-contrast elegant serif with sharp wedge serifs" "rounded friendly bold display, soft corners" "stencil industrial condensed, bold slab" "brush-pen hand-lettered with ink texture"; do
  slug=$(echo "$style" | cut -c1-20 | tr ' ,' '__')
  sd-gen "a single large black capital letter \"R\" in $style, centered on a plain white background, flat specimen, no other text" "type-R-$slug.png" -r 768x768 -S 42 -H $H </dev/null
done

sd-gen 'type specimen sheet: the alphabet in capital letters "ABCDEFGHIJKLM" in a geometric monoline sans-serif, evenly spaced on one line, black on white, flat' type-sheet.png -r 1536x512 -S 42

---

H=${SD_HOST:-127.0.0.1}

# --- Brand and logo exploration (marks only, no words) ---
sd-gen 'logo mark concept sheet: nine simple geometric emblems for a mountain trail brand in a 3x3 grid, monochrome black on white, bold flat shapes, no letters' b1.png -r 1024x1024 -S 42 -H $H

# --- Packaging ---
sd-gen 'three product packaging boxes for an artisan tea brand standing in a row, matte kraft paper with a single colored geometric pattern each, soft studio light, minimal, no text' b2.png -r 1344x768 -S 42 -H $H

# --- Apparel / T-shirt graphics ---
sd-gen 'a vintage-style t-shirt graphic of a mountain sunrise with a bold circular badge shape, three-color screen-print look, distressed texture, isolated on a plain background, no text' b3.png -r 1024x1024 -S 42 -H $H

# --- Textile and wallpaper patterns ---
sd-gen 'a seamless repeating botanical pattern of ferns and berries, muted forest green and cream, hand-drawn linocut style, flat' b4.png -r 1024x1024 -S 42 -H $H

# --- Interior / furniture ---
sd-gen 'a modern lounge chair design in curved walnut plywood with a cream boucle cushion, three-quarter view, white studio background, product render' b5.png -r 1024x1024 -S 42 -H $H

# --- Jewelry ---
sd-gen 'a macro product photo of a hammered gold ring with a small emerald, on dark velvet, soft rim light, ultra detailed' b6.png -r 1024x1024 -S 42 -H $H

# --- Vehicles / concept art ---
sd-gen 'concept art of a compact electric camper van with a pop-up roof, matte olive green, desert road at golden hour, three-quarter front view, automotive photography' b7.png -r 1344x768 -S 42 -H $H

# --- Tabletop / RPG ---
sd-gen 'top-down fantasy dungeon map with stone corridors, a round chamber with a dais, torches and scattered bones, hand-painted battle-map style, no text' b8.png -r 1024x1024 -S 42 -H $H

# --- Storyboard / comic panels ---
sd-gen 'a storyboard frame in loose ink and gray marker: a lone cyclist climbing a switchback road toward a fog-covered pass, wide shot, cinematic composition, no text' b9.png -r 1344x768 -S 42 -H $H

---

for r in 1024x1024 1280x1280 1536x1536 1792x1792 2048x2048; do
  echo "== $r"
  sd-gen 'a detailed mountain village at sunrise, photograph' "size-$r.png" -r $r -S 42
  systemctl is-active sd-server
done

---

~/sd-cpp/build/bin/sd-cli -M vid_gen \
  --diffusion-model wan2.2_ti2v_5B_fp16.safetensors \
  --vae wan2.2_vae.safetensors \
  --t5xxl umt5-xxl-encoder-Q8_0.gguf \
  -p "a red fox walking through snowy forest at dawn, cinematic, slow camera pan" \
  --cfg-scale 6.0 --sampling-method euler --flow-shift 3.0 \
  -W 480 -H 832 --video-frames 33 \
  --diffusion-fa --offload-to-cpu \
  -o fox.avi 2>&1 | tee wan.log

... same command as above, adding: -i ~/some-image.png

---

sd-gen "linocut print of a mountain village at dawn, bold black ink, two-color orange and cream, visible carving texture" s1.png -r 1024x1024
sd-gen "risograph poster of a trail runner on a ridge, grainy halftone, misregistered pink and teal layers, off-white paper" s2.png -r 1024x1024
sd-gen "cyanotype photogram of ferns and wildflowers, deep Prussian blue, white silhouettes, botanical print" s3.png -r 1024x1024
sd-gen "stained glass window of a fox in a forest, leaded lines, jewel tones, backlit by sunlight" s4.png -r 1024x1024
sd-gen "papercraft diorama of a snowy cabin, layered cut paper, soft shadows, tilt-shift macro photo" s5.png -r 1024x1024
sd-gen "claymation scene of a small fox baking bread, plasticine texture, fingerprints visible, warm studio lighting" s6.png -r 1024x1024
sd-gen "vintage travel poster of the Rila mountains, flat gouache colors, art deco lettering style, no text" s7.png -r 768x1024

---

sd-gen "top-down flat lay of energy gels, dates, banana and salted nuts on a rustic wooden table, natural window light, food photography" f1.png -r 1024x1024
sd-gen "ultra runner drinking from a soft flask at a mountain aid station at sunrise, candid documentary photo, 35mm" f2.png -r 1024x768
sd-gen "finisher medal and race bib on a stone wall, shallow depth of field, golden hour, product photography" f3.png -r 1024x768

---

sd-gen "isometric low-poly tavern building, game asset, plain light gray background, soft shadows, clean edges" g1.png -r 1024x1024
sd-gen "pixel art sprite sheet of an original knight character, 4 walking frames in a row, side view, transparent-looking flat green background, 32-bit style" g2.png -r 1024x512
sd-gen "set of 9 fantasy RPG item icons in a 3x3 grid: potion, sword, key, scroll, shield, gem, bow, ring, helmet, painted style, dark background" g3.png -r 1024x1024

---

sd-gen "exploded view of a mechanical watch, parts floating apart along a vertical axis, labeled-free technical illustration, white background" t1.png -r 1024x1024
sd-gen "blueprint style cutaway of a stone cottage, white linework on blue paper, architectural section drawing, no text" t2.png -r 1280x768

---

# Cyrillic text
sd-gen "a wooden sign that says \"ДОБРЕ ДОШЛИ\" in carved letters, mountain trail background" x1.png -r 1024x768
# Counting
sd-gen "exactly five red apples in a row on a white table, evenly spaced, studio photo" x2.png -r 1024x512
# Spatial relations
sd-gen "a blue cube on the left, a yellow sphere in the middle, a green pyramid on the right, on a white table" x3.png -r 1024x512
# Hands
sd-gen "close-up of two hands tying running shoe laces, detailed fingers, natural light" x4.png -r 1024x1024
# Reflections
sd-gen "a red fox standing at the edge of a still lake, perfect mirror reflection in the water, dawn" x5.png -r 1024x768
# Controllability: same seed, one word changed
sd-gen "a red fox sitting in a meadow, photograph" x6a.png -S 7
sd-gen "a gray fox sitting in a meadow, photograph" x6b.png -S 7

---

sd-gen "same scene at night, moonlight, keep the composition" e1.png -i lake.png
sd-gen "same scene in winter, snow-covered, keep the composition" e2.png -i lake.png
sd-gen "restore and colorize this old photograph, natural colors, remove scratches" e3.png -i old-photo.png
sd-gen "turn this rough sketch into a polished 3D render, keep the layout" e4.png -i sketch.png
sd-gen "redesign this room in Scandinavian style, keep the walls and windows" e5.png -i room.png
sd-gen "the same character shown from the back, same outfit and colors" e6.png -i character.png

---

sd-gen "a campfire at night in a forest, flames, photo" f00.png -S 42 -r 768x768
sd-gen "same campfire, flames leaning left, keep everything else identical" f01.png -i f00.png
sd-gen "same campfire, flames leaning right, keep everything else identical" f02.png -i f01.png
sd-gen "same campfire, flames tall and straight, keep everything else identical" f03.png -i f02.png
ffmpeg -framerate 6 -i f%02d.png -vf "split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse" -loop 0 fire.gif

---

sd-gen "a cat sitting on a windowsill, eyes open, photo" c0.png -S 7
sd-gen "a cat sitting on a windowsill, eyes closed, photo" c1.png -S 7
ffmpeg -framerate 2 -i c%d.png -loop 0 blink.gif

---

cd ~/sd-cpp/qwen
qgen() {  # usage: qgen "prompt" out.png [WxH as W H]
  ~/sd-cpp/build/bin/sd-cli \
    --diffusion-model Qwen_Image-Q8_0.gguf \
    --vae qwen_image_vae.safetensors \
    --llm Qwen2.5-VL-7B-Instruct.Q8_0.gguf \
    -p "$1" --cfg-scale 2.5 --sampling-method euler --flow-shift 3 \
    --offload-to-cpu --flash-attn off,diffusion=on \
    -W "${3:-1280}" -H "${4:-768}" -o "$2" 2>&1 | grep -E "it -|sampling completed|save result"
}

qgen() {  # usage: qgen "prompt" out.png [W] [H] [CFG] [STEPS]
  ~/sd-cpp/build/bin/sd-cli \
    --diffusion-model Qwen_Image-Q8_0.gguf --vae qwen_image_vae.safetensors \
    --llm Qwen2.5-VL-7B-Instruct.Q8_0.gguf \
    -p "$1" -n "gibberish text, extra buttons, extra menu items, small unreadable text, random icons, lorem ipsum, watermark, clutter" \
    --cfg-scale "${5:-3.5}" --steps "${6:-30}" --sampling-method euler --flow-shift 3 \
    --offload-to-cpu --flash-attn off,diffusion=on \
    -W "${3:-1280}" -H "${4:-768}" -o "$2" 2>&1 | grep -E "it -|sampling completed|save result"
}

qgen "website landing page mockup for a trail running shoe brand, clean modern design, large hero photo of a runner on a mountain ridge, navigation bar with the words \"Home\" \"Shop\" \"About\", big headline reads exactly \"Run Higher\", one orange button reads exactly \"Shop Now\", white background" web1.png

qgen "SaaS pricing page mockup, three pricing cards side by side, card titles read exactly \"Basic\" \"Pro\" \"Team\", prices read exactly \"\$9\" \"\$29\" \"\$99\", each card has a button reading exactly \"Start\", page headline reads exactly \"Simple Pricing\", clean flat design, purple and white" web2.png

qgen "web dashboard UI mockup, left sidebar with menu items \"Overview\" \"Reports\" \"Users\" \"Settings\", top bar with the title \"Analytics\" and a search box, four stat cards labeled \"Visitors\" \"Sales\" \"Orders\" \"Growth\" with numbers \"12.4k\" \"\$8,920\" \"342\" \"+18%\", line chart below, dark theme" web3.png

qgen "website hero section mockup for a Bulgarian bakery, big headline reads exactly \"Прясен хляб всеки ден\", navigation bar with \"Начало\" \"Меню\" \"Контакти\", orange button reads exactly \"Поръчай\", warm photo of bread, clean modern design" web4.png

qgen "website landing page mockup, minimal design. The header contains ONLY a small logo on the left and three text links \"Home\" \"Shop\" \"About\" on the right, nothing else, no buttons in the header. Large hero photo of a runner on a mountain ridge. Headline reads exactly \"Run Higher\". One orange button reads exactly \"Shop Now\". The rest of the page is empty white space, no other text, no other buttons" web1b.png

qgen "clean website wireframe mockup, header with a small logo placeholder and three short gray bars as menu links, large hero image placeholder, one big headline made of a thick gray bar, a subtitle made of two thin gray bars, one orange rounded button with a gray bar inside, lots of white space, flat minimal UI design" web1c.png
