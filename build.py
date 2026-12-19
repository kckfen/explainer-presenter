"""Explainer presenter pipeline: scenes JSON -> narration (Piper or Kokoro) -> optional music bed -> Showtime project.

usage: python build.py scenes.json OUT_DIR [--engine piper|kokoro] [--music path/to/track.mp3] [--voice NAME]
scenes.json: {"title": "...", "subtitle": "...", "scenes": [{"title": "...", "bullets": ["..."], "narration": "...", "icon": "files"}]}
Rule (Choong, 19 Dec 2026): the video must say the source's title and where it is from, not just show it on
screen. Unless scenes.json sets "title_card": false, the opening title card is backed by a spoken intro -
by default '{title}. {subtitle}.', or scenes.json's own "intro_narration" string if given - sized to that
line's real spoken length (--title-pad adds a short hold after it finishes).
Writes OUT_DIR/project/ (a Showtime DOM project) and OUT_DIR/narration.mp3, OUT_DIR/mix.mp3.
Render with: showtime render OUT_DIR/project -o final.mp4 (run through bgjob.py; it is long).
"""
import argparse, json, pathlib, re, subprocess, html

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

def normalize_speech(text):
    """Dates with slashes get read literally ("oh two slash twenty twenty four") by both
    Piper and Kokoro. Spell them out as words before they reach the TTS engine."""
    def ddmmyyyy(m):
        dd, mm, yyyy = int(m.group(1)), int(m.group(2)), m.group(3)
        return f"{dd} {MONTHS[mm - 1]} {yyyy}" if 1 <= mm <= 12 else m.group(0)
    text = re.sub(r"\b(\d{1,2})/(0?[1-9]|1[0-2])/(\d{4})\b", ddmmyyyy, text)
    def mmyyyy(m):
        mm, yyyy = int(m.group(1)), m.group(2)
        return f"{MONTHS[mm - 1]} {yyyy}" if 1 <= mm <= 12 else m.group(0)
    text = re.sub(r"\b(0?[1-9]|1[0-2])/(\d{4})\b", mmyyyy, text)
    return text

PIPER = pathlib.Path.home() / "Autumn/.venv/bin/piper"
DEFAULT_VOICE = pathlib.Path.home() / "Autumn/tts_test/jenny.onnx"
KOKORO_DIR = pathlib.Path.home() / "Autumn/tts_test"
ICON_DIR = pathlib.Path(__file__).parent / "icons"
GOLD, CREAM, TEAL, ORANGE, NAVY = "#ffc45c", "#faf4e6", "#50c8be", "#ff7848", "#0c1628"
_kokoro_model = None

def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                capture_output=True, text=True).stdout)

def speak_piper(text, out, voice):
    subprocess.run([str(PIPER), "-m", str(voice), "-f", str(out)], input=text.encode("utf-8"), check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def speak_kokoro(text, out, voice="af_sarah", speed=1.0):
    # Same engine Autumn's own voice fallback uses (voice.py); runs locally, no network.
    global _kokoro_model
    import numpy as np
    if _kokoro_model is None:
        from kokoro_onnx import Kokoro
        _kokoro_model = Kokoro(str(KOKORO_DIR / "kokoro.onnx"), str(KOKORO_DIR / "voices.bin"))
    samples, rate = _kokoro_model.create(text, voice=voice, speed=speed, lang="en-us")
    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(rate), "-ac", "1",
                    "-i", "pipe:0", "-ar", "22050", str(out)], input=pcm, check=True)

def speak(text, out, voice, engine="piper"):
    text = normalize_speech(text)
    if engine == "kokoro":
        speak_kokoro(text, out, voice=voice or "af_sarah")
    else:
        speak_piper(text, out, voice)

