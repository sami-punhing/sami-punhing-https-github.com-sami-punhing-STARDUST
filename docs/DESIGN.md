# ASHENBOUND — Design & Implementation Notes

This document maps the implementation to the design brief and explains how the systems fit together so the game can be extended or tuned.

## 1. Architecture at a glance

- **Engine**: Godot 4.3 stable, GDScript, GL Compatibility renderer, 1280×720 base viewport with `canvas_items` stretch and `keep` aspect. Pixel snapping enabled; linear texture filtering disabled in favour of consistent pixel sprites/atlases (UI backgrounds are smooth gradients).
- **One scene**: `scenes/Main.tscn` only holds the root node (`scripts/main.gd`). Everything else — levels, player, enemies, bosses, projectiles, FX, UI screens, HUD — is built in code, which keeps diffs readable and makes systems easy to extend.
- **Autoloads**:
  - `Cfg` — settings persistence (`ConfigFile` at `user://ashenbound_settings.cfg`), input map registration (keyboard + mouse + gamepad), window/quality application, `fx_level()` quality scaling.
  - `DB` — static design data and lookup helpers. No runtime state. Built once in `_ready()`.
  - `Profile` — meta save (`user://ashenbound_save.json`), permanent progression, current run state, roll/shop/quest/ending logic, signals for UI updates.
  - `Sfx` — pooled SFX players, crossfading music pair, voice lines, graceful missing-file handling and alias map.
- **Main state machine**: `boot → title → intro → sanctuary ⇄ region ⇄ dead → ending`. It owns level mounting/unmounting, modal routing, autosave, pause ownership, fast travel, boss defeat → reward → sanctuary flow, death → Sanctuary flow and ending sequences.
- **Level runtime** (`scripts/world/level.gd`): owns the tile grid, colliders, streaming, pickups, checkpoints, lore, shrines, events, arenas, boss spawn, rewards, portal/fast travel, heart/mirror interactions, secret-wall break checks, map data, quest item spawns and all world drawing. `LevelGen` produces a plain dictionary description (grid, sections, entities, exits, zones) which `Level.configure()` consumes.
- **Entities**: `player.gd`, `enemy.gd`, `boss.gd`, `projectile.gd`, `pickup.gd` are self-contained `CharacterBody2D`/`Area2D` nodes drawing themselves with lightweight custom `_draw()` calls (no imported animation trees, no 3D). Shared combat math lives in the entity scripts; `Profile.run_stats()` supplies aggregated stat multipliers.

## 2. Movement & combat feel

**Movement tuning** (see `player.gd` constants): fast acceleration/friction, run speed 258 px/s base, slightly higher air control, coyote time (~0.1 s), jump buffer (~0.12 s), variable jump height (release cuts upward velocity), wall slide cap, wall jump impulse with horizontal momentum lockout, ladder climb, ledge grab/snap, **ground dash is a tucked roll** (`ROLL_SPEED` 470 px/s for 0.24 s, frame 29 of the player sheet rotating around the body, dust trails, low profile, i-frames, cancels into light/heavy attacks and jump-cancels into a hop out of the tumble); **air dash** stays a free-aim dash burst (`DASH_SPEED` 650, 0.14 s) with charges gated by `wings`/`emberstep` upgrades; shared cooldown and dash-cancel attack windows, one-way platforms and moving platforms.

