# ASHENBOUND

<p align="center">
  <b>A dark-fantasy action roguelite platformer forged in Godot 4.3 / GDScript</b><br>
  <em>Elarion is ash. The Flame is failing. Something older than the kingdom is waking beneath it.</em>
</p>

<p align="center">
  <a href="https://github.com/sami-punhing/sami-punhing-https-github.com-sami-punhing-STARDUST/releases/latest/download/Ashenbound-Linux-x86_64">
    <img src="docs/download_linux_button.png" alt="Download ASHENBOUND for Linux" width="680">
  </a>
</p>

<p align="center">
  <b>Free Linux x86_64 build · one self-contained executable (~90 MB) · no install, no Godot required</b><br>
  <b>11 regions</b> · <b>13 bosses</b> · <b>39 enemy types</b> · <b>25 weapons</b> · <b>4 endings</b> · original score
</p>

ASHENBOUND is a complete, playable 2D action roguelite platformer inspired by the pace and replayability of *Dead Cells* — with its own world, lore, characters, weapons, enemies, bosses, pixel art and music. Every level is a large, roofed, hand-sectioned journey built around fluid movement, readable combat and permanent progression between runs.

---

## The Story

You are the **Ashenbound** — an ancient soldier pulled back from the dark by a blue ember burning inside your chest. You remember nothing of your past. Every death returns you to the **Sanctuary**, the last safe hearth in the ruined kingdom of **Elarion**, and every return finds the world shuffled anew.

### The Shattering and the Eternal Flame

Long ago, Elarion was kept alive by the **Eternal Flame**. It held back death, fed the fields and raised impossible towers. Then came the **Shattering**. The Flame broke, the dead rose, the land curdled, and the old guardians forgot their oaths and became monsters. Six survivors keep the Sanctuary: a blacksmith, an archivist, a merchant, a bonekeeper, a lost knight and a mysterious Flame Child. Together they send you back into the ruins, again and again, to uncover the ten pages of truth behind the Flame — and to choose what happens when you reach it.

### The Holy War: God Against the Devil

But the Flame is older than Elarion, and its first war is still being fought.

Before the kingdom had a name, **God** shaped the sky and demanded that every knee bow. The brightest of His angels — the **Morning Star** — refused, and became the **Devil**. For a thousand years heaven and hell broke against each other. God's final blow drove the Devil into a pit beneath the world, but the blow shattered God's own heart. From that wound fell a single spark, and a young king found it in the dark and called it the Eternal Flame.

Elarion was built on the grave of God and the prison of the Devil. The holy war never ended — it only learned to speak through the Flame. Beyond the Ashen Citadel, three hidden regions tell the rest of that story:

| Region | What waits there | Guardian |
|---|---|---|
| **The Sundered Heaven** | The first battlefield of the holy war, where God's host broke and golden wings lie frozen in ruined marble naves. | **The Fallen Seraph** — the last sword of a silent God. |
| **The Devil's Maw** | The burning pit where the Morning Star was cast down, bound by chains forged from God's own heart. | **The Morning Star** — the Devil who would not kneel. |
| **The Throne of Ruin** | The final battlefield, where both hosts lie fallen and Heaven's broken throne still holds a dying light. | **The Dying God** — the last light of Heaven, asking someone to end the war. |

Each region has its own paletted tileset, parallax backdrop, hazards, enemy roster and lore tablets. Read every page, and a final door opens behind the Mirror Gate in the **Cinderheart** — to the hidden **Shattered Soul** and the fourth ending.

**Four endings await at the Eternal Flame:** restore it, destroy it, become its new guardian — or uncover the **Unbound Truth**.

---

## Contents