def icon_svg(name, extra_dirs=()):
    for d in (*extra_dirs, ICON_DIR):
        f = pathlib.Path(d) / f"{name}.svg"
        if f.exists():
            return f.read_text(encoding="utf-8")
    # generic placeholder: a rounded gold badge with the first letter
    return (f'<svg viewBox="0 0 200 200" class="ico"><circle cx="100" cy="100" r="88" fill="{TEAL}"/>'
            f'<text x="100" y="128" text-anchor="middle" font-size="90" font-family="Arial" font-weight="900" fill="{NAVY}">'
            f'{html.escape((name or "?")[:1].upper())}</text></svg>')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scenes"); ap.add_argument("out")
    ap.add_argument("--music"); ap.add_argument("--voice", default=None)
    ap.add_argument("--engine", choices=["piper", "kokoro"], default="piper", help="narration voice engine")
    ap.add_argument("--gap", type=float, default=0.6)
    ap.add_argument("--icons", action="append", default=[], help="extra icon directory to search before the bundled set (repeatable)")
    ap.add_argument("--title-pad", type=float, default=1.2, help="seconds the title card holds after the spoken intro ends, before scene 1 starts")
    a = ap.parse_args()
    if a.voice is None:
        a.voice = "af_sarah" if a.engine == "kokoro" else str(DEFAULT_VOICE)
    spec = json.loads(pathlib.Path(a.scenes).read_text(encoding="utf-8"))
    out = pathlib.Path(a.out); (out / "audio").mkdir(parents=True, exist_ok=True)
    proj = out / "project"; (proj / "audio").mkdir(parents=True, exist_ok=True)
    use_title_card = spec.get("title_card", True)

    # 1. spoken intro (rule: the video must say the title and where it's from), then narration
    #    per scene, joined with short pauses; record each scene's start and end
    parts, t, timing, title_dur = [], 0.0, [], 0.0
    if use_title_card:
        intro_text = spec.get("intro_narration") or f'{spec["title"]}. {spec.get("subtitle", "")}.'.strip()
        intro_wav = out / "audio" / "intro.wav"
        speak(intro_text, intro_wav, a.voice, engine=a.engine)
        title_dur = dur(intro_wav) + a.title_pad
        pad = out / "audio" / "intro_pad.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono", "-t", f"{a.title_pad}", str(pad)], check=True)
        parts += [intro_wav, pad]
        t = title_dur
    for i, sc in enumerate(spec["scenes"]):
        wav = out / "audio" / f"scene_{i:02d}.wav"
        speak(sc["narration"], wav, a.voice, engine=a.engine)
        L = dur(wav)
        timing.append((t, t + L + a.gap))
        parts.append(wav)
        silence = out / "audio" / f"gap_{i:02d}.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono", "-t", f"{a.gap}", str(silence)], check=True)
        parts.append(silence)
        t += L + a.gap
    total = t + 1.5
    (out / "audio" / "list.txt").write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(out / "audio" / "list.txt"),
                    "-ar", "44100", str(out / "narration.wav")], check=True)
    # 2. optional music bed, ducked and faded under the narration
    if a.music:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(out / "narration.wav"), "-stream_loop", "-1", "-i", a.music,
                        "-filter_complex", f"[1:a]atrim=0:{total:.2f},afade=t=in:d=2,afade=t=out:st={max(0,total-3):.2f}:d=3,volume=0.14[bg];"
                        f"[0:a][bg]amix=inputs=2:duration=first:dropout_transition=0,loudnorm=I=-16:TP=-1.5:LRA=7[out]",
                        "-map", "[out]", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "192k", str(out / "mix.mp3")], check=True)
        mix_src = out / "mix.mp3"
    else:
        mix_src = out / "narration.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(mix_src), "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "192k",
                    str(proj / "audio" / "mix.mp3")], check=True)
    (proj / "audio" / "mix.json").write_text(json.dumps({"tracks": [{"id": "vo", "kind": "voice", "file": "audio/mix.mp3", "start": 0, "gain_db": 0}],
                                                         "master": {"lufs": -14, "true_peak": -1}}), encoding="utf-8")

    # 3. Showtime DOM project: optional title card, then one scene per section, timed to its narration
    sections = []
    if use_title_card:
        sections.append(f'''<section class="scene titlecard" data-start="0" data-dur="{title_dur:.3f}" data-design-dur="{title_dur:.3f}" style="--dur:{title_dur:.3f}s">
  <div class="bg"></div><div class="grid"></div>
  <div class="hero-title" style="animation: reveal .8s .2s ease-out both">{html.escape(spec["title"])}</div>
  <div class="rule hero-rule" style="animation: reveal .6s .7s ease-out both"></div>
  <div class="hero-sub" style="animation: reveal .7s 1.0s ease-out both">{html.escape(spec.get("subtitle", ""))}</div>
</section>''')
    for i, (sc, (t0, t1)) in enumerate(zip(spec["scenes"], timing)):
        bullets = "".join(f'<div style="animation: reveal .7s {0.4 + k*1.8:.1f}s ease-out both">{html.escape(b)}</div>'
                          for k, b in enumerate(sc.get("bullets", [])))
        sections.append(f'''<section class="scene" data-start="{t0:.3f}" data-dur="{t1-t0:.3f}" data-design-dur="{t1-t0:.3f}" style="--dur:{t1-t0:.3f}s">
  <div class="bg"></div><div class="grid"></div>
  <div class="title">{html.escape(sc["title"])}</div><div class="rule"></div>
  <div class="bullets">{bullets}</div>
  <div class="card" style="animation: float 4s ease-in-out infinite both">{icon_svg(sc.get("icon", ""), a.icons)}</div>
</section>''')
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(spec["title"])}</title>
<script src="/_st/stage.js"></script><link rel="stylesheet" href="/_st/themes/bold.css"><script type="module" src="/_st/components/index.js"></script>
<style>
.stage{{font-feature-settings:'ss01','cv11'}} .scene{{background:{NAVY};color:{CREAM};overflow:hidden}}
.bg{{position:absolute;inset:0;background:radial-gradient(60% 70% at 85% 15%,rgba(255,120,72,.35),transparent 70%),radial-gradient(55% 65% at 10% 90%,rgba(80,200,190,.30),transparent 70%),linear-gradient(160deg,#0e1a33,#2e4668)}}
.grid{{position:absolute;inset:0;opacity:.15;background-image:linear-gradient(to right,#fff 1px,transparent 1px),linear-gradient(to bottom,#fff 1px,transparent 1px);background-size:96px 96px}}
.title{{position:absolute;left:7cqw;top:9cqh;font:900 8.4cqh/1 'Arial Black',Arial,sans-serif;color:{GOLD}}}
.rule{{position:absolute;left:7cqw;top:22cqh;width:14cqw;height:.6cqh;background:{ORANGE}}}
.bullets{{position:absolute;left:7cqw;top:30cqh;font:700 4.6cqh/1.3 Arial,sans-serif}}
.bullets div{{margin-bottom:3.2cqh;opacity:0}} .bullets div::before{{content:'';display:inline-block;width:1.6cqh;height:1.6cqh;border-radius:50%;background:{TEAL};margin-right:2.4cqh;vertical-align:middle}}
.card{{position:absolute;right:8cqw;top:26cqh;width:30cqw;height:30cqw;display:grid;place-items:center}} .ico{{width:78%;height:78%;overflow:visible}}
.titlecard{{display:grid;place-items:center;text-align:center}}
.hero-title{{font:900 7.2cqh/1.15 'Arial Black',Arial,sans-serif;color:{GOLD};max-width:80cqw;opacity:0}}
.hero-rule{{position:static;width:18cqw;height:.7cqh;margin:3cqh auto;background:{ORANGE};opacity:0}}
.hero-sub{{font:700 3.4cqh/1.4 Arial,sans-serif;color:{CREAM};max-width:70cqw;opacity:0}}
@keyframes float{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-2.5cqh)}}}} @keyframes reveal{{from{{opacity:0;transform:translateX(-3cqw)}}to{{opacity:1;transform:none}}}}
</style></head><body><div class="stage">
{chr(10).join(sections)}
</div></body></html>'''
    (proj / "index.html").write_text(page, encoding="utf-8")
    (proj / "showtime.json").write_text(json.dumps({"title": spec["title"], "width": 1920, "height": 1080, "fps": 30,
        "duration": round(total, 3), "background": NAVY, "poster": 2.0, "audio": "audio/mix.json",
        "subtitle": spec.get("subtitle", ""), "startTitle": False, "template": "dom", "look": "nocturne"}, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "project": str(proj), "duration": round(total, 2), "scenes": len(sections)}))

if __name__ == "__main__":
    main()