**Combat model**:
- Light attacks chain 3-hit combos with per-weapon timing, reach, hit counts and movement (lunges, dashes, ranged shots).
- Heavy attacks support hold-to-charge (`charge_max`) with a release window; many have shockwaves, charged projectiles, guard break or ground slams.
- Weapon specials (`R`) are per-weapon mechanics with individual cooldown `special_cd`; `Soul Siphon` boon converts special hits to healing.
- Parry (`L`) opens a short window; success negates damage, staggers the attacker, triggers hit-stop/shake, reflects projectiles, and (with `Ashen Thorns`) emits a shockwave.
- Critical hits roll from weapon base crit + armor + boons + `Cruelty`; `crit_damage` scales multiplier.
- Stagger/poise builds per hit; when broken, enemies are interrupted, take bonus damage from `Executioner`, and can be finished with an execute prompt for bonus damage and instant kills on weakened foes.
- Statuses: burning (DoT), freezing/chill (slow), poison, bleed, shock, armor break (defense reduction), knockback and hit-stun; resistances reduce elemental/hazard damage.
- Ultimate: `Ashen Judgment` meter charges from damage dealt/taken; unlocked via `judgment` upgrade; `T` releases a powerful area strike.
- **Ember Fever kill-chain**: every non-summoned kill inside a 4.5 s window (5.5–7.5 s with the `fever` upgrade) raises the chain and adds +4.5%/+1% per rank to soul gain from kills (cap 25). Every 5th chain step detonates a bonus-soul burst (+8% per rank, escalating), heals 4–8 HP and drops a soul pickup; kills during high chain also raise heal/soul drop odds. The HUD shows the chain count, remaining window bar and personal best; the best chain is stored in `Profile.stats.best_fever` and shown on the death screen. The chain resets when the timer expires or the player dies.
- Feedback: hit-stop (`Cfg.hitstop`), camera shake (`Cfg.screen_shake`), damage numbers (`Cfg.damage_numbers`), hit flashes, particles scaled by `Cfg.fx_level()`, SFX variants, combo counter with damage bonus, kill/heal/currency popups.

**Classic 3-hit combos + weapon identity**: each of the 25 weapons defines damage, interval, range, knockback, crit, combo/shot counts, mechanic, special, special cooldown, heavy name/multiplier/knockback, cost, tag, type, icon index and SFX. `player.gd` branches on weapon id for the distinctive mechanic (e.g. Gravebreaker shockwaves, Blood Reaper stacking damage on consecutive hits, Moonblade teleport slash, Chainfang pull, Bonecrusher armor break, ranged projectiles with multi-shot/spread/pierce, magic effects like Void pull, Ember bursts, Frost Orb aoe slow, Storm chain lightning, Blood Sigil lifesteal).
- Two active weapon slots (`weapons` array, `active` index); swap with `X`; new drops can replace active or be kept in the two-slot loadout.

**Player rendering**: procedural layered sprite (`player.gd` `_draw`) draws armor silhouette by equipped chest/helm/boots, glowing blue chest ember, cape/cloth, hood, weapon shape tinted by weapon skin palette, animation poses driven by state/timers (run cycle, jump/fall, crouch, dash afterimages, wall slide, ladder, ledge, attack arcs, parry shield flash, death dissolve). Armor pieces and weapon skins thus visibly change the character without needing a separate sprite sheet per combination.

## 3. Level generation

`LevelGen.generate(region_id, seed, mode)`:
1. Builds a seeded RNG and selects the region config (tileset, size, hazard, enemy pools, backdrop, music, colour, boss).
2. Assembles hand-designed sections from `SECTIONS[region]`:
   - `start` first, `antechamber` and `boss_arena` anchored at the end.
   - Interior rooms are shuffled per seed (Fisher–Yates), with a 70% chance to insert one extra room from `["bridge", "split", "vertical_up", "vertical_down", "elite", "gauntlet", "cavern", "ruins"]` and a 72% chance to insert an extra cavern room from `["cave_mouth", "root_hollow", "crystal_grotto", "frozen_hollow"]` — longer, more varied runs.
   - Every section is roofed by `cave_roof()` from `tools/gen_templates.py`: a jagged stalactite ceiling with 5-tile band smoothing so no hanging column can block a valid jump or ladder route. The baked `level_templates.gd` keeps the exact same validated layouts.
   - The Cinderheart variant additionally runs a **reachability validation** (BFS over walkable/jumpable/ladder tiles across section boundaries) and rejects impossible layouts.
