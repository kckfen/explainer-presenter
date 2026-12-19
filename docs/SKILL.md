---
name: explainer-presenter
description: Turn any reading material (article, PDF, notes, docs) into a complete explainer or presenter video: script, Piper or Kokoro narration, Yue2 background music, and a Showtime animated render. Use when Choong asks for an explainer video, presenter video, or a video from a document.
---

# Explainer presenter

Pipeline (Choong, 19 Dec 2026): reading material -> scenes script -> narration (Piper or Kokoro) -> optional Yue2 music -> Showtime project -> render -> frame check -> send.

## Steps

1. **Read the material.** Open the file or page with the normal tools (Read, pdf, docx). Keep the source short.
1b. **Organise the source (required before any scene is written):**
   - List the main claims, each with the supporting fact or number exactly as the source states it.
   - Group them into a logical order: problem or context, approach or key idea, evidence or example, takeaway.
   - Give each scene one idea only. Keep bullets within the phone reading rule (no more than 17 characters per second).
   - Flag any number, name or claim not found in the source as `UNSOURCED` and drop it, do not invent it.
   - Save the outline as `<out_dir>/outline.md` so Choong can check it before narration is made.
2. **Write scenes.** Make `scenes.json`: `title`, `subtitle`, and 5 to 9 `scenes`, each with `title`, 2 or 3 `bullets` (short, readable on a phone), `narration` (one spoken paragraph, about 15 words per second of scene length, plain and warm), and `icon` (a name such as files, mail, research, pictures, phone, machines, hermes, or a new name with a file in `~/Autumn/explainer_presenter/icons/<name>.svg`).
3. **Build the audio and project:**
   `~/Autumn/.venv/bin/python ~/Autumn/explainer_presenter/build.py scenes.json <out_dir> [--engine piper|kokoro] [--voice NAME] [--music <track.mp3>] [--title-pad SECONDS] [--icons DIR]`
   Narration engine: `--engine piper` (default, `~/Autumn/tts_test/jenny.onnx`, `--voice` for another .onnx) or `--engine kokoro` (local, af_sarah by default, the same engine as Autumn's own fallback voice in voice.py; Choong preferred it over Piper, 19 Dec 2026, for sounding more natural). `--icons DIR` adds a project-specific icon folder searched before the bundled set (used with step 5). Music is optional: pass a Yue2 track (Autumn's song tool, instrumental, is in `/Volumes/DataDisk/songs/`). The output is `<out_dir>/project/` (Showtime DOM project) and `narration.wav` / `mix.mp3`.
   **Hard rule (Choong, 19 Dec 2026): the video must SAY the source's title and where it is from, not just show it silently on a title card.** build.py enforces this itself: unless `scenes.json` sets `"title_card": false`, it speaks `"{title}. {subtitle}."` (or `scenes.json`'s own `"intro_narration"` string, if you want a more natural-sounding line than the plain title+subtitle) as the very first audio, and sizes the opening title card to that line's real spoken length plus `--title-pad` (default 1.2s). Do not disable `title_card` just to skip a check warning.
4. **Check:** copy `<out_dir>/project` into `~/sandbox/showtime-trial/` and run
   `SHOWTIME_HOME=~/sandbox/showtime-trial/.showtime ~/sandbox/showtime-trial/.showtime/bin/showtime check <name>`. Fix every FAIL. Warnings about dead air or fonts are advisory.
5. **Design the graphics per source (required):** graphics are NOT a fixed icon set. For every scene, ask an Opus subagent to design a bespoke animated SVG graphic that illustrates that scene's actual content from the source material (for example a chart, a diagram, a process, a product, a person, a map, a timeline). Save each as `icons/<project>/<scene>.svg` and point the scene's `icon` at it. Keep the audio timings unchanged. The bundled `icons/` set (files, mail, research, pictures, phone, machines, hermes) is only a set of examples.
6. **Render through bgjob** (it takes several minutes):
   `~/Autumn/.venv/bin/python ~/Autumn/bgjob.py start "Presenter: <title>" "SHOWTIME_HOME=~/sandbox/showtime-trial/.showtime ~/sandbox/showtime-trial/.showtime/bin/showtime render <name> -o <name>.mp4"`
7. **Verify:** ffprobe the MP4 (duration, 1920x1080, AAC) and extract 3 to 4 frames to check the icons and text. Say you have not watched the motion.
8. **Send** to Choong only after he asks. Say the path and what was checked.

## Rules

- Work in sandbox folders. Ask before any paid or outside service.
- Do not claim the sound or motion was checked by eye; say what was checked.
- Keep any credits needed for CC BY music in the video description.
- Explainer templates from the sandbox (`~/sandbox/explainer-video-trial/repo`, `explainer-video` project) can be used for a different look; the Showtime path is the default here.
