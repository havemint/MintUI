# MintUI prompt library

Every example on the web UI's **Examples** page comes from this file, and every block is also a
runnable shell script. Load the client first, then paste any block into a terminal:

    source cli/mint.sh          # talks to sd-server on $SD_HOST, default 127.0.0.1

Without `-m` a command uses the default model, FLUX.2 klein 9B (4 steps, CFG 1), the only one that
can edit images (`-i`). `-m z-image-turbo` (8 steps) is another fast model, good at photos and short
lettering; `-m qwen-image` (20 steps, CFG 3) follows long layout instructions but takes minutes per image.
All images are AI-generated.
Fixed seeds (`-S`) make every result reproducible; use `-S -1` for a new image each run.
The Animations blocks show the frame-by-frame commands; `mint-anim` does the same in one command
(`mint-anim --help`).

Format for contributors: `---` separates blocks, `## Name` starts a category, and a `# comment`
directly above a command becomes that example's title. Rebuild the page with
`python3 webui/build_examples.py` and render missing images with `python3 scripts/render_examples.py`.

---

## Basics

# Product photo
mint-gen 'studio product shot of a matte black coffee grinder on a marble counter, soft rim light, minimal background, commercial photography' basics-grinder.png -S 42

# Portrait with hands
mint-gen 'close-up portrait of an elderly fisherman mending a net, weathered hands, natural window light, 85mm photograph' basics-fisherman.png -S 42

# Complex scene with many objects
mint-gen 'a cluttered inventor workshop at night: brass gears on the wall, a glowing blue vacuum tube, one single orange cat asleep and curled up on the workbench, rain on the window' basics-workshop.png -S 3

# Flat illustration
mint-gen 'flat vector illustration of a trail runner crossing a ridge at dawn, bold shapes, limited palette of teal, orange and cream' basics-runner.png -S 42

# Architecture and perspective
mint-gen 'modern concrete and timber house cantilevered over a forest ravine, golden hour, wide-angle architectural photograph' basics-house.png -S 42

# Landscape
mint-gen 'a calm mountain lake with pine trees at golden hour, soft mist on the water, landscape photograph' basics-lake.png -S 42

---

## Image editing

# Remove the background
mint-gen 'Remove the background completely and replace it with a solid pure white background. Keep the coffee grinder exactly the same: same shape, colors, lighting and reflections. Clean, sharp edges.' edit-grinder-white.png -i basics-grinder.png -S 42

# Day to night
mint-gen 'Change the scene to night with a starry sky and lit windows. Keep the composition and every object in the same place.' edit-house-night.png -i basics-house.png -S 42

# Add an object that matches the scene
mint-gen 'Add a small red fox sitting on the foreground rocks, matching the existing lighting and perspective. Change nothing else.' edit-house-fox.png -i basics-house.png -S 42

# Change the season
mint-gen 'same scene in winter, snow-covered trees and a frozen shore, keep the composition' edit-lake-winter.png -i basics-lake.png -S 42

# Moonlight
mint-gen 'same scene at night, moonlight on the water, keep the composition' edit-lake-night.png -i basics-lake.png -S 42

# A sketch to start from
mint-gen 'a rough pencil sketch of a compact espresso machine on white paper, loose construction lines, side view' edit-sketch.png -S 42

# Sketch to product render
mint-gen 'Turn this sketch into a photorealistic product render. Keep the exact silhouette and proportions. Matte black finish, studio lighting.' edit-sketch-render.png -i edit-sketch.png -S 42

# Sketch to watercolor
mint-gen 'turn this sketch into a watercolor illustration, soft washes of warm color, white paper, keep the linework and layout' edit-sketch-watercolor.png -i edit-sketch.png -S 42

---

## Text and lettering

# Short sign text (Z-Image Turbo spells best)
mint-gen 'a vintage enamel sign on a brick wall that reads exactly "OPEN 24 HOURS" in large uppercase sans-serif letters, warm street light, shallow depth of field' text-sign.png -m z-image-turbo -r 1024x1024 -S 42

# Storefront with two strings
mint-gen 'a hand-painted bakery storefront with the sign "FRESH BREAD DAILY" and a chalkboard menu listing "Croissant 2.50, Baguette 1.80, Espresso 2.00", morning light, photograph' text-bakery.png -m z-image-turbo -r 1024x1024 -S 4