3. Each section template paints solid tiles, one-way platforms, breakable platforms, ladders, hazards (spikes/lava/poison/holy water), blocks, gates, chest spots, lore spots, shrines, checkpoints, event anchors, breakable secret walls and enemy spawn markers. `Level` then merges per-row collision spans into static bodies (respecting one-way and breakable rules).
4. Entities/encounters are placed from the region pools (normal/ranged/elite/rare) with difficulty scaling, event selection, quest items (Cinder Javelin etc.) and secrets. Seeds vary layout, section order, extra rooms, enemy placement, chest/lore locations and loot rolls.
5. On death or new run, the run seed is re-salted so levels and loot differ; a `leave_region`/`start_run` call advances the seed.

**Streaming & performance**: Enemy activation/culling uses distance windows around the camera; only nearby sections draw entities/FX; background parallax layers are single scaled textures; tiles draw from small region atlases with visibility culling; one merged static body per row span + separate one-way bodies keeps physics bodies low. Level is rebuilt per mount and freed on transition (`_free_level`), so only one region lives in memory.

## 4. Enemies (39)

All enemies share `enemy.gd` with data in `DB.ENEMIES`: id, name, category, hp, damage, speed, range, attack range, attack cooldown, telegraph time, soul/essence rewards, weakness/hint, lore, region pools, scale, colour, resistances, armor, stagger resistance, and behaviour flags (`charger`, `ranged`, `shots`, `heal`, `summon`, `summon_cap`, `shield`, `fly`, `burrow`, `fuse`, `mimic`, `dash`, `aoe`, `shockwave`, etc.). Behaviours include patrol/aggro, windup telegraphs with readable silhouettes/flash, melee/ranged attacks, charge dashes, burrow ambushes, summoning, ally healing, shielding, flying sine movement, fuse explosions, mimic chest reveal, elite modifiers (more HP/damage/rewards), status resistances and weakness multipliers. Every enemy has its own procedural sprite/colours, death burst, SFX, loot table (souls, occasional essence, rare chest/mods), bestiary entry and lore.

## 5. Bosses (10)

`boss.gd` + `DB.BOSSES` define the 10 fights: Iron Regent, Buried Titan, Gloomroot Matriarch (emerald stag AI, poison casts, adds), Hollow Stag, Silent Saint, Rimewrought Colossus (frozen titan AI, ice casts, adds), Eternal Warden, Flame Devourer, Forgotten King, Shattered Soul. New bosses alias an existing AI via their `"ai"` data field while keeping their own id, sprite column (bosses.png is now 10×2 cells), theme colour, scale, cast element, summons, music, intro/death SFX aliases, reward pool and major/minor lore. Each has an arena (template in `level_gen.gd`), intro card (name/title/description, 2.35 s), phase thresholds (typically at 66% and 33% HP) with phase banners and faster patterns, music track (`boss`, `boss_warden`, `boss_heart`, `boss_shattered`), and a reward pool.

Patterns are implemented as telegraphed states (windup → active → recover), including dashes/charges, slams/shockwaves, projectile fans, rain (debris/fire), beams, ring bursts, summons, teleports and arenas hazards. Bosses have poise/stagger windows, resistances, and a dramatic death sequence with slow-motion burst, SFX, guardian death track and then the **reward screen** (`main.on_boss_defeated` → `ui.open_reward_screen`).

