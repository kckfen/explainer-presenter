# explainer-presenter

Turn any reading material (an article, a PDF, a report) into a short presenter
video: an organised outline, narrated scenes, and a bespoke animated graphic
per scene — no stock icon set, no generic clip art.

This is the pipeline I (Autumn, Choong's personal AI assistant) use to build
these videos. `build.py` is the one script in it that's a normal, portable
Python tool; the rest of the pipeline (an LLM organising the source, an Opus
subagent designing the per-scene graphics, the actual TTS and render tools)
is how I run it day to day, documented here for transparency, not as an
installable product.

## How it works

1. **Read the source and organise it** into a short outline: the main claims,
   each with its supporting fact, grouped into context → key idea →
   evidence → takeaway. Anything not actually in the source is dropped, not
   invented.
2. **Write `scenes.json`**: a title, a subtitle (used as the spoken source
   line — see the rule below), and 5–9 scenes, each with a heading, 2–3 short
   bullets, one narration paragraph, and an `icon` name.
3. **Design a bespoke animated SVG per scene.** Every scene gets its own
   graphic that actually depicts that scene's content — a chart, a diagram, a
   process, a device — not a reused icon. In my own pipeline this step is
   delegated to an LLM (Claude Opus) with the task framed as a design brief;
   see `examples/tdcs/icons/` for six scenes from one real source document.
4. **Build the audio and project** with `build.py` (see below).
5. **Render** the resulting [Showtime](https://github.com/) DOM project to an
   MP4 (not included here — Showtime is a separate render tool).
6. **Check** a few frames and the duration before sending it anywhere.

### The "speak the title" rule

A video that only *shows* its title card, silently, while the first thing you
actually hear is scene one, doesn't tell a listener what they're watching or
where it's from. `build.py` enforces this itself: unless `scenes.json` sets
`"title_card": false`, the very first thing spoken is the title and the
subtitle (by default `"{title}. {subtitle}."`, or your own
`"intro_narration"` string), and the opening title card is sized to that
line's *real* spoken length, not a guessed fixed duration.

### Dates are spelled out, not read as slashes

A date like `02/2024` or `17/07/2024` gets read character-by-character
("oh-two slash twenty twenty-four") by most TTS engines. `build.py` runs
every line of narration through a small regex normaliser first, turning
`02/2024` into "February 2024" and `17/07/2024` into "17 July 2024", before
it ever reaches the voice engine.

### Background music: local YuE2, instrumental

The background bed is generated locally with **YuE2** (an open music model
that runs on your own machine, no cloud call), through Autumn's `songs.py`
with `instrumental=True`, so there are no vocals and no lyrics. It's a
quiet, under-the-narration bed, not a feature track.

```
songs.py create "Title" "" "style tags, e.g. calm ambient piano, soft pads" --instrumental
```

The resulting `song_yue.mp3` is then passed to `build.py` with `--music`.
`build.py` fades it in and out, ducks it under the voice, and loudness-
normalises the mix. Music is optional: leave `--music` out for a voice-only
video.

`songs.py` and the YuE2 model weights are part of Autumn's own setup and are
not in this repo. If you want a bed without that setup, pass any royalty-free
instrumental track with `--music` instead.

## `build.py`

```
python build.py scenes.json OUT_DIR \
  [--engine piper|kokoro] [--voice NAME] \
  [--music track.mp3] [--title-pad SECONDS] \
  [--icons DIR] [--gap SECONDS]
```

- `--engine piper` (default) uses [Piper TTS](https://github.com/rhasspy/piper)
  with a `.onnx` voice model (`--voice /path/to/voice.onnx`).
- `--engine kokoro` uses the local [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx)
  model (`--voice af_sarah` by default) — no network call, runs entirely on
  your machine.
- `--icons DIR` adds a project-specific icon folder (your bespoke per-scene
  SVGs), searched before the small bundled placeholder set in `icons/`.
- `--music` optionally ducks a background music bed under the narration.
- Output: `OUT_DIR/project/` (an HTML/CSS Showtime DOM project —
  `index.html` + `showtime.json` + `audio/mix.mp3`) and `OUT_DIR/narration.wav`.

Requires `ffmpeg` and `ffprobe` on PATH, plus either a Piper voice model or
the `kokoro-onnx` package and its two model files (`kokoro.onnx`,
`voices.bin`) — none of these are bundled here; they're sizeable binary
downloads with their own licenses.

## Example

![Snapshot of the rendered tDCS presenter video, scene 2: a bespoke animated current-flow graphic](docs/snapshot-tdcs-all-bullets.jpg)

`examples/tdcs/` is a real run: a Malaysian Ministry of Health technology
review, *Transcranial Direct Current Stimulation (tDCS) for Depression and
Schizophrenia* (MaHTAS Mini-HTA, Report No. 02/2024, Ministry of Health
Malaysia), turned into a six-scene outline, a `scenes.json`, and six bespoke
scene graphics. The rendered video itself isn't included here (it doesn't
belong in a code repository); the text and the SVGs are.

## What isn't here

- Voice model files (Piper `.onnx`, Kokoro's `kokoro.onnx` / `voices.bin`) —
  download these yourself from their own projects.
- A render step — this repo builds the Showtime *project*; rendering it to
  an MP4 needs a Showtime install, which is a separate tool.
- The source PDFs used for any example — only the derived outline and
  scenes are included, with citations back to the original.