# Neon sign in a busy scene
mint-gen 'an astronaut in a vintage orange suit, sitting at a diner counter on a desert planet with two moons, eating a stack of pancakes, a robot waitress pouring coffee, neon sign reading "MOON DINER" in the window, warm retro 1970s film look' text-diner.png -m z-image-turbo -r 1344x768 -S 42

# Cyrillic lettering
mint-gen 'a wooden sign that reads exactly "ДОБРЕ ДОШЛИ" in large carved letters, mountain trail background' text-cyrillic.png -m z-image-turbo -r 1024x768 -S 42

# The same sign with klein 9B, for comparison
mint-gen 'a vintage enamel sign on a brick wall that reads exactly "OPEN 24 HOURS" in large uppercase sans-serif letters, warm street light, shallow depth of field' text-sign-klein9b.png -r 1024x1024 -S 42

---

## Hard cases

# Exact counts and positions (counting fails: two apples, not three, on every seed tried)
mint-gen 'a wooden table with exactly three red apples on the left, two green pears in the middle, and one yellow lemon on the right, a blue ceramic bowl behind them, top-down view' hard-counting.png -S 42

# Spatial relations
mint-gen 'a blue cube on the left, a yellow sphere in the middle, a green pyramid on the right, on a white table' hard-shapes.png -r 1024x512 -S 42

# Crowd with small faces
mint-gen 'a busy farmers market from above, dozens of shoppers with colorful umbrellas, stalls of vegetables, rain, shallow puddles reflecting the stalls' hard-market.png -r 1344x768 -S 42

# Hands on a keyboard (hands come out right; the keys do not: black keys not in groups of 2 and 3)
mint-gen 'a pianist mid-performance seen from the side, his two hands on the keys of a black grand piano, five fingers on each hand, dramatic side lighting, concert hall in the background' hard-pianist.png -S 3

# Hands up close
mint-gen 'close-up of two hands tying running shoe laces, detailed fingers, natural light' hard-laces.png -r 1024x1024 -S 42

# Glass and caustics
mint-gen 'a glass of water and a crystal decanter on a mirror table, sunlight creating caustic patterns, macro photograph, ultra detailed' hard-glass.png -S 42

# Mirror consistency
mint-gen 'a woman holding a red umbrella stands with her back to us in front of a large antique mirror; in the mirror we see her reflection facing us, her face and the front of her dress, holding the same red umbrella; moody lighting' hard-mirror.png -S 3

# Water reflection
mint-gen 'one single red fox standing at the edge of a still lake, seen from the side, its mirror reflection upside down in the water below it, dawn' hard-reflection.png -r 1024x768 -S 1

# Same seed, one word changed: red fox
mint-gen 'a red fox sitting in a meadow, photograph' hard-fox-red.png -S 7

# Same seed, one word changed: gray fox
mint-gen 'a gray fox sitting in a meadow, photograph' hard-fox-gray.png -S 7

---

## Consistent series

STYLE='risograph-style flat illustration, grainy print texture, limited palette of deep teal, burnt orange, cream and charcoal, bold simple shapes, soft paper texture, centered composition, no text'

i=1
while IFS= read -r subject; do
  mint-gen "$subject, $STYLE" "series-$(printf %02d $i).png" -r 1024x1024 -S 7 </dev/null
  i=$((i+1))
done <<'EOF'
a trail runner crossing a ridge at dawn
one single small alpine cabin with a smoking chimney in fresh snow
a red fox curled up asleep under a pine tree
a mountain lake with a small wooden rowing boat
a hiker's backpack, boots and thermos resting on a rock
a night sky over a campsite with a glowing tent
a steam train crossing a stone viaduct in autumn
a lighthouse on a cliff during a storm
EOF

# A character
mint-gen 'a young woman with a red beanie and teal jacket, risograph style' series-hero.png -S 7

# The same character in a new scene
mint-gen 'The same woman, same outfit and style, now drinking coffee at a mountain cafe. Keep her face and clothing identical.' series-hero-cafe.png -i series-hero.png -S 7

# The same character from the back
mint-gen 'Turn her around: the same woman seen from directly behind. We see the back of her red beanie, her long black hair falling down over the back of the teal jacket, and the plain back of the jacket with a center seam. No face, no buttons, no pockets visible. Same risograph style and colors, plain background.' series-hero-back.png -i series-hero.png -S 3

---

## Art styles