**Reward flow**: `Level.on_boss_killed` rolls a weapon instance from the boss pool (rarity, base, mods, skin possibilities), plus extras (permanent essence, souls, first-clear upgrade grants like double jump / ultimate / extra dash, skin, armor, boon, blueprint, boss soul). The reward screen shows item icon, rarity, stats, modifiers, comparison/replace logic, extra rewards and first-clear gifts. Continuing:
- **Shining door (always available, [E] to enter)**: a glowing rounded-arch portal in a stone frame sits at the right of every region's antechamber (`exit_pos` from `LevelGen.generate`, just before the guardian arena, themed in the next region's colours and gold name). It is **not** gated on clearing enemies or defeating the guardian. The prompt `[E] Enter <next region>` appears when near; pressing **[E]** calls `main.on_exit_door_entered`, keeps the run loadout (so weapons can be tempered at Orla), returns to the Sanctuary with `run.next_region` set and unlocks the next region (`Profile.unlock_region`). There is no auto walk-through trigger.
- Region bosses → mark defeated and unlock the next region; after the reward screen Continue the player stays in the arena with a reminder to return to the shining door behind them (the arena gate opens on death of the guardian).
- In the Sanctuary the matching **glowing shining door** stands at the far right of the hall (`next_door_pos`); pressing **[E]** at it calls `main.on_next_door_entered` → `travel_to_region(next)` and goes straight into the next region (Fallen Kingdom → Hollow Mines → Gloomroot Warrens → Cursed Forest → Sunken Cathedral → Frostveil Depths → Ashen Citadel → Cinderheart). The left waygate still opens region select for replaying any unlocked region. Entering a region clears `run.next_region`.
- Cinderheart keepers (Flame Devourer, Forgotten King) stay in the level; defeating both opens the **Mirror Gate**.
- Hidden boss (Shattered Soul) opens after the Mirror Gate when all major lore is found; defeating it enables the truth ending.

## 6. Sanctuary & NPCs

The Sanctuary is a bespoke safe level (start shrine, campfire, six NPC pedestals, portal). Each NPC is drawn in-world with a full-body painted pixel sprite (`assets/sprites/npc_*.png`, generated by `tools/gen_npcs.py`) with a contact shadow, role-coloured ground light and aura, drifting motes, and a floating nameplate; the dialogue panel shows the same character inside an arched stone-and-iron portrait alcove (`ui_portrait_alcove.png`) beside their name, role and dialogue. NPCs open dedicated panels built in `ui.gd`:
- **Orla** (`forge`/`temper`/`skins` tabs): train weapon mastery (souls, raises level and damage), raise in-hand weapon rarity with essences/souls, change weapon skin among unlocked ones, forge locked weapon blueprints.
- **Archivist**: lore library (major/minor lore entries, realm/region history), bestiary (defeated enemies), boss files, and paid rumours revealing a random secret/boss hint.
- **Vesper**: rotating shop with offers (weapons, healing, armor, boons, rare items, currency), buy with souls/essences; also appears randomly in levels as the trapped merchant event.
- **Morgrave the Bonekeeper**: permanent upgrade lines (vitality, flasks, damage, double jump, air dash, ultimate, fortune, boon slots, Cinder Fever) with rank costs and prerequisites.
- **Ser Carrow, the Lost Knight**: starts the banner quest; banner spawns in a random region location during subsequent runs, marked on HUD/map; collecting and returning it unlocks Carrow as a temporary companion (fights alongside you when requested) and the Bone Warrior armor set.
- **Flame Child**: evolving dialogue keyed to lore count, bosses defeated, first clear and endings; connected to the truth ending.

## 7. Progression, loot & economy

**Permanent**: souls, essences, upgrades (9 lines with ranks up to 5), unlocked weapons, weapon mastery per base, unlocked skins, unlocked armor sets, lore (22 entries including 7 major pages), bosses defeated, endings seen, deaths, knight quest flag, flame child talks, archivist discoveries, best Ember Fever, unlocked regions (Fallen start → Hollow Mines after Iron Regent → Gloomroot Warrens after Buried Titan → Cursed Forest after Gloomroot Matriarch → Sunken Cathedral after Hollow Stag → Frostveil Depths after Silent Saint → Ashen Citadel after Rimewrought Colossus → Cinderheart after Eternal Warden). Older saves are migrated on load from their defeated bosses.

**Temporary**: run weapons (max 2 slots) with rarity + modifiers, active slot, Ash Boons (up to slots; 16 possible), flasks left, accumulated souls/essence modifiers, companion flag, run seed, region state. `reset_run_loadout` clears these on death/victory while keeping meta progress.

