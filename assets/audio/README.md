# ASHENBOUND — Audio Assets

Everything in this folder is **original, procedurally synthesized** audio for
ASHENBOUND. No external samples, loops or recordings are used: every sample is
computed mathematically from oscillators, noise, envelopes and filters.

## Regenerating

```bash
python3 tools/gen_audio.py                 # rebuild everything (music + SFX)
python3 tools/gen_audio.py --only sfx      # only the 106 sound effects (~20 s)
python3 tools/gen_audio.py --only music    # only the 12 music tracks
python3 tools/gen_audio.py --jobs 4        # more parallel workers (needs RAM)
python3 tools/gen_audio.py --tracks  menu,boss   # rebuild selected tracks
```

Requirements: Python 3 with `numpy`, plus `ffmpeg` (with `libvorbis`) on PATH
for OGG encoding. The generator is fully deterministic (fixed seed `0xA5E8B0`);
re-running reproduces the same audio byte-for-byte.

`tools/gen_audio.py` is a single self-contained file (synthesis toolkit,
instruments, 12 compositions, 106 SFX designs, encoder, manifest writer and
verifier). `tools/audio_manifest.json` lists every generated file with its
duration, description and size.

## Music (`music/*.ogg`)

Mono 44.1 kHz OGG Vorbis (q4), seamless loops (reverb/delay tails are folded
around the loop point), whole number of bars, master peak −2.0 dBFS (decoded OGG peak about −1.2 to −2.2 dBFS).

| Track | Mood | Key | BPM | Bars | Length |
|---|---|---|---|---|---|
| `menu` | Ash and ember at the edge of the kingdom | D minor | 66 | 16 | 58.2 s |
| `sanctuary` | Safe haven, warm hearth-light | F major | 70 | 16 | 54.9 s |
| `region1` | The Fallen Kingdom — trampled banners, discordant strings | D minor | 108 | 24 | 53.3 s |
| `region2` | The Hollow Mines — hypnotic, echoing, pickaxes in the dark | E Phrygian | 100 | 20 | 48.0 s |
| `region3` | The Cursed Forest — flowing, leafy, restless | A Dorian | 104 | 24 | 55.4 s |
| `region4` | The Sunken Cathedral — solemn, submerged organ and choir | C minor | 88 | 20 | 54.5 s |
| `region5` | The Ashen Citadel — relentless march to the throne | F minor | 126 | 28 | 53.3 s |
| `boss` | Standard boss — urgent, shifting between minor and major colour | E minor | 150 | 32 | 51.2 s |
| `boss_warden` | Eternal Warden — grand triple-time 12/8 waltz of the watch | C minor (12/8) | 154 | 36 | 56.1 s |
| `boss_heart` | Cinderheart — searing, driving, furnace-hot | F# minor | 144 | 32 | 53.3 s |
| `boss_shattered` | The Shattered Soul — chaotic, chromatic, cathartic | D minor | 162 | 36 | 53.3 s |
| `victory` | Ash and Morning — warm resolution (loops cleanly) | D major | 76 | 12 | 37.9 s |

Each track is a real composition with intro, A/B sections, bridge/outro or
breakdown, composed melody lines, counter-melodies, bass movement, arps and
fills — not static pads.

## Sound Effects (`sfx/*.wav`)

16-bit mono PCM WAV, 44.1 kHz, peak −1 dBFS, 0.08–1.6 s (NPC voice blips
0.085–0.12 s, boss intro/death stingers 1.9–2.3 s). 106 files:

- **Player (12):** jump, double_jump, wall_jump, land, dash, parry, parry_success, hurt, death, respawn, heal, ledge_grab
- **Combat (28):** hit_light, hit_heavy, hit_crit, hit_finish, enemy_hurt, enemy_die, enemy_telegraph, boss_hurt, boss_roar, boss_die, explosion, shoot, magic, arrow, fire, ice, lightning, void, chain, shield_block, break, summon, heal_cultist, burrow, teleport, bell, wave, slam
- **Weapon attacks (25):** one distinct sound per weapon (`atk_*`)
- **World / UI (18):** pickup, soul, chest_open, lore, checkpoint, portal, gate, reward, skin, ui_move, ui_confirm, ui_back, purchase, denied, equip, quest, ending, open_map
- **NPC voices (7):** voice_blacksmith, voice_archivist, voice_merchant, voice_bonekeeper, voice_knight, voice_child, voice_flame
- **Boss stingers (16):** `boss_intro_*` and `boss_die_*` for iron_regent, buried_titan, hollow_stag, silent_saint, eternal_warden, flame_devourer, forgotten_king, shattered_soul

See `tools/audio_manifest.json` for the full list with per-file durations and
descriptions.
