# ASHENBOUND — Test Report

Latest run date: this build. Engine: Godot 4.3.stable (Linux x86_64, headless for smoke, GL Compatibility on display for tour).

## Automated integration suite (`--smoke`)

Command:

```bash
godot --headless --path . -- --smoke
```

**Latest result: `=== RESULT: 1951 passed, 0 failed ===`, exit code 0, zero script errors.** (Passed-check count can vary by a few between runs because loot rolls, shop offers and modifier rolls are random.)

The suite boots the real game (autoloads, main scene, real levels, real UI) and drives systems directly and through simulated input:

| Section | What is verified |
|---|---|
| [1] Data integrity | Weapon table (25 unique weapons, required keys, order, icons/audio names), 6 rarities, 11 modifiers, 10 skins, 8 armor sets × pieces, 9 upgrades (including Cinder Fever) and 16 boons, 39 enemies (required fields, region pools, lore entries), 13 bosses (pattern lists, phases, rewards, music, valid reward-pool weapon ids — including the three Holy War bosses), 10 regions (tiles, backdrops, tracks, pools, colors, cave regions — including The Sundered Heaven, The Devil's Maw and The Throne of Ruin), 35 lore entries (10 major, one per campaign region + 25 minor, including the God-vs-Devil holy war arc), 4 endings with unlock skins, quest/upgrade/shop data. |
| [2] Procedural generation | Generation + reachability validation for all 10 campaign regions across 8 seeds each and for the Cinderheart; all have reachable objective/boss arena; the next-region links are verified (Fallen → Hollow Mines → Gloomroot Warrens → Cursed Forest → Sunken Cathedral → Frostveil Depths → Ashen Citadel → The Sundered Heaven → The Devil's Maw → The Throne of Ruin → Cinderheart); antechamber is anchored right before the boss arena and the shining door is placed inside it before the boss trigger; every generated section is roofed by the screened cave ceiling and all 15 validated templates (including `cave_mouth`, `root_hollow`, `crystal_grotto`, `frozen_hollow`) pass reachability; layout hash/signature differs across seeds and repeats for the same seed; extra-room + cave-room variety and section shuffle honored; Cinderheart validation active. |
| [3] Sanctuary, UI screens | Profile creation/changes, UI builds every screen (title, confirm_new, auto-scrolling credits roll — verifies layout of the long Fallen King + Holy War story roll, self-scroll motion and that the Blade track starts — intro, settings, region_select (responsive 4-column layout for 11 cards), map, quests, inventory, pause, lore, boon, loot, event, reward, death, ending_choice, ending, all six NPC panels and tabs), buttons/toggles act on real state, upgrades/shop/quest/lore/banner actions, shop refresh/purchase, armor equip/mix, boons, companion toggle. |
| [4] Regions runtime | Enters all 11 playable regions (Fallen, Hollow Mines, Gloomroot Warrens, Cursed Forest, Sunken Cathedral, Frostveil Depths, Ashen Citadel, The Sundered Heaven, The Devil's Maw, The Throne of Ruin, Cinderheart) with real mounting. Per region: mode/tiles/enemy counts/player spawn/map data; simulated movement (right), jump, light combo, heavy, dash; enemy damage/kill and kill counters; secret wall break with heavy attack; projectile spawn/despawn; combat & loot modals; **ground dash roll** (enters `ST_DASH` with `dash_is_roll`, draws tucked frame 29, ends cleanly) and 25-weapon light/heavy/special probes; chest loot choice, boon pick, events; checkpoints & fast travel; quest banner pickup; all 39 enemy types spawned and probed; **Ember Fever** builds on kills and records a personal best; **death loop** (`Player._die` → death screen → `Profile.deaths` incremented → return to Sanctuary with player alive). |
| [4b] Shining door (skip allowed, [E]) | On a fresh save with only Fallen unlocked: enters Fallen, teleports to the glowing door at the right of the antechamber with the boss untriggered and every enemy still alive; checks prompt `[E] Enter ...`, verifies no auto-entry while standing at the door, simulates the **E** key (Input.action_press("interact")) → Sanctuary with loadout kept; checks the next region was unlocked without fighting the boss, the Sanctuary door points to Hollow Mines, its `[E]` prompt appears, standing at it does nothing, and pressing **E** travels straight into Hollow Mines. Also validates all region generations place a reachable `exit_pos` (reachability validator). |
| [5] Boss fights | All 13 bosses fought in sequence (Iron Regent, Buried Titan, Gloomroot Matriarch, Hollow Stag, Silent Saint, Rimewrought Colossus, Eternal Warden, Fallen Seraph, Morning Star, Dying God, Flame Devourer, Forgotten King, Shattered Soul): arena activation, intro, phase transitions at thresholds, kill, death handling, reward generation; reward screen opened via real flow; for region bosses the player stays in the arena after Continue, teleports back to the always-lit shining door at the end of the level (antechamber), checks the `[E]` prompt and that it waits for **E**, presses **E** → Sanctuary (with next region unlocked), then presses **E** at the Sanctuary's matching door → next region (including the two new links); Cinderheart keepers stay in the level; first-clear unlocks (double jump, ultimate, extra dash, all 10 campaign regions unlocked, Cinderheart unlocked after Dying God, Shattered Soul after Mirror Gate); reward pools vary between kills. |
| [6] Endings, save/load | All 4 endings resolved with real conditions and skin unlocks (restore → Ancient Guardian, destroy → Shadow, guardian → Flameforged, truth → Voidborn); truth gating by all 10 major lore fragments + Shattered Soul; profile save/load round-trip via `to_dict`/`from_dict` and export/import save string; settings persistence; region unlocks and meta progress preserved (older saves migrate unlocks from defeated bosses). |
| [7] UI modals runtime | Real button callbacks for inventory armor cycling, weapon upgrade/temper, shop purchase, lore open/close, merchant modal, event accept/decline, ending choice resolution, death acknowledge, NPC tab switching, pause close, etc., verifying screen transitions and pause state restore. |

Exit-time notes: the headless test quits while UI resources are cached, producing Godot's benign "resources still in use at exit" cleanup message; there are no runtime script errors.

## Visual screenshot tour (`--tour`)

Command:

```bash
DISPLAY=:0 godot --path . --audio-driver Dummy -- --tour   # writes 45 PNGs to /tmp/ashshots/ (Dummy audio avoids a PulseAudio stall on some machines)
```

**Latest result: exit code 0, zero script errors, 45 screenshots captured** (run with `--audio-driver Dummy`; the default PulseAudio driver stalled startup on the test machine) covering: title, settings, the auto-scrolling credits roll with *The Ballad of the Fallen King* and *The Holy War* story and Blade credits track, intro, Sanctuary walk, inventory, world map, region map, quest log, Orla (forge/temper), Archivist bestiary, Vesper shop, Morgrave upgrades, Carrow, Flame Child, region select, Fallen Kingdom combat (light/heavy/special), loot modal, boon modal, boss intro/fight/reward, the glowing shining door at the end of the level with its `[E]` prompt, the matching glowing shining door in the Sanctuary, Hollow Mines, Gloomroot Warrens, Cursed Forest, Sunken Cathedral, Frostveil Depths, Ashen Citadel, **The Sundered Heaven, The Devil's Maw, The Throne of Ruin**, Cinderheart, the tucked ground roll, heart chamber, ending choice, death screen, truth ending, pause. The tour now enters both doors with the **E** key (no teleport trigger).

Selected screenshots are stored in `docs/screenshots/` (40 optimized JPGs, including the three Holy War regions), refreshed after the Holy War expansion and credits-roll upgrade (pixel-art iron/gold frames, gilded buttons, crest, ornamental dividers, screen frame, themed sliders/scrollbars, redesign of the title, region select, NPC/inventory/map/quests/pause/reward/death/ending screens and HUD). UI-pass bugs found and fixed during the tour:
- `SpectralSC-SemiBold.ttf` was truncated on disk and silently rendered no glyphs; switched small-caps labels to the valid `Spectral-SemiBold.ttf`.
- Full-screen headings collided with the new frame's corner filigree; moved headings/buttons into the frame safe area.
- HUD leaked behind full-screen NPC and ending-choice panels; both are now HUD-hidden full-screen screens with the filigree frame.
- Default grey HSliders/scrollbars clashed with the kit; replaced with carved gold sliders and scrollbars.
- Title stats/footer labels were too small and tagline was cramped under the wordmark.

NPC art pass (same screenshots refreshed):
- Replaced the six primitive geometric world NPCs with full-body painted pixel sprites (`tools/gen_npcs.py` → `npc_orla/archivist/vesper/morgrave/carrow/flame_child.png`) with distinct silhouettes, shading, gear and thematic rim lighting.
- Added in-world contact shadows, role-coloured ground light/auras, drifting ember/rune/coin/ghost motes and readable floating nameplates; the field event version of Ser Carrow uses the same sprite.
- NPC dialogue panels now show the character inside an arched stone-and-iron portrait alcove (`ui_portrait_alcove.png`); the Flame Child portrait is scaled to fill the niche.
- All six dialogue panels and the Sanctuary row were inspected in the tour; layout verified with no clipped dialogue.

Holy War expansion pass fixes (this round):
- Waygate region select had 11 cards but only 3 columns × 3 rows: added a responsive 4-column layout, compact cards with shortened descriptions and lock lines, and verified no text overlaps or footer clipping.
- World map hardcoded 8 rows and clipped the new regions: row height now scales to 11 entries so all regions and the Cinderheart fit above the legend.
- Archived boss files listed only 8 hardcoded bosses: now driven by `DB.BOSS_ORDER` (all 13).
- Hardcoded "seven pages / ten guardians / 22 lore" UI and ending references replaced with dynamic `DB.major_lore_total()`, `DB.BOSSES.size()` and `DB.LORE_ORDER.size()`; Cinderheart unlock moved from Eternal Warden to the Dying God / Throne of Ruin door while keeping old-save migration.
- Credits roll gained *The Holy War* chapter and updated counts; scroll layout, self-scroll and Blade-music checks remain green.
- New regions use paletted backdrop and tileset variants (`bg_r9`–`bg_r11`, `tiles_r8`–`tiles_r10`) plus themed story toasts; all generated seeds pass reachability.

Earlier tour fixes (preserved):

- Wrapped labels not wrapping when `position` was set before `size` (intro, ending, credits, ending-choice excerpts, NPC dialogue).
- HUD center-aligned text offset off-screen (boss name/title, phase banner, section title).
- HUD panels and dialogs overlapping during NPC panels (HUD z-order).
- Flask row overlapping heal hint and boon pips; weapon card clipping/overlap.
- HUD transient title/toast leaking between levels (Sanctuary title shown in Hollow Mines).
- World map footer overlapping the Cinderheart card; region select footer clipping and cards overlapping the back button.
- Forge/temper/upgrade/shop row buttons clipped outside the scroll area (container min-width blowup; buttons collapsed to slivers after clipping).
- Loot modal weapon icon covering the item name; intro button overlapping story text; NPC header name overlapping the role label.
- Quest log text clipped by fixed label heights/overlapping the close button.
- Boss reward screen not opening in test mode; death-loop test counting the wrong field.
- Runtime fixes discovered by tests: `enemy.gd` `_count_summons` touching `Boss.summoner_owner`; `hp_bar_delay` field name; missing SFX aliases (`buy`, `forge`, `loot_rare`, `lore_major`, `flame_child` voice).

## Manual verification checklist (performed on the running build)

- Launch → title → New Pilgrimage → intro → Sanctuary: no errors; music fades in; all six NPCs open their panels; portal opens region select; travel to Fallen Kingdom works; camera/parallax/minimap/HUD update correctly.
- Movement feel: run, jump, double jump (after unlock), wall slide/jump, dash/air dash, ladders, ledge grab, breakable/one-way platforms; pause/inventory/map/quests open and close with keyboard and restore gameplay.
- Combat: light combos, charged heavy, parry, special, ultimate, healing, weapon swap, enemy telegraphs, statuses, loot pickups, chest modal, boon modal, event modal, checkpoint fast travel, merchant shop.
- Boss: entering arena starts intro/music/boss bar; phases trigger; death triggers reward screen; Continue returns to Sanctuary/unlocks next region.
- Death: HP to 0 → death screen stats → Return to Sanctuary → seeds/layout change, meta kept, save persists across relaunch.
- Endings: heart chamber choices (including locked Truth before requirements); ending text, skin unlock and return to title/Sanctuary.
- Settings: every toggle/cycle/slider updates config, saves, and applies immediately (FPS counter toggles, FPS limit, fullscreen, graphics presets).
- Performance: FPS counter displays ~36–60 FPS at 1280×720 on the software-rendered test VM while background tooling runs (4-core host load ~2), with 60 FPS reached in several regions and boss fights; cave ceilings are batched into 16×16-tile chunk textures during level load, cutting static tile draw calls from hundreds per frame to roughly 6 and avoiding frame hitching while moving through roofed levels.

## Exported build verification

- `godot --headless --path . --export-release "Linux" build/linux/Ashenbound.x86_64` completes with exit 0 and no export warnings affecting content.
- Output `build/linux/Ashenbound.x86_64` (~90 MB, embedded PCK) launches to the title screen on desktop and runs without script errors.
- Export filter excludes `scripts/tests/*`, `docs/*`, `build/*`, `*.md`; content includes all scripts, autoloads, scenes, fonts, sprites, SFX and music.

## Known limitations / notes

- Key bindings are defined in `scripts/core/cfg.gd` rather than a in-game rebinding screen (gamepad bindings included).
- Procedural art/audio is generated for this project and stylised rather than hand-painted/hand-recorded; this keeps the game lightweight and self-contained.
- The tour and smoke scripts overwrite the local `user://ashenbound_save.json` profile with test state; the save was reset to a clean first-run state after testing.
- Seed variation and reachability validation run on the real generator; balance is tuned by inspection and simulated combat probes, not by long human playtest sessions.