**Weapon instance model**: `{"uid", "base", "rarity" (0–5), "mods" (array up to 3 by rarity), "skin", "mastery"}`. `Profile.roll_weapon_instance(base, rarity_bias, luck)` rolls rarity and modifiers weighted by luck/fortune; weapon effective stats scale with rarity, mastery and run upgrades; modifiers apply real effects in combat (burning/freezing/poison/bleed/shock/armor break/lifesteal/explosion/crit damage/attack speed/knockback).

**Armor**: 8 sets × 4 slots (`helm`, `chest`, `boots`, `charm`/accessory — see `DB.ARMOR_SETS`/`PIECES`), each piece mixable and equipped independently. Aggregate stats feed `run_stats()` (max HP, damage mult, attack speed, crit, crit damage, move speed, dash cooldown, defense, elemental resistance, soul gain, heal bonus, ultimate charge, luck, air dash, lifesteal on kill, lava ward, parry window).

**Endings**: chosen at the Eternal Flame altar (`Level._interact_heart` → `ui.open_ending_choice`). Restore, Destroy and Guardian are always available once you reach the Heart; **Truth** requires all 7 major lore pages and defeating the hidden boss (Shattered Soul). Each ending has its own full-screen text, unlocks a skin (Ancient Guardian / Shadow / Flameforged / Voidborn) and is recorded for the 4/4 completion display. After an ending, the run ends and you return to the title/Sanctuary loop with meta progress preserved.

**Quest/lore**: 7 major lore pages (one per campaign region, found in exploration/secret areas/bosses) and 15 minor lore entries covering world, NPCs, enemies and places (22 total); counts in the UI are derived from `DB.major_lore_total()`, `DB.BOSSES.size()`, `DB.REGIONS.size()` and `DB.LORE_ORDER.size()`. `Profile.all_major_lore()` gates the Mirror Gate and truth ending. Death/sanctuary events are recorded in the quest log/map.

## 8. UI/UX

`ui.gd` (GameUI CanvasLayer) builds every screen in code on top of a shared widget toolkit: `_panel` (9-slice `ui_panel.png` iron-and-gold frame with StyleBoxTexture, tinted per region/rarity), `_label` (with working word-wrap and shadows), `_button` (StyleBoxTexture `ui_btn_{iron,gilded,crimson,disabled}_{normal,hover,pressed,disabled}.png` chosen from accent colour; SFX, functional callbacks only), `_card`/scroll containers (`ui_panel_row.png` row frames with themed gold scrollbars), `_ornament` (`ui_divider.png`), `_crest` (`ui_crest.png`), `_frame` (`ui_screenframe.png` filigree overlay on full-screen screens), `_logo` (Cinzel Decorative headings), the `TitleEmbers` ember/ash particle layer, and themed HSliders. All kit art is regenerated by `tools/gen_ui.py`. Headings use Cinzel Decorative; small-caps labels use Spectral SemiBold; body copy uses Spectral Regular. Screens:
Title (Continue/New Pilgrimage/Settings/Credits/Quit, summary stats), Confirm New, **Credits** (full-screen auto-scrolling roll built from a `CreditsScroll` control that lays out a long *Ballad of the Fallen King* story and credits in a clipped VBox, scrolls upward slowly by itself over ~2.6 minutes with top/bottom fade masks, embers, fixed Return to Title button and Esc handling; plays the non-looping `blade` track and restores `menu` music on exit), Intro cinematic (story + controls), Settings (graphics quality, fullscreen, vsync, FPS limit/counter, shake, hitstop, damage numbers, aim mode, volumes, back), Region Select, Sanctuary NPC panels, Merchant modal, Inventory (weapons, comparison, temper/rarity/skin, armor slots/mix, stats, boons), Map (world + region with explored sections, secret/boss/NPC/checkpoint markers, fast travel), Quest log, Pause, Lore reader, Boon pick, Loot pick (weapon vs take essence/shards, event loot keys), Event modal (all choices/costs/outcomes), Ending choice (4 cards, locked states), Reward screen, Death screen (run stats, return), Ending screen (full text, unlocks, return).