# Linocut
mint-gen 'linocut print of a mountain village at dawn, bold black ink, two-color orange and cream, visible carving texture' style-linocut.png -r 1024x1024 -S 42

# Risograph poster
mint-gen 'risograph poster of a trail runner on a ridge, grainy halftone, misregistered pink and teal layers, off-white paper' style-risograph.png -r 1024x1024 -S 42

# Cyanotype
mint-gen 'cyanotype photogram of ferns and wildflowers, deep Prussian blue, white silhouettes, botanical print' style-cyanotype.png -r 1024x1024 -S 42

# Stained glass
mint-gen 'stained glass window of a red fox sitting upright on a mossy rock in a forest, seen from the side, its tail curled around its paws, leaded lines, jewel tones, backlit by sunlight' style-stained-glass.png -r 1024x1024 -S 2

# Papercraft
mint-gen 'papercraft diorama of a snowy cabin, layered cut paper, soft shadows, tilt-shift macro photo' style-papercraft.png -r 1024x1024 -S 42

# Claymation
mint-gen 'claymation scene of a small fox baking bread, plasticine texture, fingerprints visible, warm studio lighting' style-claymation.png -r 1024x1024 -S 42

# Travel poster
mint-gen 'vintage travel poster of alpine mountains and a lake, flat gouache colors, art deco style, no text' style-travel-poster.png -r 768x1024 -S 42

# Blueprint
mint-gen 'blueprint style cutaway of a stone cottage, white linework on blue paper, architectural section drawing, no text' style-blueprint.png -r 1280x768 -S 42

# Exploded technical view
mint-gen 'exploded view of one mechanical wristwatch: from top to bottom the glass crystal, the bezel, the dial with its hands, the movement, the case and the case back, each part shown once, directly above the next along one vertical axis, technical line illustration, white background, no labels' style-exploded-watch.png -r 1024x1024 -S 4

---

## 3D styles

# Isometric diorama
mint-gen 'isometric 3D render of a tiny mountain village on a floating square island, miniature houses, pine trees, a small waterfall, soft studio lighting, clean pastel colors, tilt-shift depth of field, high detail' 3d-diorama.png -S 42

# Clay character
mint-gen 'a cute 3D claymation fox wearing a tiny red scarf, plasticine texture with visible fingerprints, soft shadows, shallow depth of field, studio backdrop' 3d-clay-fox.png -S 42

# Glossy app icon
mint-gen 'a 3D rendered app icon of a rocket, soft glossy plastic, rounded edges, subtle gradient, ambient occlusion, centered on a plain light background, no text' 3d-app-icon.png -S 42

# Materials
mint-gen 'photorealistic 3D render of a translucent glass sneaker with brushed metal accents on a reflective black floor, studio lighting, ray-traced reflections, 85mm lens' 3d-glass-sneaker.png -S 42

# Low-poly landscape
mint-gen 'low-poly 3D landscape of a lake at sunset, faceted geometric mountains, flat shaded triangles, warm orange and teal gradient sky' 3d-low-poly.png -S 42

# Turnaround sheet
mint-gen 'character turnaround sheet of a stylized 3D robot explorer: front view, side view and back view side by side, same character, neutral A-pose, plain white background, even lighting, no shadows' 3d-turnaround.png -r 1344x768 -S 42

---

## Product design

STYLE='studio product render, soft key light, seamless light grey background, 85mm lens, ultra detailed, no text'
i=1
while IFS= read -r idea; do
  mint-gen "$idea, $STYLE" "product-concept-$(printf %02d $i).png" -r 1024x1024 -S 42 </dev/null
  i=$((i+1))
done <<'EOF'
a compact espresso machine, rounded monolithic body, matte sage green, brushed brass portafilter
a compact espresso machine, brutalist concrete and black steel, exposed gauge
a compact espresso machine, retro 1960s design, cream plastic, orange dial
a compact espresso machine, translucent glass body showing the internals, minimal Scandinavian
EOF

# Color and material variant
mint-gen 'Same product, same shape and camera angle. Change the body to matte terracotta ceramic with a walnut wood handle. Change nothing else.' product-terracotta.png -i product-concept-01.png -S 42

# In a lifestyle setting
mint-gen 'Place this exact product on a kitchen counter in a bright modern apartment, morning light, a cup and croissant nearby. Keep the product unchanged.' product-lifestyle.png -i product-concept-01.png -S 42

