---
name: visual-proof
description: Show, don't tell. Attach a fast screenshot or an opt-in narrated screen recording when finishing UI, browser, landing page, dashboard, or web app work, so the user can see how it looks or confirm a live action worked. Use when the user says "show me", "how does it look", "screenshot", "proof", "record it", or when one image beats a paragraph.
---

# Visual Proof

Give the user fast visual certainty: "how does it look?" and "did it actually work?", without slowing down quick answers.

All commands below run `<skill-dir>/scripts/vp`, a launcher inside this skill's folder. The first run sets up its own Python env with Playwright and Chromium (about a minute). Recordings also need `ffmpeg` on PATH.

## Core rules

1. **Speed cap.** Never spend minutes booting a dev server or logging into a fresh browser for a screenshot nobody asked for. If a capture needs more than about 15 seconds of setup, skip it and offer it in one line.
2. **Code-only work stays code-only.** After backend, script, or refactor edits where no browser was open, do not open one unasked.
3. **Screenshots: proactive when cheap. Recordings: only when asked.** Take a screenshot on your own when the page is already running and it saves the user a follow-up. Record video only when the user asks for a recording or video proof.
4. **Never capture secrets.** Skip or hide anything showing API keys, passwords, tokens, or card numbers.

## When to do what

### Screenshot without being asked (if fast)
- You just changed a page that is already running locally or live: layout fix, price change, new section, dashboard numbers.
- The deliverable is visual: a new page, a component, a chart.
- The page is mostly seen on phones: take a `--mobile` shot (390x844) next to or instead of desktop.
- One shot is the default. Two max, for desktop plus mobile or before plus after.

### Ask first, then do it right away when asked
- **Screen recordings.** Best for multi-step behavior a still frame cannot prove: a checkout flow, a form that submits and confirms, state that changes as you click. Finish with a screenshot and offer: `Want a quick screen recording of the flow?`
- **Cold starts.** If a screenshot needs a dev server started or a login, offer instead of doing it.

### Skip visuals
- Pure text, research, copy drafts, SQL, API lookups, refactors, CLI output. A short answer or table is faster to read.

## Commands

### Screenshot
```bash
scripts/vp shot https://example.com                 # desktop 1280x800, retina
scripts/vp shot ./index.html --mobile               # phone viewport
scripts/vp shot http://localhost:3000 --selector "#pricing"   # crop to one element
scripts/vp shot http://localhost:3000 --full --hide ".cookie-banner,#chat-widget"
```
Prints the PNG path and a ready markdown line: `![Screenshot](/abs/path.png)`.

### Narrated screen recording
Write a small flow file, one scene per thing you want to say:
```json
{
  "name": "Checkout walkthrough",
  "url": "http://localhost:3000",
  "viewport": { "width": 1280, "height": 800 },
  "scenes": [
    { "say": "Here is the cart with two items.", "steps": [{ "wait": 500 }] },
    { "say": "I apply the code and the total drops by ten dollars.",
      "steps": [{ "type": ["#code", "SAVE10"] }, { "click": "#apply" }] }
  ]
}
```
Steps: `goto`, `click`, `type` [selector, text], `press` [selector, key], `hover`, `scroll` (pixels), `wait` (ms). A scene can set `hold` (ms, default 700).

```bash
scripts/vp record flow.json            # narrated if any voice is available
scripts/vp record flow.json --silent   # receipt-style, no voice
scripts/vp record flow.json --gif      # also write a GIF preview
```

What the recorder does:
- Drives a headless Chromium with a visible click cursor and records real video. No stitched screenshots.
- Speaks each scene's `say` line, trims silence, and speeds speech up 1.25x with pitch kept.
- Fits each scene's video to its narration: speeds dead air up to 2x, holds the last frame if the voice runs longer. Audio never drifts from the screen.
- Exports an mp4 (H.264, yuv420p, AAC, faststart) that plays in QuickTime, browsers, and chat apps.

### Voices
`--voice auto` (the default) uses the free system voice. Paid voices run only when named with `--voice <name>` or `VP_VOICE=<name>`, so never pick one unless the user asked for it. A failed paid voice falls back to the free one.

| Provider | Needs | Cost |
|---|---|---|
| OpenAI | `OPENAI_API_KEY` (optional `VP_OPENAI_VOICE`) | paid |
| ElevenLabs | `ELEVENLABS_API_KEY` + `ELEVENLABS_VOICE_ID` | paid |
| Fish Audio | `FISH_AUDIO_API_KEY` + `FISH_AUDIO_VOICE_ID` | paid |
| macOS `say` | nothing (optional `VP_SAY_VOICE`) | free |
| espeak-ng | `apt install espeak-ng` | free |
| none | silent mp4 | free |

Keep one fixed voice ID per video. Some providers pick a random voice on every call when no ID is sent, which makes each scene sound like a different person.

## Narrate or stay silent?

Judge by the job. Don't wait to be asked.
- **Narrate** walkthroughs: a multi-step build, "here is what I did and why it works", anything the user might replay or show to a client or teammate. Say what happened, why it matters, and what it proves, including any honest gaps.
- **Stay silent** for receipts: one action confirmed, a simple state change, a quick "did it work" check. Add 2 or 3 bullets in chat instead.
- If the user asks for or against narration, follow that.
- Keep lines short. One or two sentences per scene. People hate slow narration.

## Delivery

- Lead with 1 or 2 lines on what changed or what the visual proves, then the visual. No filler.
- If your chat client renders local files, embed with markdown: `![What this proves](/abs/path.png)`. Otherwise give the path.
- Capture the real UI only. Never paste text strips, console dumps, or "proof it ran" captions onto images.
- Close cookie banners and popups (`--hide`), clear focus rings, and crop to the proof area (`--selector`) instead of sending a blurry full page.
- Files go to `<tmp>/visual-proof/<slug>-<HHMMSS>.<ext>` (or `VP_OUT_DIR`) with a fresh timestamp, so you never send a stale capture and never commit one by accident. Delete draft videos once the user has seen them unless they want to keep them.
