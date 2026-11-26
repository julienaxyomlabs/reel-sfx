# Changelog

## 0.2.0

- Rebuilt as physical models, so they read as the thing they're named after:
  - `pop.short`: a cavity snapping open, with its pitch rising as it collapses. Before, it read as a kick drum.
  - `click.ui`: a switch tick on a short plastic ring, then the switch's second tick 9 ms later. Before, it read
    as a wood block.
  - `impact.sub`: a noise-driven low body, a mid crunch and a computed hall, with no pitch sweep. Before, it read
    as a kick drum.
  - `bell.ding`: a small desk bell, with inharmonic shell modes in slowly beating pairs. It's brighter and shorter,
    so it sits under speech.
- New sounds:
  - `tape.stop`: a bright tone whose playback speed falls to zero over 0.9 s, for punchlines;
  - `crickets.night`: a 4 s bed for an awkward silence or under an end card.
- Suggested gains raised for short sounds, which sat 20-26 dB under a -16 LUFS voice:
  - `click.ui` -18 → -6, `pop.short` -16 → -10, `tick.clock` -20 → -7, `tock.wood` -16 → -8;
  - `blip.tone` -18 → -13, `bloop.up` -17 → -13; new `tape.stop` -16 and `crickets.night` -11.
- `synth`: `highpass`, `modes` (damped modes) and `room` (a computed, never recorded, impulse response).
- Provenance: the new recipes were checked only against plain-text descriptions with an audio-text model, never
  against reference audio. See docs/PROVENANCE.md.

## 0.1.0 (first release)

- 19 original procedural sounds (CC0), 48 kHz / 24-bit stereo:
  - whoosh: soft, air, swipe
  - riser: noise, tonal, reverse swell
  - impact: sub, boom, sub drop, heartbeat
  - pop: short pop, blip, bloop
  - click: UI click, clock tick, wooden tock
  - bell ding, 1 kHz censor bleep, pulsing sub drone
- Python API:
  - `list_sounds`, `info`, `path`, `load`, `anchor`;
  - `render` (seeded variations and parameters);
  - `place` (anchor- and frame-accurate cue placement), `duck`, `mix`;
  - `read_wav` / `write_wav` (standard library).
- CLI `reel-sfx`: `list`, `info`, `path`, `export`, `render`, `place`.
- Tests:
  - format, levels, clipping, DC, mono-compatibility;
  - metadata, licence and provenance, SHA-256;
  - bit-reproducibility of every WAV from its recipe;
  - API and CLI.
- CI on Linux, macOS and Windows (Python 3.10 / 3.13, plus 3.9 on macOS), plus a wheel-content check.