# Another angle
mint-gen "Rotate the product: show the same machine from behind at a three-quarter rear angle. From the back we only see its smooth rounded rear shell; the handle and spout on the front are hidden. Same color, material and grey background., $STYLE" product-rear.png -i product-concept-01.png -S 1

# Exploded view (the layout works, but parts repeat: here the drip tray is drawn twice)
mint-gen 'exploded view of a compact espresso machine: from top to bottom the water tank lid, the body with control buttons, the group head with the portafilter, and the drip tray, each part shown once, floating apart along one vertical axis, thin line technical illustration, white background, no labels' product-exploded.png -S 3

# Packaging without text
mint-gen 'a minimalist cardboard packaging box for a coffee grinder on a table, embossed geometric pattern, soft shadow, no text' product-box.png -S 42

---

## Flyers and banners

# Event flyer
mint-gen 'a vertical event flyer for a summer jazz night, one large bold uppercase sans-serif headline that reads exactly "JAZZ NIGHT" at the top, a saxophone silhouette in warm orange and deep navy below it, grainy screen-print style, generous margins, no other text' print-jazz.png -r 768x1088 -S 2

# Sale banner
mint-gen 'a wide promotional banner with the large text "SUMMER SALE -40%", bright coral and cream colors, playful geometric shapes, a pair of sunglasses and a palm leaf on the right, clean empty space on the left' print-sale.png -m z-image-turbo -r 1536x512 -S 42

# Hero banner with room for your own text
mint-gen 'a wide website hero image of a modern co-working space with warm window light, plants, soft depth of field, the left third of the frame an empty, softly lit plain wall' print-hero.png -r 1536x512 -S 2

# Social post 4:5
mint-gen 'an Instagram post design for a new coffee shop opening, large headline that reads exactly "NOW OPEN", flat illustration of a steaming cup, terracotta and cream palette, rounded shapes, lots of breathing room, no other text' print-social.png -m z-image-turbo -r 864x1088 -S 42

# Conference poster
mint-gen 'a minimalist conference poster for "FUTURE OF WEB 2026", bold sans-serif title top-left, abstract gradient mesh in violet and electric blue, a thin grid of lines, small text row at the bottom "Berlin · 14-15 Oct"' print-conference.png -m z-image-turbo -r 768x1088 -S 42

# Menu cover
mint-gen 'an elegant menu cover for an Italian trattoria, the words "Trattoria Bella" in a classic serif font, hand-drawn olive branch border, cream paper texture, dark green ink, centered layout' print-menu.png -m z-image-turbo -r 768x1088 -S 42

---

## Game art

# Mascot
mint-gen 'a 3D rendered game mascot: a small round otter explorer with oversized brass goggles, a patchwork scarf and tiny leather boots, expressive big eyes, glossy stylized fur, friendly pose, soft studio lighting, plain light background, stylized 3D animation look' game-mascot.png -S 42

# Turnaround sheet
mint-gen 'character turnaround sheet of a stylized 3D otter explorer with brass goggles and a patchwork scarf: front, side and back views side by side, same character, neutral pose, plain white background, even lighting' game-turnaround.png -r 1344x768 -S 42

# Expression sheet
mint-gen 'expression sheet of a stylized 3D otter explorer with goggles: six faces in a grid (happy, surprised, determined, sad, laughing, sleepy), consistent style, plain background' game-expressions.png -r 1344x768 -S 42

# The mascot in a new scene
mint-gen 'The same otter character with goggles and patchwork scarf, now swimming through a glowing underwater cave. Keep the face, colors and proportions identical.' game-mascot-underwater.png -i game-mascot.png -S 42

# Enemy design
mint-gen 'a grumpy walking acorn enemy for a 3D platformer, thorny cap helmet, tiny stubby legs, angry eyebrows, glossy plastic look, bright saturated colors, game concept art' game-enemy.png -S 42

# Level environment
mint-gen 'a colorful 3D platformer level: floating grass islands connected by wooden bridges, giant mushrooms, waterfalls falling into clouds, collectible glowing gems, bright blue sky, stylized low-saturation shadows, game screenshot' game-level.png -r 1344x768 -S 42

# Collectible icons
mint-gen 'a set of six 3D game collectible icons on a plain background: a golden acorn, a blue gem, a red heart, a green leaf token, a purple star, a silver key, glossy plastic style, consistent lighting, evenly spaced grid' game-collectibles.png -r 1344x768 -S 42