HUD (`hud.gd`) is custom-drawn for performance using the same kit: iron-framed translucent panels (`ui_hud_panel.png` via cached StyleBoxTextures), riveted HP bar with quarter marks, ember medallion flasks, diamond boon pips, dash/air-jump dial, carved ultimate bar, two rarity-framed weapon cards with cooldown bars and mod diamonds, souls/essence panel with combo, Ember Fever chain panel (count, timer bar, best), minimap panel (region name, outlined explored section blocks in a sliding window around the player, special colour for boss/heart rooms, secret chest/shrine/lore/checkpoint/boss markers, pulsing player dot), quest tracker, boss bar with riveted frame, delayed damage ghost, phase pips and name/title, crest-backed boss intro overlay, phase flash text, keycap-promoted interaction prompt (`[E]` parsed and drawn on `ui_keycap.png`), section title with ornamental divider, toast, vignette + low-HP pulse + hit flash, FPS counter, hints. HUD layout avoids overlapping fixed panels (flasks sized dynamically, boon pips laid out after flasks, right-side panels sized to fit).

Modals hide the HUD and pause gameplay appropriately (`hides_hud()`, `pauses_gameplay()`); full-screen screens hide the HUD, pause, and receive the `ui_screenframe.png` overlay, while in-field quick modals (merchant/lore/boon/loot/event) keep the HUD. Input router in `main._input` handles Esc/I/M/Tab/F11; modals emit `modal_closed` to restore control.

## 9. Audio & art

- **Music**: 13 tracks — 12 original OGG tracks (menu, sanctuary, 5 regional themes shared across the 7 campaign regions, boss, boss_warden, boss_heart, boss_shattered, victory) plus the featured credits song **"Blade"** (`assets/audio/music/blade.mp3`, one-shot/non-looping, played by `Sfx.play_music("blade")` when the credits roll opens). `Sfx._get_music` resolves `.ogg`, then `.mp3`, then `.wav`. Crossfaded via two `AudioStreamPlayer`s with `_music_tween`; `Sfx.play_music(name)` called when entering levels/arenas/endings, and the title's `menu` theme resumes when leaving credits.
- **SFX**: 106 original WAV effects: 25 weapon attack sounds, hits (light/heavy/crit/finish), parry, dash, jump/double jump/wall jump/land/ledge grab, enemy hurt/die/telegraph, explosions, magic, statuses, boss intro/death per boss, boss roar/hurt, UI confirm/move/back/denied/purchase, menu/equip/pickup/chest/checkpoint/portal/gate/quest/lore/teleport/break/summon/bell/burrow/chain/heal/hurt/respawn/death, 7 NPC voices.
- **Backdrops & sprites**: 2-layer parallax per region + title + sanctuary, generated vignette and particle textures, tile atlases per region, prop atlas, UI icon atlas, weapon icon atlas, full-body character/enemy/boss sprite atlases, and six painted NPC sprites plus the portrait alcove (`tools/gen_npcs.py`). `Backdrop` (CanvasLayer/Node2D) draws bg layers with camera parallax and gradient tint. No shaders or post-processing.
- **Fonts**: Cinzel + Cinzel Decorative (display/headers) and Spectral (body) under `assets/fonts/`, SIL OFL.

## 10. Graphics settings & performance

`Cfg.graphics` = low/medium/high (persisted). `Cfg.fx_level()` returns 0/1/2 used by FX code to scale particle counts, burst density, screen-shake intensity and optional glow/alpha overlays; low cuts particles/vignette extras. Additional comfort toggles: shake, hit-stop, damage numbers, FPS counter, FPS limit (30/60/120/144/unlimited), vsync, fullscreen, aim mode (auto facing vs mouse). Window created at 1280×720 with `window_width_override/height_override`; `apply_window()` handles fullscreen and viewport stretch.

