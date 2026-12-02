# SoundCraft (`soundcraft-cli`): sound logos, music beds, sound effects, mixing, mastering

**Status:** field-tested (0.20.1) for a sound logo (three review options, the chosen one mastered to
−16 LUFS), a notification sound and a 15-second music soundtrack synced to video. Native file:
`.scraft` (a session; imported audio is copied into an `Audio Files/` folder next to it). Bounces
WAV; for MP3 use FilmCraft (below).

## Entry points

```sh
soundcraft-cli run --cmd 'id={json}' … [--in S.scraft] [--save S.scraft [--in-place]] [--bounce OUT.wav --start 0 --end SECONDS]
soundcraft-cli script FILE --in S.scraft --save S.scraft --bounce OUT.wav     # one `ID JSON` per line
soundcraft-cli info file.wav|S.scraft
soundcraft-cli convert in.wav out.wav [--normalize] [--bit-depth 24] [--sample-rate 48000]
soundcraft-cli commands  ·  soundcraft-cli describe ID  ·  soundcraft-cli plugins
```

Instruments: `subtractive_synth`, `drum_synth`, `sampler`. Effects: EQ (1/7-band), compressor,
expander/gate, de-esser, maximizer, channel strip, room/plate reverb, mod delay, chorus, flanger,
phaser, auto-pan, ring mod, saturator, bit crusher, sub-harmonic, pitch shifter and more.
**Full parameter lists with ranges:** `soundcraft-cli run --cmd 'engine.plugins={}'` (big JSON).

## Working recipe (tested as written)

Pass 1 creates the session and the clip (the clip id comes back in the output); pass 2 sets the
instrument, adds notes, limits the master and bounces:

```sh
soundcraft-cli run \
 --cmd 'session.new={"name":"demo","sample_rate":48000,"bit_depth":24}' \
 --cmd 'track.new={"kind":"master","name":"Master","format":"stereo"}' \
 --cmd 'track.new={"kind":"instrument","name":"pad","instrument":"subtractive_synth","format":"stereo"}' \
 --cmd 'mix.insert={"track":"pad","slot":1,"plugin":"plate_reverb","params":{"mix":30,"decay":3}}' \
 --cmd 'midi.new_clip={"track":"pad","start":"0","length":"4"}' --save s.scraft
#   → prints  midi.new_clip: {"clip":3, …}
soundcraft-cli run --in s.scraft \
 --cmd 'mix.instrument={"track":"pad","plugin":"subtractive_synth","params":{"osc1_wave":0,"cutoff":1800,"amp_attack":300,"amp_release":800}}' \
 --cmd 'midi.note_add={"clip":3,"pitch":62,"start_ticks":0,"length_ticks":5760,"velocity":80}' \
 --cmd 'mix.insert={"track":1,"slot":0,"plugin":"maximizer","params":{"threshold":-8,"ceiling":-1.0,"release":120}}' \
 --bounce s.wav --start 0 --end 4 --save s.scraft --in-place
#   → prints {"lufs": …, "peak_db": …, "true_peak_db": …}
```

- **1920 MIDI ticks = 1 second** in a new session (measured).
- Instrument parameters go through `mix.instrument {track, plugin, params}` (not
  `mix.insert_params`). Address the master bus by track id (`1` when it is created first).
- `--save` cannot overwrite the `--in` session unless you pass `--in-place`.
- The bounce prints loudness stats (`lufs`, `peak_db`, `true_peak_db`): use them.
- drum_synth follows General MIDI: 36 kick, 38 snare, 42 closed hat, 46 open hat, 49 cymbal, 45/47 toms.

## Mastering to a loudness target

Import the mix into a fresh session (`file.import_audio {path, at: 0}`; the result names the new
track id), bounce once to read the LUFS, set `mix.volume {tracks: [id], db: target − lufs}` (but
never above the true-peak limit), bounce again. −16 LUFS integrated and −1 dBTP is a common web and
social target. A piece that ends on a loud hit may be peak-limited to −17 or so; that's fine.
`soundcraft-cli convert in.wav out.wav --normalize` only raises the **peak** to −0.1 dBFS (good for
review files, not loudness).

## Writing music that works (no ears needed to avoid the common failures)

An agent can't listen, so design for known-good structure and measure:

- **Write music, not a drone.** A held low pad with a few bells put 60% of its energy below 300 Hz
  and almost nothing above 1 kHz: on phone and laptop speakers that is a muffled hum. Keep pads
  around middle C (high-pass ~140 Hz), bass an octave higher than you think with a saturator for
  audible harmonics, and some content in 1–8 kHz (plucks, hats, air).
- **Lock picture to music.** Pick a tempo so that one bar equals one story beat (for example
  2.2 s = 4/4 at 109.1 BPM) and change scenes on downbeats. Give the music a chord progression
  that resolves where the piece ends (e.g. vi–IV–I–V–IV–V–I).
- **Tune cues to the chord under them**; avoid alarm-like sounds unless asked.
- **Balance by measurement:** bounce each track on its own (its LUFS is in the bounce stats) and set
  faders from that; check per-band energy and a short-term level curve of the mix
  (`verification.md` has the snippets). Expect a bass that "looks quiet" to dominate the energy.
- Build two or three options with the same picture and let the user listen and choose; say plainly
  that you measured but did not listen.

## MP3 / AAC (via FilmCraft, tested)

```sh
cat > mp3.jsonl <<'EOF'
{"id":"file.newProject","params":{"name":"x"}}
{"id":"file.import","params":{"paths":["/abs/s.wav"]}}
{"id":"file.newSequenceFromClip","params":{"items":[1]}}
{"id":"file.exportMedia","params":{"path":"/abs/s.mp3","format":"mp3"}}
EOF
filmcraft-cli run mp3.jsonl
```

## Gotchas

- Each master build that imports audio copies it into `Audio Files/` again (`name_01.wav`, …):
  delete old copies before rebuilding so the folder holds only what the session uses.
- Unknown instrument or plugin parameter ids are errors (good), but values are clamped silently.
- `soundcraft-cli mcp --help` starts the server instead of printing help.

## Verify

`soundcraft-cli info out.wav` (duration, rate), the bounce's LUFS/true-peak, per-band energy,
onset times against the intended cue times, and a spectrogram if useful
(`ffmpeg -i out.wav -lavfi showspectrumpic=s=1200x400:fscale=log spec.png`; it can show steady
lines that aren't in the audio, so confirm suspicious tones with an FFT peak list).