# Item icons
mint-gen 'set of 9 fantasy RPG item icons in a 3x3 grid: potion, sword, key, scroll, shield, gem, bow, ring, helmet, painted style, dark background' game-items.png -r 1024x1024 -S 42

# Isometric game asset
mint-gen 'isometric low-poly tavern building with a blank hanging wooden sign, game asset, plain light gray background, soft shadows, clean edges' game-tavern.png -r 1024x1024 -S 3

# Pixel-art sprites
mint-gen 'pixel art sprite sheet: the same small brown otter hero shown four times in one row, all the same size and facing right, in four poses: standing idle, running, jumping, falling; 32-bit style, limited palette, plain flat background' game-sprites.png -r 1344x768 -S 4

# Battle map
mint-gen 'top-down fantasy dungeon map with stone corridors, a round chamber with a dais, torches and scattered bones, hand-painted battle-map style, no text' game-map.png -r 1024x1024 -S 42

---

## Architecture

# Exterior
mint-gen 'modern minimalist house with a cantilevered concrete and timber volume over a forest ravine, floor-to-ceiling glazing, golden hour, wide-angle architectural photograph, 24mm tilt-shift lens, ultra detailed' arch-exterior.png -r 1344x768 -S 42

# Interior
mint-gen 'double-height living room with exposed oak beams, a stone fireplace, large steel-framed windows facing a garden, linen sofas, warm afternoon light, interior design photography' arch-interior.png -r 1344x768 -S 42

# Restyle a room
mint-gen 'redesign this room in Scandinavian style, light wood and white walls, keep the windows, beams and fireplace' arch-interior-scandi.png -i arch-interior.png -S 42

# Renovation
mint-gen 'a restored old stone barn converted into a home, weathered stone walls kept intact, a slim black steel-framed glass extension, a wooden terrace, soft overcast light, architectural photograph' arch-barn.png -r 1344x768 -S 42

# Elevation drawing
mint-gen 'architectural elevation drawing of a two-storey timber house, black linework on white, thin lines, hatching for materials, scale figure beside the door, clean technical drawing style' arch-elevation.png -r 1344x768 -S 42

# Floor plan
mint-gen 'architectural floor plan of a small two-bedroom house, top-down, black walls on white, labelled rooms "LIVING", "KITCHEN", "BED", "BATH", simple furniture symbols, clean technical drawing' arch-plan.png -m z-image-turbo -r 1024x1024 -S 42

# Axonometric cutaway
mint-gen 'axonometric cutaway of a small three-level house showing the rooms, staircase and roof structure, clean white background, thin outlines, soft pastel fills' arch-axonometric.png -S 42

# Neighbourhood
mint-gen 'aerial view of a new low-rise riverside neighbourhood with courtyards, green roofs, pedestrian bridges and tree-lined streets, late afternoon light, architectural visualization' arch-urban.png -r 1344x768 -S 42

# Dusk and snow
mint-gen 'Same building and camera angle, now at dusk with warm interior lights on and light snow. Change nothing else.' arch-exterior-dusk.png -i arch-exterior.png -S 42

# Material variant
mint-gen 'Same building, replace the timber cladding with dark charred wood and keep everything else identical.' arch-exterior-charred.png -i arch-exterior.png -S 42

---

## Website

# Hero section with UI text (Z-Image Turbo)
mint-gen 'a flat website hero section screenshot filling the whole image, no device frame. Top navigation: logo "Taskly" on the left, links "Features" and "Pricing", and a purple button "Sign up" on the right. Left side: one very large bold headline on two lines reading "Plan your" and "week fast", below it a small subheadline "Tasks for busy teams", and a purple button "Start free". Right side: a clean phone app mockup with gray placeholder bars instead of text. Soft lavender to blue gradient, modern UI design, crisp sans-serif typography' web-hero-taskly.png -m z-image-turbo -r 1344x768 -S 42

# Hero background, add the text in HTML
mint-gen 'a flat website hero background: soft lavender to blue gradient, a clean app mockup card on the right with gray placeholder bars and avatars, a large empty area on the left, no text anywhere' web-hero-background.png -r 1344x768 -S 42

# Landing page mockup (Qwen Image, about 3 minutes)
mint-gen 'website landing page mockup for a trail running shoe brand, clean modern design, large hero photo of a runner on a mountain ridge, navigation bar with the words "Home" "Shop" "About", big headline "Run Higher", one orange button labeled "Shop Now", white background' web-landing-qwen.png -m qwen-image -r 1280x768 -S 42

