# visual-proof

A free skill that lets your coding agent **show** you its work instead of describing it.

When the agent finishes a UI change, it sends a clean screenshot. When you ask for proof that a flow works, it records the real browser, talks you through it, and hands you an mp4.

Works with Claude Code, Codex, and any agent that can read a `SKILL.md` and run Python.

[![Narrated demo: click to watch the mp4 with sound](docs/media/demo-narrated.gif)](https://github.com/AstralFibonacci/visual-proof/releases/download/v1.0.0/demo-narrated.mp4)

*The GIF above has no sound. [Watch the narrated mp4](https://github.com/AstralFibonacci/visual-proof/releases/download/v1.0.0/demo-narrated.mp4) (21 seconds). Made with one command: `scripts/vp record examples/demo-flow.json --voice fish --gif`. Without `--voice fish` you get the same video with your computer's free voice.*

## What it does

**1. Screenshots, without being asked.** After the agent changes a page, it snaps the result so you can see it right in the chat. Desktop or phone size, cropped to the part that matters, cookie banners hidden.

| Desktop | Phone (`--mobile`) |
|---|---|
| <img src="docs/media/shot-desktop.png" width="480"> | <img src="docs/media/shot-mobile.png" width="200"> |

**2. Narrated screen recordings, when you ask.** The agent writes a short flow file (click here, type this, say that), records a real browser running it, and adds a voice that explains each step. Dead air gets cut. The voice always lines up with what is on screen.

**3. Good judgment about when.** The skill tells the agent when a visual helps and when it is noise. No browser opened after a backend edit, no recording nobody asked for, no screenshots of API keys.

## How it works

```mermaid
flowchart LR
    A[Agent finishes a task] --> B{Visual change?}
    B -- no --> C[Short text answer]
    B -- yes, page already running --> D[vp.py shot<br/>PNG in chat]
    B -- user asked for a recording --> E[Agent writes flow.json]
    E --> F[Headless Chromium<br/>records real video]
    E --> G[Each scene's line<br/>turned into speech]
    F --> H[ffmpeg fits each scene<br/>to its voice line]
    G --> H
    H --> I[One mp4 in chat]
```

In plain words:

1. **The browser part.** Playwright opens a hidden Chromium, runs your steps, and records the screen. A red dot shows where each click lands, since headless browsers have no mouse pointer.
2. **The voice part.** Each scene has one line of narration. The script turns it into speech, cuts the silence, and speeds it up a little (1.25x, same pitch).
3. **The sync part.** For every scene, the video is stretched or squeezed to match its voice line. Boring waits play at up to 2x. If the voice is longer than the action, the last frame holds. Then all scenes are joined into one mp4 that plays in QuickTime, browsers, and chat apps.

## Install

**Easiest:** paste this to your agent:

> Install the visual-proof skill from https://github.com/AstralFibonacci/visual-proof and use it whenever you finish UI work.

**By hand:**

```bash
# 1. Put the skill where your agent looks for skills
git clone https://github.com/AstralFibonacci/visual-proof ~/.claude/skills/visual-proof   # Claude Code
git clone https://github.com/AstralFibonacci/visual-proof ~/.codex/skills/visual-proof    # Codex
# Other agents: clone anywhere and point your AGENTS.md / rules file at SKILL.md

# 2. One-time setup: makes a private Python env inside the skill folder with Playwright + Chromium
~/.claude/skills/visual-proof/scripts/setup.sh

# 3. ffmpeg, for recordings
brew install ffmpeg                    # macOS
# sudo apt install ffmpeg espeak-ng   # Linux (espeak-ng is the free voice)
```

Needs Python 3.9 or newer (tested on 3.9 and 3.13). No API keys. You can skip step 2: `scripts/vp` runs it for you the first time.

## Try it

```bash
cd ~/.claude/skills/visual-proof   # or wherever you cloned it

scripts/vp shot examples/demo-app/index.html
scripts/vp shot examples/demo-app/index.html --mobile
scripts/vp record examples/demo-flow.json --gif
```

Each command prints the file path plus a markdown line your agent can drop into the chat. Files land in your temp folder (`<tmp>/visual-proof/`), so they never end up in your git repo. Set `VP_OUT_DIR` or `--out` to change that.

## Commands

### `shot`

```bash
scripts/vp shot <url or .html file> [options]
```

| Option | What it does |
|---|---|
| `--mobile` | 390x844 phone viewport, 3x pixel density |
| `--full` | whole page, not just the first screen |
| `--selector "#pricing"` | crop to one element |
| `--hide ".cookie,#chat"` | hide popups and widgets before the shot |
| `--dark` | ask the page for dark mode |
| `--width`, `--height` | custom viewport |
| `--out path.png` | where to save (default `<tmp>/visual-proof/<name>-<time>.png`) |

### `record`

```bash
scripts/vp record <flow.json> [options]
```

| Option | What it does |
|---|---|
| `--voice auto` | `auto` (free system voice), `openai`, `elevenlabs`, `fish`, `say`, `espeak`, or `none` |
| `--silent` | no narration, for quick receipts |
| `--speed 2` | most the video can be sped up (default 2x) |
| `--tempo 1.25` | voice speed-up, pitch kept (default 1.25x) |
| `--gif` | also write a small GIF preview |
| `--out path.mp4` | where to save |

### Flow file

```json
{
  "name": "Signup flow",
  "url": "http://localhost:3000/signup",
  "viewport": { "width": 1280, "height": 800 },
  "scenes": [
    { "say": "This is the signup page.", "steps": [{ "wait": 500 }] },
    {
      "say": "I fill in an email and submit. The welcome screen loads, so signup works.",
      "steps": [
        { "type": ["#email", "test@example.com"] },
        { "click": "button[type=submit]" },
        { "wait": 1000 }
      ]
    }
  ]
}
```

Steps you can use: `goto`, `click`, `type` [selector, text], `press` [selector, key], `hover`, `scroll` (pixels), `wait` (ms). Each scene can set `hold` in ms (default 700). If a step fails, the tool says which scene and selector. Add `:visible` when a page has hidden copies of an element. A full example lives in [`examples/demo-flow.json`](examples/demo-flow.json).

## Voices

The free voices work out of the box. Paid ones sound more human, but they only run when you name them (`--voice openai`, or `VP_VOICE=openai`), so a stray API key in your shell never costs you money. If a paid voice fails, the tool falls back to the free one instead of crashing.

| Voice | Set these env vars | Cost |
|---|---|---|
| OpenAI | `OPENAI_API_KEY`, optional `VP_OPENAI_VOICE` | paid |
| ElevenLabs | `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` | paid |
| Fish Audio | `FISH_AUDIO_API_KEY`, `FISH_AUDIO_VOICE_ID` | paid |
| macOS `say` | none, optional `VP_SAY_VOICE` | free |
| espeak-ng (Linux) | none | free |

The demo video above used a public Fish Audio library voice. Tested: Fish, macOS `say`, silent, and the fallback from a bad key. OpenAI, ElevenLabs, and espeak-ng follow their documented APIs but were not run for this release. Always pin one voice ID: some providers choose a new random voice on every request otherwise, so each scene would sound like a different person.

## Files

```
SKILL.md                 rules your agent reads: when to screenshot, when to record, when to narrate
scripts/vp               launcher: uses the skill's own Python env, sets it up on first run
scripts/vp.py            the tool (screenshots + narrated recordings)
scripts/setup.sh         one-time setup
examples/demo-app/       a tiny sample app to try it on
examples/demo-flow.json  the flow that made the demo video
docs/media/              the images and video in this README
```

## License

MIT