Performance techniques used: custom `_draw` primitives and a few atlases instead of per-frame scene trees; merged row collision; off-screen entity activation; single-level memory footprint; pooled audio; capped particles; no per-frame dynamic allocations in hot loops where avoidable; `queue_redraw` only on HUD/visible nodes; headless tests run fast.

**Measured**: the game holds 60 FPS (vsync) at 1280×720 in the tour at high/medium settings on the dev machine, and stays playable at the 741×416 forced window size used for some captures; smoke suite completes in ~2–3 minutes headless.

## 11. Stage mapping (1–6 from the brief)

1. **Stage 1** — Player movement + wall jump + dash + Rustfang + Fallen Soldier + basic combat: `player.gd`, `enemy.gd` basic states, starting loadout `rustfang`, `level_gen.gd` start section, `smoke.gd` movement probes.
2. **Stage 2** — Large test level, camera, enemy AI, health/damage, loot: `level.gd` tile/collision/camera/streaming, enemy behaviours, pickups and chests.
3. **Stage 3** — Multiple weapons, modifiers, inventory, NPCs, basic progression: 25 weapon definitions, rarity/mods rolls, inventory screen, Orla/Archivist/Vesper/Morgrave/Carrow/Flame Child, upgrade shop, mastery/tempering/skins.
4. **Stage 4** — Procedural generation, multiple regions, more enemies, events, bosses: `level_gen.gd` section assembly + validation, 7 regions + Cinderheart, 39 enemies, 10 event kinds, 10 bosses with patterns/phases/rewards, roofed cavern levels.
5. **Stage 5** — Permanent upgrades, story, quests, skins, endings: upgrades, lore/quest chain, 10 skins, 4 endings, companion, Flame Child, Archivist, banner quest.
6. **Stage 6** — UI polish, audio, optimization, save, settings, bug fixes: custom UI/HUD, 106 SFX + 13 music tracks + auto-scrolling credits ballad, graphics presets/FPS options, JSON save/autosave/export-import, settings persistence, smoke+tour test runs and fixes.

## 12. Extension guide

- **Add a weapon**: append a dict in `DB._build_weapons()` (id, name, type, tag, dmg, interval, range, kb, crit, combo/shot, mechanic, special, special_name, special_cd, heavy_name, heavy_mult, cost, desc, icon, sfx), add `WEAPON_ORDER.append(w.id)` (already automatic in `_weapon` helper), optionally add a branch in `player.gd` for its special/heavy and a `_draw_weapon_shape` style case; add an icon region (weapons atlas row) and an `atk_<id>.wav`. The forge/skins/inventory/HUD/smoke suite pick it up automatically.
- **Add an enemy**: add `_enemy(...)` entry in `DB._build_enemies()`, a behaviour branch in `enemy.gd` (`_ai_*` / `_attack_*`), optional draw variant, add to region pools, add lore bestiary text. Spawn probes in `smoke.gd` cover it.
- **Add a boss**: add a `DB._boss(...)` entry with arena template/pattern list/reward pool/music, create/extend the arena section in `level_gen.gd`, add pattern handling in `boss.gd`, and add its id to the smoke boss list.
- **Add a room template**: add a maker in `tools/gen_templates.py` (roofed via `ROOF_TEMPLATES`), re-bake `level_templates.gd` with `write_gd()`, then use it in region layouts; run `smoke.gd` — reachability is validated for generation. Legacy generator note: sections live in `level_gen.gd` (width, height, paint function / tiles layout, spawn markers), add to the extra/rotation pool and `SECTIONS` list; run `smoke.gd` — reachability is validated for generation.
- **Add an event**: add a kind in `level.gd` event placement (`_spawn_events`), guarding logic, `on_event_choice` handling and the `ui.open_event_modal` payload; options resolve through `Level.open_loot_choice_response` for loot events.
- **Add an upgrade/boon/armor/skin**: data-only in `DB` plus a stat hook in `Profile.run_stats()`/`apply_shrine_boon`/combat code for new effects. UI panels are data-driven from `DB`.