# Wireframe (Qwen Image)
mint-gen 'clean website wireframe mockup, header with a small logo placeholder and three short gray bars as menu links, large hero image placeholder, one big headline made of a thick gray bar, a subtitle made of two thin gray bars, one orange rounded button with a gray bar inside, lots of white space, flat minimal UI design' web-wireframe-qwen.png -m qwen-image -r 1280x768 -S 42

---

## Website elements

STYLE='flat modern illustration style, soft gradients, rounded shapes, palette of deep indigo, violet, warm coral and cream, subtle grain, clean and minimal, no text, no letters, no numbers'

# Hero illustration with space for copy
mint-gen "wide hero illustration of abstract floating dashboard cards, charts and a small rocket above soft clouds, large calm empty area on the left, $STYLE" el-hero.png -r 1536x512 -S 42

# Section background
mint-gen "a seamless abstract mesh gradient background, very low contrast, soft indigo and peach, fine grain, no objects, no text" el-background.png -r 1536x512 -S 42

# Feature illustration 1
mint-gen "isometric illustration of a calendar with checked tasks and a clock, $STYLE" el-feature-1.png -r 1024x1024 -S 42

# Feature illustration 2
mint-gen "isometric illustration of a chat window with speech bubbles and a paper plane, $STYLE" el-feature-2.png -r 1024x1024 -S 42

# Feature illustration 3
mint-gen "isometric illustration of a shield with a lock and a cloud, $STYLE" el-feature-3.png -r 1024x1024 -S 42

# Testimonial headshot
mint-gen "friendly headshot portrait of a smiling woman in her thirties, natural window light, soft neutral background, professional photograph, shoulders up" el-avatar-1.png -r 768x768 -S 42

# Team headshot
mint-gen "friendly headshot portrait of a middle-aged man with glasses and a warm smile, soft neutral background, professional photograph, shoulders up" el-avatar-2.png -r 768x768 -S 7

# 404 page
mint-gen "a lost little astronaut floating next to a broken signpost with no writing, soft stars, $STYLE" el-404.png -r 1024x1024 -S 42

# Call-to-action banner
mint-gen "wide call-to-action banner background: a paper plane flying over soft hills with a sunrise gradient, calm empty area on the right, $STYLE" el-cta.png -r 1536x512 -S 42

# Floating app card
mint-gen "a single floating rounded app card made of simple bars, a circular chart and a small avatar, soft drop shadow, plain light background, no text" el-card.png -r 1024x768 -S 42

# Social share image
mint-gen "abstract social share image: bold geometric shapes and a big soft gradient circle, calm empty space for a title, $STYLE" el-og.png -r 1216x640 -S 42

# Pattern tile
mint-gen "a seamless repeating pattern of small geometric shapes (circles, half-circles, dots) in indigo and coral on cream, flat design, no text" el-pattern.png -r 1024x1024 -S 42

---

## Icons

STYLE='single black icon glyph centered on a plain white background, flat monochrome, uniform thick rounded stroke, geometric and minimal, simple silhouette, generous padding, no shading, no gradients, no text'

for name in "house" "magnifying glass" "shopping cart" "person head and shoulders" "heart" "bell" "gear" "envelope" "chat bubble" "calendar" "camera" "padlock" "arrow pointing down into an open tray" "trash bin" "pencil"; do
  file="icon-$(printf '%s' "$name" | tr ' ' '-').png"
  mint-gen "$name icon, line style, $STYLE" "$file" -r 512x512 -S 42 </dev/null
done

# Cloud upload (spell out the arrow direction: "cloud upload" alone drew a download arrow)
mint-gen "cloud upload, an upward arrow rising from a cloud icon, line style, $STYLE" icon-cloud-upload.png -r 512x512 -S 42

# Icon sheet
mint-gen 'a sheet of nine black line icons in a 3x3 grid on a white background: house, magnifying glass, shopping cart, person silhouette, heart, bell, gear, envelope, calendar, each icon different, uniform stroke weight, rounded caps, equal size, evenly spaced, no labels, no text' icon-sheet.png -r 1024x1024 -S 3

---

## Typography

