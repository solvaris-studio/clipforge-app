# Roadmap

What we'd like ClipForge to do next, by area. Nothing here is a promise or has a date; plans change with what people need. Shipped changes are listed in [CHANGELOG.md](CHANGELOG.md).

## Where we are: 2.0.1

ClipForge 2.0.1 is the current release (2026-11-17). It added the Recording screen (screen, PC games and consoles through a capture card, a replay buffer, OBS control), importing clips from other recorders, long recording to Shorts with zoom, slow motion and face tracking, and public CI. Everything shipped is in [CHANGELOG.md](CHANGELOG.md).

## Next: 2.5

One large release. The work goes into `main` step by step and reaches everyone when 2.5.0 is tagged.

### Easier to use

- A home screen: what do you want to make, the last project, what is running and what is waiting for you.
- A shorter menu, grouped by what you do, and a short setup on the first start.
- A tidier studio, Recording screen and data videos editor, with one consistent look.
- Undo for deleting, moving and resetting.
- More languages, translated with AI and open to corrections: Spanish, Brazilian Portuguese, German, Russian and Arabic.

### Studio

- A vertical crop that follows the action (scene-aware reframe).
- Blurring faces, usernames and chat on screen, with a check before you export.
- Keyword highlighting in captions, and automatic chapters.
- Choosing the moments of a long recording before the Shorts are made.

### Data videos

- A rotating treemap, and bubbles on a map.
- A narration draft for each event.
- Comparing two versions of the same data.
- Preset date ranges, and a filter by category.

### Performance

- 10-bit decoding on the GPU, and color correction on the GPU if it proves faster.
- FFmpeg 9.1.

### Recording and publishing

- Marking a moment with a hotkey while recording.
- A check before recording: disk space, devices, sound and encoder.
- One publishing form for every platform, and moving previews in the gallery.

### Security and reliability

- Browser protection headers, and the YouTube and TikTok sign-ins stored encrypted.
- Automatic backup of settings without the Discord bot, with a restore screen.
- A problem report you can save and attach to an issue. It never leaves your PC by itself.
- Fixes for the remaining findings of the 2.0 review.

## Later

- Uploading to TikTok and Instagram through their APIs (today ClipForge prepares an upload package for them).
- Testing on more hardware: other capture cards and AMD graphics cards.

## Distribution

- Installing with winget: the package is submitted and waiting for review (Scoop works already, see the README).
- Signing `ClipForge.exe` (see the [code signing policy](docs/code_signing_policy.md)).
- Done: public CI, CodeQL code scanning, releases built and attested by CI from a tag, and a documentation site.

## Get involved

- Ideas and votes: [Discussions → Ideas](https://github.com/solvaris-studio/clipforge-app/discussions/categories/ideas).
- Want to help? Look for issues labeled [good first issue](https://github.com/solvaris-studio/clipforge-app/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22), and see [CONTRIBUTING.md](CONTRIBUTING.md) to get started.
