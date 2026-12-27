# ASHENBOUND

<p align="center">
  <a href="https://github.com/sami-punhing/sami-punhing-https-github.com-sami-punhing-STARDUST/releases/latest/download/Ashenbound-Linux-x86_64">
    <img src="docs/download_linux_button.png" alt="Download ASHENBOUND for Linux" width="680">
  </a>
</p>

<p align="center"><b>Free Linux x86_64 build · single executable (~80 MB) · no install, no Godot required</b></p>

A complete, playable dark-fantasy action roguelite platformer built with **Godot 4.3 / GDScript** (GL Compatibility renderer). Inspired by the pace and replayability of Dead Cells, with its own world, lore, characters, weapons, enemies, bosses and art.

You are the **Ashenbound** — an ancient soldier revived by a blue flame in your chest. Carve through the ruined kingdom of **Elarion**, uncover the seven pages of truth behind the **Shattering**, slay the corrupted guardians, and decide the fate of the **Eternal Flame**.

---

## Download & play

**1. Download the game** — click the big button above, or grab the file directly:

**[⬇ Download ASHENBOUND for Linux (v1.0.0, x86_64)](https://github.com/sami-punhing/sami-punhing-https-github.com-sami-punhing-STARDUST/releases/latest/download/Ashenbound-Linux-x86_64)**

**2. Open a terminal in your Downloads folder and make it executable:**

```bash
chmod +x Ashenbound-Linux-x86_64
```

**3. Run the game:**

```bash
./Ashenbound-Linux-x86_64
```

It is a self-contained Linux desktop build (X11/Wayland, OpenGL 3.3 / GL Compatibility, keyboard + mouse or gamepad). No Godot installation needed. If you prefer to run the copy that ships inside the repo:

```bash
./build/linux/Ashenbound.x86_64
```

Or, from any terminal on this machine, use the installed launcher:

```bash
CHI        # also works lowercase: chi
```

**Desktop app (Linux):** this machine has ASHENBOUND registered as a desktop application — open your application launcher/search bar and search **ASHENBOUND**. To re-install or register it on another Linux user account:

```bash
./tools/install_desktop.sh
```

**Or run from source with Godot 4.3:**

```bash
godot --path . --import        # first time only (builds the script class cache)
godot --path .
```

**Automated checks:**

```bash
# Headless integration test suite (data, generation, combat, bosses, UI, endings, save/load)
godot --headless --path . -- --smoke

# Visual screenshot tour (writes PNGs to /tmp/ashshots/) — needs a display
godot --path . -- --tour
```

**Re-export the Linux build:**

```bash
godot --headless --path . --export-release "Linux" build/linux/Ashenbound.x86_64
```

---

## Controls

| Action | Keyboard / Mouse | Gamepad |
|---|---|---|
| Move | A / D or Arrow keys | Left stick |
| Aim up / down, ladders | W / S or Up / Down | Left stick |
| Jump / Double jump / Wall jump | Space | A |
| Roll (ground) / Air dash | Shift, C or Middle mouse | B |
| Light attack (combo) | J or Left mouse | X |
| Heavy attack (hold to charge) | K or Right mouse | Y |
| Parry | L | LB |
| Weapon special | R | RB |
| Ultimate (unlockable) | T | D-pad Down |
| Heal (hold) | Q / F | D-pad Up |
| Interact | E | Back |
| Swap weapon | X | D-pad Right |
| Inventory | I | — |
| Map | M | — |
| Quest log | Tab | — |
| Pause / close screen | Esc | Start |
| Fullscreen | F11 | — |

Key bindings live in `scripts/core/cfg.gd` (`Cfg.ACTIONS`) and are easy to edit. **Settings** exposes aim mode (auto / mouse), FPS limit, FPS counter, screen shake, hit-stop, damage numbers, volumes (master / music / effect), graphics quality (low / medium / high), vsync and fullscreen, all saved persistently.

---

## What is in the game

### World & progression
- **8 regions** (7 campaign regions + the Cinderheart): The Fallen Kingdom → The Hollow Mines → **The Gloomroot Warrens** → The Cursed Forest → The Sunken Cathedral → **The Frostveil Depths** → The Ashen Citadel → The Cinderheart (the Eternal Flame's chamber). Each region has its own tileset, two parallax backdrop layers, hazards (spikes, lava/poison/water), enemy roster, music track, colour identity and hand-designed section library. Every campaign region is now a **ceilinged cavern / crypt**: roofed cave bands with stalactites replace flat open-sky levels, and new cavern templates (`cave_mouth`, `root_hollow`, `crystal_grotto`, `frozen_hollow`) plus guaranteed extra cavern rooms make every run longer and more vertical.
- **Procedural levels** built from hand-designed sections: start → shuffled interior rooms (with an optional generic extra room 70% of the time **and** an extra cavern room 72% of the time) → antechamber → boss arena. Levels contain loops, vertical routes, secret walls, breakables, chests, shrines, lore, events, checkpoints and arenas, and every section is roofed with a jagged stalactite ceiling (screened so jump routes stay open). Every generated layout is run through a **reachability validation** (BFS over collision/walk/jump graph); all 7 regions are generated and validated across many seeds in the test suite. World layout reshuffles on every new run/seed, and the seed is salted on death so the next run differs.
- **10 bosses**: The Iron Regent, The Buried Titan, **The Gloomroot Matriarch**, The Hollow Stag, The Silent Saint, **The Rimewrought Colossus**, The Eternal Warden, The Flame Devourer, The Forgotten King, and the hidden **Shattered Soul** (found behind the Mirror Gate once all 7 major lore pages are found). Each boss has a unique arena, intro card, 2+ phases, several telegraphed attack patterns, music, death sequence and randomised reward pool (legendary weapon, weapon skin, rare armor, permanent essences, blueprint, currency, movement/ability unlocks, boss souls, etc.).
- **4 endings** chosen at the Eternal Flame: *Restore the Flame*, *Ashen Dawn* (destroy it), *The New Guardian*, and the secret **Unbound Truth** ending (requires all major lore and defeating the Shattered Soul). Each ending unlocks a weapon skin and is recorded permanently.
- **Death loop**: dying returns you to the Sanctuary, resets the run (weapons/boons/flasks) while keeping all permanent progress (souls, essences, upgrades, unlocked weapons/skins/armor, lore, quests, bosses, endings). The next run gets a new seed and layout.
- **Shining door loop**: a glowing **shining door** — a bright rounded-arch portal in a stone frame, filled with the colours of the *next* region and topped by its gold name — stands at the right of every region's antechamber, just before the guardian arena. You do **not** need to clear the enemies or defeat the guardian: walk up and **press [E]** at the door (prompt `[E] Enter <region>`). It carries you back to the Sanctuary with your weapons and boons intact and opens the road to the next region. Upgrade your weapons at Orla's forge, then go to the far **right** of the Sanctuary and press **[E]** at the matching shining door to enter the next region directly (Fallen Kingdom → Hollow Mines → Gloomroot Warrens → Cursed Forest → Sunken Cathedral → Frostveil Depths → Ashen Citadel → Cinderheart). The guardian can still be fought in the arena beyond the door for its reward, and the left waygate opens region select for replaying any unlocked region.

### Combat & movement
- Responsive Dead Cells–style movement: acceleration curves, coyote time, jump buffering, variable jump height, double jump (unlockable), wall slide / wall jump / wall climb, **ground dash becomes a tucked forward roll** (0.24 s, rotational animation, dust trail, low profile, cancels into jump or attacks, jump-cancel gives a fluid hop out of the tumble) while the **air dash** stays a free-aim dash (extra charge upgrade), ladders, ledge grabbing, one-way platforms, breakable platforms, moving platforms, environmental hazards, landing recovery and dust.
- Combat: 3-hit light combos and weapon-specific movesets, hold-to-charge heavy attacks, aerial attacks, parry with stagger + shockwave, stagger meter, critical hits, execute/finish prompts on weakened enemies, weapon specials with cooldowns, ultimate ability (Ashen Judgment), combo multiplier, **Ember Fever kill-chain** (rapid kills build a numbered chain that boosts soul gain, improves heal/soul drops, and detonates bonus-soul + healing bursts every 5 kills; tracked on the HUD and saved as a personal best), hit-stop, screen shake, damage numbers, elemental statuses (burn/freeze/poison/bleed/shock/void), enemy knockback and hit-stun.
- **25 unique weapons**: 22 from the design brief — melee (Rustfang, Gravebreaker, Blood Reaper, Twin Ashes, Iron Verdict, Storm Pike, Hollow Claws, Bonecrusher, Moonblade, Chainfang), ranged (Ashen Bow, Repeater Crossbow, Soul Cannon, Throwing Blades, Flame Launcher, Frost Needle, Phantom Daggers) and magic (Void Staff, Ember Wand, Frost Orb, Storm Grimoire, Blood Sigil) — plus three bonus weapons (Cinder Javelin, Duskrend, Wraith Bell). Each has its own stats, icon, attack sound, special effect, heavy attack, description and lore.
- **6 rarities** (Common → Mythic) scaling damage/speed/crit/modifier count; **11 random modifiers** (Burning, Freezing, Poisonous, Bleeding, Explosive, Lifestealing, Shock, Armor Breaking, Critical Damage, Faster Attacks, Increased Knockback) with real combat effects; **10 weapon skins** (Rusted, Royal, Corrupted, Frozen, Flameforged, Voidborn, Bone, Shadow, Crystal, Ancient Guardian) that tint/change the weapon's visuals and can be swapped at Orla.
- **8 armor sets × 4 mixable pieces** (Fallen Knight, Royal Guard, Shadow Hunter, Flame Warden, Bone Warrior, Crystal Guardian, Void Assassin, Hollow Saint) that change the character's silhouette/details and give defense, speed, dash cooldown, elemental resistance, crit and special bonuses.

### Enemies
- **39 enemy types** with distinct archetypes: basic melee, ranged casters/archers, chargers, heavy bruisers, fast assassins, support healers, summoners, shield bearers, flying enemies, exploding miners, mimics and elites. Each has its own stats, resistances, colour/sprite, attack patterns with telegraphs, weaknesses, soul/essence rewards, lore entry and bestiary card.
- Elite variants, event guards, hunter events, mini-bosses, treasure chests and mimics.

### Sanctuary & NPCs
- **Orla the Blacksmith** — train weapon mastery, temper weapon rarity, change weapon skins, forge locked blueprints with souls/essences.
- **The Archivist** — lore library, bestiary, boss files and rumours/rumours for essence.
- **Vesper the Merchant** — rotating shop (weapons, healing, boons, armor, rare items) in the Sanctuary and as a random trapped-in-level event.
- **Morgrave the Bonekeeper** — permanent upgrades with souls (vitality, flasks, damage, double jump, air dash, ultimate, fortune, boon slots, and **Cinder Fever** for a longer, richer kill-chain).
- **Ser Carrow, the Lost Knight** — side quest ("find my banner"), appears in a random location in regions with a quest marker; completing it unlocks him as a temporary companion and the Bone Warrior armor set.
- **The Flame Child** — story companion whose dialogue evolves with lore, bosses and endings; pushes the central mystery.
- **In-world NPC presentation**: hand-painted full-body sprites for all six Sanctuary characters with role-coloured auras, ground glow, drifting motes and floating nameplates; dialogue panels show the character inside a carved stone portrait alcove.
- **Random events** (10 kinds): trapped merchant, mimic chest, hidden elite ambush, cursed altar (shrine trade-off), guarded treasure room, lost NPC asking for help, weapon shrine, corrupted swarm room, secret passage, wandering hunter/mini-boss.

### Progression
- **Permanent**: souls, essences, 9 upgrade lines with ranks (HP, flasks/healing, damage, double jump, air dash charges/dash cooldown, ultimate, souls/loot fortune, extra boon slots, Ember Fever chain window/bonus), unlocked weapons/blueprints, weapon mastery, skins, armor, lore (22 entries / 7 major pages), bosses, endings.
- **Temporary (per run)**: 16 Ash Boons (damage, attack speed, crit, ward, elemental resist, stormdash damage, kill leech, greed, executioner, fleetfoot, flaming/frost edges, combo master, guardian angel, thorns, soul siphon), weapon instances with rarity + modifiers, run upgrades from Orla, companion, flasks, in-run weapon swaps and upgrades.
- **Save system**: JSON save at `user://ashenbound_save.json` (`Profile.save_profile` / autosave every 20 s and on key events), plus export/import save string.

### UI / accessibility / performance
- Hand-crafted dark-fantasy UI with a dedicated pixel-art kit (generated by `tools/gen_ui.py`): 9-slice iron-and-gold panel frames with corner gems and rivets, gilded/crimson/iron beveled buttons, row cards, a winged-sword crest, ornamental dividers, a full-screen filigree frame, ember-and-ash title particles, gold-studded keycaps, and themed sliders/scrollbars. Screens: title, intro cinematic, **auto-scrolling credits roll** telling *The Ballad of the Fallen King* while the featured song **"Blade"** plays (fixed Return to Title button / Esc, slow self-scrolling story with top and bottom fades), settings, region select / world map, region map, inventory (weapons, comparison, temper, armor pieces, stats, boons), quests, NPC panels (forge/temper/skins/lore/bestiary/bosses/shop/upgrades/talk), merchant, loot choice, boon choice, event, reward, pause, death, ending choice, ending. Headings use Cinzel Decorative with warm gold gradients, body/small-caps text uses Spectral.
- HUD: health/shield, flasks, boon pips, dash charges, weapon slots with cooldown, ult bar, souls/essence, combo, **Ember Fever chain panel with timer bar and personal best**, minimap with explored sections/checkpoints/markers/secret chests/shrines and sliding window, quest tracker, boss bar with phase pips, intros/flashes, prompts, section titles, toasts, FPS counter.
- Accessibility/comfort: three graphics presets (low/medium/high), quality-scaled particles/shake/glow, optional screen shake, hit-stop toggle, damage numbers toggle, FPS counter toggle, large UI scale/window stretching (canvas_items + keep aspect), rebindable-style input layer, readable serif typography, colour-coded telegraphs.
- Performance: 1280×720 fixed viewport, chunk/section streaming (enemies spawn/cull around camera; tiles drawn with visibility culling), merged static collision rectangles (no per-tile bodies), pooled audio players, texture atlases for sprites/icons, lightweight custom `_draw` sprites and backgrounds, no real-time 3D lighting or post-processing shaders. Target 60 FPS on integrated graphics.

---

## Screenshots

| | |
|---|---|
| ![Title](docs/screenshots/01_title.jpg) | ![Sanctuary](docs/screenshots/05_sanctuary.jpg) |
| ![Combat in the Fallen Kingdom](docs/screenshots/18_fallen_combat.jpg) | ![Boss intro — The Iron Regent](docs/screenshots/24_boss_intro.jpg) |
| ![Boss reward screen](docs/screenshots/27_boss_reward.jpg) | ![Inventory and boons](docs/screenshots/07_inventory.jpg) |
| ![Hollow Mines](docs/screenshots/29_hollow_mines.jpg) | ![Sunken Cathedral](docs/screenshots/31_sunken_cathedral.jpg) |
| ![The Cinderheart](docs/screenshots/33_cinderheart.jpg) | ![Heart chamber](docs/screenshots/34_heart_chamber.jpg) |
| ![Orla the Blacksmith](docs/screenshots/10_orla_forge.jpg) | ![Ending choice](docs/screenshots/35_ending_choice.jpg) |
| ![World map](docs/screenshots/08_map_world.jpg) | ![The Truth ending](docs/screenshots/37_ending_truth.jpg) |
| ![Shining door at the end of the level](docs/screenshots/28_shining_door_arena.jpg) | ![Shining door in the Sanctuary](docs/screenshots/28b_sanctuary_shining_door.jpg) |
| ![Gloomroot Warrens](docs/screenshots/29b_gloomroot_warrens.jpg) | ![Frostveil Depths](docs/screenshots/31b_frostveil_depths.jpg) |
| ![Tucked ground roll](docs/screenshots/20b_fallen_roll.jpg) | ![Cinder Fever permanent upgrade](docs/screenshots/14_morgrave_upgrades.jpg) |

More in `docs/screenshots/` (37 captures from the tour).

---

## Project structure

```
project.godot            Godot 4.3 project (GL Compatibility, 1280×720, 4 autoloads)
export_presets.cfg       Linux x86_64 export preset (single embedded PCK binary)
scenes/Main.tscn         Only scene: root Node2D with main.gd
scripts/
  main.gd                State machine (title / sanctuary / region / dead / ending), level mounting,
                         modals, CLI test hooks (--smoke, --tour)
  fx.gd                  Lightweight FX manager (particles, damage numbers, floating text, hitflash)
  core/
    cfg.gd               Settings + input map + window/quality application (autoload Cfg)
    db.gd                Static data: weapons, rarities, mods, skins, armor, upgrades, boons,
                         enemies, bosses, regions, lore, endings, generators (autoload DB)
    profile.gd           Save/load, permanent meta progression, run state, rolls, shops, quests (autoload Profile)
    sfx.gd               Pooled SFX + crossfading music + voice (autoload Sfx)
  entities/
    player.gd            Movement, combat, all 25 weapon movesets, statuses, drawing
    enemy.gd             39 enemy behaviours + drawing + loot
    boss.gd              10 bosses, phases, patterns, death + reward pool + drawing
    projectile.gd        Projectiles with kinds, gravity, bouncing, ground fire, beams
    pickup.gd            Loot pickups (souls, essence, heal, loot items, banner)
  world/
    level_gen.gd         Section definitions, layout assembly, reachability validation, seeds
    level.gd             Level runtime: collisions, streaming, pickups, checkpoints, lore, shrines,
                         events, arenas, boss flow, reward, portal, heart/mirror, map data, drawing
    backdrop.gd          Two-layer parallax backdrop + tinted gradients per region
  ui/
    ui.gd                GameUI CanvasLayer: every screen built in code on the pixel-art UI kit
    hud.gd               Custom-drawn HUD, boss UI, minimap, FPS
  tests/
    smoke.gd             Headless integration test suite
    tour.gd              Screenshot tour
assets/
  fonts/                 Cinzel, Cinzel Decorative, Spectral (OFL fonts)
  audio/sfx/             106 original WAV effects
  audio/music/           12 original OGG tracks (menu, sanctuary, 5 regional themes shared across 7 regions, boss/ending) + featured credits track blade.mp3 ("Blade")
  sprites/               Character/enemy/boss/weapon/prop/tile atlases, backgrounds, vignette, icons
docs/
  screenshots/           Captured in-game screenshots from the tour
  TEST_REPORT.md         Test coverage + latest results
  DESIGN.md              Systems, balance, content map, implementation notes
```

No binary scene blobs beyond `Main.tscn`: every screen and entity is built in readable GDScript, so systems are easy to extend. Adding a weapon = one dict in `db.gd` + move logic in `player.gd`; adding an enemy = one `_enemy(...)` entry + behaviour branch; adding a boss = one boss entry + pattern list; adding a room = one section dict in `level_gen.gd`.

---

## Testing & verification

- `smoke.gd` is a headless end-to-end integration test running the real game: data integrity (25+ weapons, 39 enemies, 10 bosses, 7 regions, endings, lore coverage, 7 major lore fragments), procedural generation accessibility across regions/seeds and layout variety, UI construction for every screen (including the auto-scrolling credits roll, its long fallen-king story layout, self-scroll and Blade track), NPC actions (forge/temper/skins/upgrade/shop/quest/archivist), all 8 playable regions loaded and played (movement, roll dash, attacks, heavy, enemy kill, Ember Fever chain, secret wall break, projectile, loot/boon/event modals, every one of the 25 weapon light/heavy/special probes, all 39 enemy spawn probes), the real death → Sanctuary loop, all 10 boss fights including phase transitions, reward screens and continue flow, all 4 endings and skin unlocks, save/load round-trip, settings persistence, and modal interactions.
- `tour.gd` drives the real UI and gameplay to capture screenshots of every major screen and region (see `docs/screenshots/`).
- Latest results and coverage details: see `docs/TEST_REPORT.md`.

---

## Build

- Export preset: **Linux** (x86_64, embedded PCK, release template 4.3.stable).
- Output: `build/linux/Ashenbound.x86_64` (~83 MB, self-contained).
- Tests, docs and build folders are excluded from the shipped PCK.

## Credits / asset provenance

All design, code, world, names, lore, weapons, enemies, bosses, UI, backgrounds, sprites, sound effects and score were created for this project. The featured credits song **"Blade"** (`assets/audio/music/blade.mp3`) plays over the credits roll and was included at the project owner's request. Fonts are SIL Open Font License (Cinzel, Cinzel Decorative, Spectral).