for style in "geometric monoline sans-serif in a thin light weight, one even thin stroke, perfect circles and straight lines" "high-contrast elegant serif with sharp wedge serifs" "rounded friendly bold display, soft corners" "stencil industrial lettering with visible gaps (bridges) cutting through every stroke, condensed" "brush-pen hand-lettered with ink texture"; do
  slug=$(printf '%s' "$style" | cut -d, -f1 | cut -d' ' -f1-2 | tr ' ' '-')
  mint-gen "a single large black capital letter \"R\" in $style, centered on a plain white background, flat specimen, no other text" "type-R-$slug.png" -r 768x768 -S 42 </dev/null
done

# Specimen line
mint-gen 'type specimen: the six capital letters "ABCDEF" in a geometric monoline sans-serif, large, evenly spaced on one line, black on white, flat, no other text' type-sheet.png -r 1536x512 -S 4

---

## Design

# Logo mark ideas (marks only, no words)
mint-gen 'logo mark concept sheet: nine simple geometric emblems for a mountain trail brand in a 3x3 grid, monochrome black on white, bold flat shapes, no letters' design-logo-marks.png -r 1024x1024 -S 42

# Packaging
mint-gen 'three product packaging boxes for an artisan tea brand standing in a row, matte kraft paper with a single colored geometric pattern each, soft studio light, minimal, no text' design-tea-boxes.png -r 1344x768 -S 42

# T-shirt graphic
mint-gen 'a vintage-style t-shirt graphic of a mountain sunrise with a bold circular badge shape, three-color screen-print look, distressed texture, isolated on a plain background, no text' design-tshirt.png -r 1024x1024 -S 42

# Textile pattern
mint-gen 'a seamless repeating botanical pattern of ferns and berries, muted forest green and cream, hand-drawn linocut style, flat' design-pattern.png -r 1024x1024 -S 42

# Furniture
mint-gen 'a modern lounge chair design in curved walnut plywood with a cream boucle cushion, three-quarter view, white studio background, product render' design-chair.png -r 1024x1024 -S 42

# Jewelry
mint-gen 'a macro product photo of a hammered gold ring with a small emerald, on dark velvet, soft rim light, ultra detailed' design-ring.png -r 1024x1024 -S 42

# Vehicle concept
mint-gen 'concept art of a compact electric camper van with a pop-up roof, matte olive green, desert road at golden hour, three-quarter front view, automotive photography' design-camper.png -r 1344x768 -S 42

# Storyboard frame
mint-gen 'a storyboard frame in loose ink and gray marker: a lone cyclist climbing a switchback road toward a fog-covered pass, wide shot, cinematic composition, no text' design-storyboard.png -r 1344x768 -S 42

# Food photography
mint-gen 'top-down flat lay of trail running snacks on a rustic wooden table: a bowl of dates, a sliced banana, salted almonds and a steel water bottle, natural window light, food photography' design-flat-lay.png -r 1024x1024 -S 4

# Documentary photo
mint-gen 'ultra runner drinking from a soft flask at a mountain aid station at sunrise, candid documentary photo, 35mm' design-documentary.png -r 1024x768 -S 42

# Product still life
mint-gen 'a bronze finisher medal on a ribbon hanging from a stone wall next to a plain white race bib that shows only the large black number "42", shallow depth of field, golden hour, product photography' design-medal.png -r 1024x768 -S 3

---

## Animations

# Flickering campfire (each frame edits the one before)
mint-gen 'a campfire at night in a forest, flames, photo' fire-00.png -S 42
mint-gen 'same campfire, flames leaning left, keep everything else identical' fire-01.png -i fire-00.png -S 42
mint-gen 'same campfire, flames leaning right, keep everything else identical' fire-02.png -i fire-01.png -S 42
mint-gen 'same campfire, flames tall and straight, keep everything else identical' fire-03.png -i fire-02.png -S 42
ffmpeg -framerate 6 -i fire-%02d.png -vf "scale=512:-2:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse" -loop 0 fire.gif

---

## Animations

# Blink (frame 2 is an edit of frame 1, so nothing else moves)
mint-gen 'a cat sitting on a windowsill, eyes open, photo' blink-0.png -S 7
mint-gen "Close the cat's eyes as if blinking. Change nothing else: same cat, same pose, same window and light." blink-1.png -i blink-0.png -S 1
ffmpeg -framerate 2 -i blink-%d.png -vf "scale=512:-2:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse" -loop 0 blink.gif