- [Download & play](#download--play)
- [Controls](#controls)
- [What's inside](#whats-inside)
  - [Holy War expansion highlights](#holy-war-expansion-highlights)
  - [World & progression](#world--progression)
  - [Combat & movement](#combat--movement)
  - [Weapons, gear & builds](#weapons-gear--builds)
  - [Enemies & bosses](#enemies--bosses)
  - [Sanctuary & NPCs](#sanctuary--npcs)
  - [UI, audio & performance](#ui-audio--performance)
- [Screenshots](#screenshots)
- [Project structure](#project-structure)
- [Testing & verification](#testing--verification)
- [Build from source](#build-from-source)
- [Credits & asset provenance](#credits--asset-provenance)

---

## Download & play

**1. Download the game** — click the big button at the top, or grab the latest Linux build directly:

**[⬇ Download ASHENBOUND for Linux (x86_64)](https://github.com/sami-punhing/sami-punhing-https-github.com-sami-punhing-STARDUST/releases/latest/download/Ashenbound-Linux-x86_64)**

**2. Make it executable** (in your Downloads folder):

```bash
chmod +x Ashenbound-Linux-x86_64
```

**3. Run it:**

```bash
./Ashenbound-Linux-x86_64
```

The release is a self-contained Linux desktop build (X11/Wayland, OpenGL 3.3 / GL Compatibility, keyboard + mouse or gamepad). No Godot installation is needed. A local build also lives at `./build/linux/Ashenbound.x86_64`.

On this machine you can launch it from any terminal with:

```bash
CHI        # lowercase chi also works
```

**Desktop app (Linux):** ASHENBOUND is registered in this machine's application launcher — search **ASHENBOUND** in your app menu or search bar. Re-register it on another Linux account with:

```bash
./tools/install_desktop.sh
```

**Run from source (Godot 4.3):**

```bash
godot --path . --import        # first time only: builds the script class cache and imports assets
godot --path .
```

**Automated checks:**

```bash
# Headless integration test suite (data, generation, combat, bosses, UI, endings, save/load)
godot --headless --path . -- --smoke

# Visual screenshot tour (writes PNGs to /tmp/ashshots/) — needs a display
godot --path . --audio-driver Dummy -- --tour

# Re-export the Linux build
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

Key bindings live in `scripts/core/cfg.gd` (`Cfg.ACTIONS`) and are easy to edit. **Settings** exposes aim mode (auto / mouse), FPS limit, FPS counter, screen shake, hit-stop, damage numbers, volumes (master / music / effect), graphics quality (low / medium / high), vsync and fullscreen — all saved persistently.

---

## What's inside

### Holy War expansion highlights

- **3 new story regions** after the Ashen Citadel: **The Sundered Heaven → The Devil's Maw → The Throne of Ruin**, each with 8–10 hand-designed roofed sections, new tileset and parallax backdrop palettes, `holywater`/`lava` hazards, full enemy rosters, checkpoints, secrets, lore tablets and an entry story toast.
- **3 new bosses** with unique titles, arenas, phase patterns, themes, intro/death cards and reward pools: **The Fallen Seraph** (bell-volleys, holy beams, angel adds), **The Morning Star** (teleport slashes, dark waves, devil legions) and **The Dying God** (three-phase holy colossus).
- **A new chapter of lore:** 3 new major lore tablets and 8 new minor entries tell the **holy war between God and the Devil**, why the Eternal Flame is both a lock and a wound, and what waits on Heaven's broken throne — **35 lore entries** in total (10 major pages).
- **Extended progression:** defeating the Dying God (or taking the shining door at the end of the Throne of Ruin) opens the way to the **Cinderheart** and the final endings. The world map, waygate region select and the Archivist's boss files scale to all 10 campaign regions and 13 bosses.
- **Upgraded credits roll:** the auto-scrolling credits now tell both **The Ballad of the Fallen King** and **The Holy War** while the featured song **"Blade"** plays, followed by the full cast, guardians, music and thank-yous.

### World & progression

- **11 playable regions** (10 campaign regions + the Cinderheart): The Fallen Kingdom → The Hollow Mines → The Gloomroot Warrens → The Cursed Forest → The Sunken Cathedral → The Frostveil Depths → The Ashen Citadel → The Sundered Heaven → The Devil's Maw → The Throne of Ruin → The Cinderheart. Each has its own tileset and two-layer parallax backdrop, hazard type, enemy roster, music track, colour identity, lore pool and hand-designed section library.
- **Roofed, vertical levels:** every campaign region is a **ceilinged cavern / crypt** — jagged stalactite ceilings replace flat open sky, with `cave_mouth`, `root_hollow`, `crystal_grotto` and `frozen_hollow` rooms mixed into the rotation. Levels feel like journeys through several connected sections, not arenas.
- **Procedural assembly with validation:** start → shuffled interior rooms (plus optional generic and cavern extra rooms) → antechamber → boss arena. Every layout is checked by a reachability BFS over walk/jump/collision edges; all 10 campaign regions are generated and validated across many seeds in the test suite. Seeds reshuffle on every new run and are salted on death.
- **Loot & secrets:** hidden walls, breakable walls, cursed altars, treasure rooms, weapon shrines, mimic chests, trapped merchants, lore tablets, random hunter ambushes, 10 random event kinds, checkpoints with fast travel, and optional routes above and below the main path.
- **13 bosses:** The Iron Regent, The Buried Titan, The Gloomroot Matriarch, The Hollow Stag, The Silent Saint, The Rimewrought Colossus, The Eternal Warden, The Fallen Seraph, The Morning Star, The Dying God, The Flame Devourer, The Forgotten King and the hidden **Shattered Soul** behind the Mirror Gate. Each has an arena, intro card, multiple phases, telegraphed patterns, music, death sequence and a randomised reward pool (legendary weapons, skins, armor, essences, upgrades, boss souls and more).
- **4 endings** at the Eternal Flame: Restore the Flame, Ashen Dawn (destroy it), The New Guardian, and the secret **Unbound Truth** (requires all 10 major lore pages and defeating the Shattered Soul). Each unlocks a weapon skin and is saved permanently.
- **Roguelite death loop:** dying returns you to the Sanctuary and resets the run loadout while keeping permanent progress — souls, essences, upgrades, unlocked weapons/skins/armor, lore, quests, bosses and endings. The world reshuffles each time.
- **Shining door loop:** a glowing themed **shining door** stands at the end of every region's antechamber; press **[E]** at it to return to the Sanctuary with your loadout intact and unlock the next region — no need to clear the map or defeat the guardian. In the Sanctuary, press **[E]** at the matching door on the far right to enter the next region directly. The guardian arena beyond the door remains available for its reward, and the left waygate opens region select for any unlocked region.

### Combat & movement

- **Fluid platforming:** fast acceleration/friction, coyote time, jump buffering, variable jump height, unlockable double jump, wall slide / wall jump / wall climb, ledge grabbing, ladders, one-way and breakable platforms, moving platforms, landing recovery and dust.
- **Ground roll & air dash:** the ground dash is a tucked forward **roll** with rotational animation, dust trail, low profile, i-frames and cancels into jump or attacks; the air dash is a free-aim burst with an extra-charge upgrade.
- **Combat feel:** 3-hit light combos, hold-to-charge heavy attacks, aerial attacks, parry with stagger and shockwave, stagger meter, critical hits, execute prompts on weakened enemies, weapon specials with cooldowns, ultimate ability (Ashen Judgment), combo multiplier, **Ember Fever** kill-chain (numbered chain that boosts souls/healing and detonates bonus bursts every 5 kills), hit-stop, screen shake, damage numbers, elemental statuses (burn, freeze, poison, bleed, shock, void), knockback and hit-stun.
- **Telegraphed enemies:** every attack has a readable wind-up and clear danger zone. Enemies are dangerous because of patterns and positioning, not bloated health bars.

### Weapons, gear & builds

- **25 unique weapons:** melee (Rustfang, Gravebreaker, Blood Reaper, Twin Ashes, Iron Verdict, Storm Pike, Hollow Claws, Bonecrusher, Moonblade, Chainfang), ranged (Ashen Bow, Repeater Crossbow, Soul Cannon, Throwing Blades, Flame Launcher, Frost Needle, Phantom Daggers), magic (Void Staff, Ember Wand, Frost Orb, Storm Grimoire, Blood Sigil) and bonus weapons (Cinder Javelin, Duskrend, Wraith Bell). Every weapon has its own stats, icon, swing sound, light/heavy/special behaviour and mechanic.
- **6 rarity tiers** (Common → Mythic) scaling damage, speed, crit and modifier count; **11 random modifiers** (Burning, Freezing, Poisonous, Bleeding, Explosive, Lifestealing, Shocking, Armor Breaking, Critical Damage, Faster Attacks, Increased Knockback) with real combat effects.
- **10 weapon skins** (Rusted, Royal, Corrupted, Frozen, Flameforged, Voidborn, Bone, Shadow, Crystal, Ancient Guardian) change weapon appearance and energy colours, swappable at Orla.
- **8 armor sets × 4 mixable pieces** (Fallen Knight, Royal Guard, Shadow Hunter, Flame Warden, Bone Warrior, Crystal Guardian, Void Assassin, Hollow Saint) change the character silhouette and grant defense, speed, dash cooldown, elemental resistance, crit and special bonuses.
- **Permanent upgrade lines** bought with souls at Morgrave: vitality, flasks/healing, damage, double jump, air dash charges/dash cooldown, ultimate, fortune, extra boon slots, and **Cinder Fever** for a longer, richer kill-chain.
- **16 Ash Boons** for run builds: damage, attack speed, crit, ward, elemental resist, stormdash, leech, greed, executioner, fleetfoot, flaming/frost edges, combo master, guardian angel, thorns and soul siphon.

### Enemies & bosses

- **39 enemy types** across archetypes: melee soldiers, ranged guards/casters, chargers, heavy bruisers, fast assassins, support healers, summoners, shield bearers, flyers, explosive miners, mimics, elites and hunters. Each has unique stats, resistances, sprite/colour, telegraphs, weaknesses, rewards, lore entry and bestiary card.
- **Elite variants, event guards, randomised mini-boss hunters, treasure chests and mimics** keep every run tense.

### Sanctuary & NPCs

- **Orla the Blacksmith** — train weapon mastery, temper rarity, change weapon skins and forge locked blueprints.
- **The Archivist** — lore library, bestiary, boss files and paid rumours.
- **Vesper the Merchant** — rotating shop of weapons, healing, boons, armor and rare items in the Sanctuary, and a trapped-in-level encounter.
- **Morgrave the Bonekeeper** — permanent upgrade tree paid with souls.
- **Ser Carrow, the Lost Knight** — side quest ("find my banner"); completing it unlocks him as a temporary companion and the Bone Warrior armor set.
- **The Flame Child** — evolving dialogue that tracks lore, bosses and endings, hinting at the truth behind the Flame.
- **In-world presentation:** hand-painted full-body NPC sprites with role-coloured auras, ground glow, drifting motes and floating nameplates; dialogue panels frame each character in a carved stone portrait alcove.
- **10 random event kinds:** trapped merchant, mimic chest, hidden elite ambush, cursed altar, guarded treasure room, lost NPC, weapon shrine, corrupted swarm room, secret passage and wandering hunter/mini-boss.

### UI, audio & performance

- **Hand-built dark-fantasy UI** with a dedicated pixel-art kit (`tools/gen_ui.py`): iron-and-gold 9-slice panels with rivets and gems, gilded/crimson/iron buttons, row cards, winged-sword crest, ornamental dividers, full-screen filigree frame, title embers, gold keycaps and themed sliders/scrollbars. Screens include title, intro, settings, region select, world map, region map, inventory and weapon comparison, quest log, NPC panels, merchant, loot, boons, events, rewards, pause, death, ending choice and endings.
- **Credits:** a full-screen auto-scrolling roll tells *The Ballad of the Fallen King* and *The Holy War* with cinematic fades and embers while the featured song **"Blade"** plays; fixed **Return to Title** button and **Esc**.
- **HUD:** health/shield, flasks, boon pips, dash charges, weapon slots and cooldowns, ultimate bar, souls/essences, combo counter, Ember Fever chain timer and personal best, minimap with markers, quest tracker, boss bar with phase pips, boss intros, prompts, section titles, toasts and optional FPS counter.
- **Audio:** 106 original WAV sound effects (weapon swings, impacts, enemy tells, UI, loot, voices, boss roars) and 13 music tracks — 12 original OGG pieces (menu, sanctuary, five regional themes shared across the 10 campaign regions, boss, boss_warden, boss_heart, boss_shattered, victory) plus the featured credits song **"Blade"** (`blade.mp3`).
- **Performance target:** 60 FPS on low-end hardware — 1280×720 fixed viewport, chunk/section enemy streaming, visibility-culled tile drawing, merged static collision, pooled audio players, texture atlases, lightweight custom `_draw` sprites/backdrops, no real-time 3D lighting or expensive post-processing. Three graphics presets (low/medium/high), optional screen shake, hit-stop, damage numbers, FPS cap and fullscreen.

---

## Screenshots

| | |
|---|---|
| ![Title](docs/screenshots/01_title.jpg) | ![Sanctuary](docs/screenshots/05_sanctuary.jpg) |
| ![Combat in the Fallen Kingdom](docs/screenshots/18_fallen_combat.jpg) | ![Boss intro — The Iron Regent](docs/screenshots/24_boss_intro.jpg) |
| ![Boss reward screen](docs/screenshots/27_boss_reward.jpg) | ![Inventory and boons](docs/screenshots/07_inventory.jpg) |
| ![Hollow Mines](docs/screenshots/29_hollow_mines.jpg) | ![Sunken Cathedral](docs/screenshots/31_sunken_cathedral.jpg) |
| ![Gloomroot Warrens](docs/screenshots/29b_gloomroot_warrens.jpg) | ![Frostveil Depths](docs/screenshots/31b_frostveil_depths.jpg) |
| ![The Sundered Heaven](docs/screenshots/32b_sundered_heaven.jpg) | ![The Devil's Maw](docs/screenshots/32c_devils_maw.jpg) |
| ![The Throne of Ruin](docs/screenshots/32d_throne_of_ruin.jpg) | ![The Cinderheart](docs/screenshots/33_cinderheart.jpg) |
| ![The Waygate region select](docs/screenshots/17_region_select.jpg) | ![World map](docs/screenshots/08_map_world.jpg) |
| ![Orla the Blacksmith](docs/screenshots/10_orla_forge.jpg) | ![Cinder Fever permanent upgrade](docs/screenshots/14_morgrave_upgrades.jpg) |
| ![Shining door at the end of the level](docs/screenshots/28_shining_door_arena.jpg) | ![Shining door in the Sanctuary](docs/screenshots/28b_sanctuary_shining_door.jpg) |
| ![Tucked ground roll](docs/screenshots/20b_fallen_roll.jpg) | ![Heart chamber](docs/screenshots/34_heart_chamber.jpg) |
| ![Ending choice](docs/screenshots/35_ending_choice.jpg) | ![The Truth ending](docs/screenshots/37_ending_truth.jpg) |

More in [`docs/screenshots/`](docs/screenshots/) — 40 optimized captures from the visual tour, including every region and screen. See [`docs/DESIGN.md`](docs/DESIGN.md) for systems and implementation notes and [`docs/TEST_REPORT.md`](docs/TEST_REPORT.md) for test coverage and latest results.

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
    boss.gd              13 bosses, phases, patterns, death + reward pool + drawing
    projectile.gd        Projectiles with kinds, gravity, bouncing, ground fire, beams
    pickup.gd            Loot pickups (souls, essence, heal, loot items, banner)
    companion.gd         Ser Carrow companion behaviour and drawing
  world/
    level_gen.gd         Section layout assembly, reachability validation, seeds, region rosters
    level.gd             Level runtime: collisions, streaming, pickups, checkpoints, lore, shrines,
                         events, arenas, boss flow, reward, portal, heart/mirror, map data, drawing
    level_templates.gd   Hand-designed room sections baked by tools/gen_templates.py
    backdrop.gd          Two-layer parallax backdrop + tinted gradients per region
  ui/
    ui.gd                GameUI CanvasLayer: every screen built in code on the pixel-art UI kit
    hud.gd               Custom-drawn HUD, boss UI, minimap, FPS
  tests/
    smoke.gd             Headless integration test suite
    tour.gd              Screenshot tour
assets/
  fonts/                 Cinzel, Cinzel Decorative, Spectral (SIL Open Font License)
  audio/sfx/             106 original WAV effects
  audio/music/           12 original OGG tracks (menu, sanctuary, 5 regional themes shared across 10 regions, boss/ending) + featured credits track blade.mp3 ("Blade")
  sprites/               Character/enemy/boss/weapon/prop/tile atlases, parallax backgrounds, UI kit, icons
tools/
  gen_sprites.py         Character, enemy, boss, weapon and tile atlases
  gen_bg.py              Parallax backdrops
  gen_extra_assets.py    Paletted backdrops/tilesets for Gloomroot, Frostveil and the three Holy War regions
  gen_templates.py       Bakes hand-designed room sections into level_templates.gd
  gen_ui.py / gen_npcs.py / gen_audio.py   UI kit, NPC portraits, original sound/music
  install_desktop.sh     Registers ASHENBOUND as a Linux desktop application
docs/
  screenshots/           In-game captures from the visual tour
  TEST_REPORT.md         Test coverage, bug history and latest results
  DESIGN.md              Systems, balance, content map and implementation notes
```

No binary scene blobs beyond `Main.tscn`: every screen and entity is built in readable GDScript, so systems are easy to extend. Adding a weapon = one dict in `db.gd` + move logic in `player.gd`; adding an enemy = one `_enemy(...)` entry + behaviour branch; adding a boss = one boss entry + pattern list; adding a room = one section template reused in region layouts.

---

## Testing & verification

- **Headless smoke suite** (`scripts/tests/smoke.gd`) drives the real game end-to-end: data integrity (25 weapons, 39 enemies, 13 bosses, 10 regions, 35 lore entries / 10 major pages, endings), procedural generation accessibility across all campaign regions and many seeds, UI construction for every screen (including the auto-scrolling credits roll, its *Fallen King* + *Holy War* story layout, self-scroll and *Blade* track), NPC actions, all 11 playable regions loaded and played (movement, roll, attacks, heavy, enemy kills, Ember Fever, secret walls, projectiles, loot/boon/event modals, all 25 weapon light/heavy/special probes, all 39 enemy spawn probes), the death → Sanctuary loop, all 13 boss fights including phase transitions, reward screens and continue flow, all 4 endings and skin unlocks, save/load round-trip, settings persistence and modal interactions.
- **Visual tour** (`scripts/tests/tour.gd`) drives the real UI and gameplay with a display to capture screenshots of every screen and region into `/tmp/ashshots/`.
- Latest results, coverage notes and bug history: see [`docs/TEST_REPORT.md`](docs/TEST_REPORT.md).

---

## Build from source

- Engine: **Godot 4.3 stable** (Linux x86_64 editor binary).
- Export preset: **Linux** (x86_64, embedded PCK, release template 4.3.stable).
- Output: `build/linux/Ashenbound.x86_64` (single self-contained executable, ~90 MB).
- Tests, docs, build and tools are excluded from the shipped PCK.

```bash
godot --headless --path . --import
godot --headless --path . --export-release "Linux" build/linux/Ashenbound.x86_64
```

---

## Credits & asset provenance

All design, code, world, names, lore, weapons, enemies, bosses, UI, backgrounds, sprites, sound effects and original score were created for this project. The featured credits song **"Blade"** (`assets/audio/music/blade.mp3`) plays over the credits roll and was included at the project owner's request. Fonts are SIL Open Font License (Cinzel, Cinzel Decorative, Spectral).

**Thank you for playing — and remember: the flame remembers.**
