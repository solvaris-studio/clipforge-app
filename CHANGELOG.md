# Changelog

What changed in each ClipForge release, by topic. Dates are release dates (YYYY-MM-DD).

## 2.5.1 - 2026-12-30

A small release that fixes the first start of 2.5.0. Settings, projects and styles stay as they are.

### Starting

- The first start is faster. The compiled files in the 2.5.0 zip were rejected on computers outside the UTC time zone,
  so everything was compiled again on the first start.
- `ClipForge.exe` shows a small "ClipForge is starting" message until the browser opens. Before, nothing appeared for up
  to a minute and it looked as if the click did nothing.
- A second click during the start waits for the first one, and does not start a second server on the same data.

### Fixes

- The first page after an update from an older version no longer shows an error while the database is upgraded.
- Changing the order of the clips while the file list is still loading is no longer undone when the list arrives.
- "Reset all" of a data video no longer fails when one of its files is being read at that moment.

### README

- The README is available in every language of the app: English, Hebrew, Spanish, Brazilian Portuguese, German, Russian
  and Arabic, in `docs/readme`. The last five were translated with AI, and corrections are welcome.

### Under the hood

- Updated libraries, including google-genai 3 and cryptography 51. Running from source needs Python 3.12 or newer; the
  download brings its own Python.

## 2.5.0 - 2026-12-29

A large release: a new home screen and a tidier interface in seven languages, a crop that follows the action, privacy
blur, two new kinds of data video, and a round of work on security and reliability. Settings, projects and styles from
2.0.1 open as they are.

### Easier to use

![The home screen: what would you like to do, the latest projects, what is running and what is waiting](docs/images/home.png)

- A home screen: what would you like to make, your latest projects with pictures, what is running now, and what is
  waiting for you.
- The side menu shows names next to the icons, in groups: create, library, automation. Gallery and approvals share one
  entry, with the number of clips that wait.
- On the first start, three short questions (language, folder, where the videos go) and you are in the studio.
- Undo: deleting a style, a project, a brand kit, a marker or a data video, and resetting settings, shows a message with
  **Restore**.
- Five more languages: Spanish, Brazilian Portuguese, German, Russian and Arabic, next to English and Hebrew. They were
  translated with AI and have not been checked by native speakers, so corrections are welcome (see
  [Translating ClipForge](docs/translating.md)).
- The page is smaller and opens faster, and text and colors are consistent on every screen.

### Studio

![The studio: whole file names, the live player, the timeline and the setting areas](docs/images/studio.png)

- File rows show the whole name with its length and size, every setting has one help button in a fixed place, and the
  player and the timeline stay in view.
- **Follow the action.** The vertical crop can move with the action through the clip and starts over at every cut. You can
  look at the path and fix it by hand. It works in the studio, in the Shorts publisher and in long recordings.
- **Privacy blur.** Hides faces (found on your PC) and areas you mark, such as a chat window or player names. Areas can be
  saved as a set and used again. Detection can miss, so ClipForge shows what will be hidden and asks you to check it.
  A clip whose blur cannot be made is not exported.
- Two new caption styles: the spoken word in color, and short groups that pop in. You can highlight words in every style,
  and the transcript editor plays, splits, joins, replaces and shifts lines.
- Suggested chapters, from pauses, scene cuts and strong moments. You edit them before the export.
- A Shorts screen for long recordings: choose the recording, see its waveform with the strong moments marked, play and trim
  each one, and export only the ones you want.

### Recording and publishing

![The Recording screen: screens by picture, devices with a level meter, hotkeys and the latest clip](docs/images/recording.png)

- Choose the screen by its picture, set a hotkey by pressing it, and see the microphone's level.
- Mark a moment with a hotkey while you record. It becomes a suggested chapter and a suggested Short.
- A check before you record: disk space, devices, sound and the encoder, and what to do when something is wrong.
- The game's sound follows the playback device when you switch it (for example to a headset) in the middle of a recording.
- One publishing form: title, description, tags and thumbnail, with a counter for every platform. It is used for YouTube,
  Discord and the upload packages.
- Outputs shows your videos as pictures, with filters by tool, and the chosen video opens in a panel next to them. Shorts
  made from a long recording are listed there too.
- Hovering a clip in the gallery plays three moments from it.

### Data videos

- The editor is split into three parts, Edit, Outputs and Publishing, with the list of episodes next to each of them.
- Two new charts: a treemap, whose tiles grow and shrink without jumping around, and bubbles on a map.
- Before you render again, see what changed in the data: what was added, removed and changed.
- Ready time ranges (the last year, five years, ten years and more), and a filter by category.
- A narration draft for every event, written on your PC, or with Gemini when you ask for it.

### Speed and picture quality

- 10-bit and HDR videos are decoded and scaled on an NVIDIA card instead of the CPU.
- FFmpeg 9.1.
- A recording of several hours opens in the studio without filling the memory: the waveform is read piece by piece.
- A gallery with hundreds of clips opens with one request and loads only the pictures you can see.
- Fixed: Shorts from an HDR recording came out washed out.
- Fixed: a logo added on the graphics card could leave a thin green strip at the bottom of the picture.

### Security and reliability

- The YouTube sign-in and the TikTok cookies are stored encrypted for your Windows user, and the diagnostics screen
  offers to move your keys from `.env` to Windows Credential Manager.
- The page cannot load anything from outside ClipForge or be shown inside another site, the server answers only to
  names it knows, and data from a link cannot reach your PC or your home network.
- A daily backup of settings, projects and history, also without the Discord bot, with a screen to restore from it. It
  warns when the backup is on the same drive as the data.
- A damaged database is repaired from the last backup when ClipForge starts. The damaged file is kept, and a notification
  says what was done.
- Closing ClipForge in the middle of an export also stops its FFmpeg, however it was closed.
- A problem report you can read, edit and save, to attach to an issue. It never leaves your PC by itself.

### Fixes

- Automatic captions work again. In 2.0.1 they always failed, because of an incompatible audio library.
- A folder with `[` or `]` in its name is no longer treated as empty.
- Captions, an intro or a boomerang no longer push a video past the size limit chosen for Discord.
- YouTube descriptions fit the limit without cutting a chapter, and the time you schedule is sent with its time zone.
- A clip is never posted twice to Discord, and a clip that could not be moved is no longer reported as approved.
- A recording whose FFmpeg stopped is saved as an MP4, and the reason is shown.
- WebM clips from a PlayStation 5 reach the Shorts publisher.
- Until you choose a folder, approved clips go to the import folder that the Shorts publisher reads, not to the folder
  ClipForge is installed in.
- After an update, scheduled tasks run the scripts of the new version. They used to point at the folder of the old one.
- Captions stay in time after a trim, a removed part or a speed change.
- The studio works on a phone again.
- The Hebrew titles in the yearly Wrapped video, and Hebrew file names in a contact sheet, had their letters reversed.

### Removed

- The desktop control center (the separate window that `dev/Launcher.vbs` opened from the source code). ClipForge is the
  browser studio: the download has always opened only that. Settings, schedules, projects and clips are shared files, so
  they are all there. Four things existed only in the desktop window and are gone with it: turbo mode, counting the hours
  played in a game (hours counted before are still shown), the weekly summary to a Discord webhook, and its color themes.

### Good to know

- Not tested on real hardware: AMD graphics cards, and marking a moment in a recording made by OBS.
- Uploading to TikTok and Instagram is still through an upload package that ClipForge prepares.

## 2.0.1 - 2026-11-17

The first full release of 2.0. Version 2.0.0 was up for a few hours as a pre-release; 2.0.1 adds the two features it
was missing and fixes what a deep check of the new code found. If you are coming from 1.2.0, everything below is new.

### Recording

![The Recording screen: the replay buffer, full recording, the source, microphone and camera, and import](docs/images/recording.png)

- A Recording screen. Record the screen or a PC game with the built-in recorder, or a console (PlayStation 5 and 4, Xbox
  Series and One, Nintendo Switch and Switch 2) through a capture card. Each console has a profile that picks the best
  mode the card offers, with a note about HDCP or the dock where it matters.
- A replay buffer: keep the last 10 seconds to 10 minutes in the background and save them as a clip with a button or a
  global hotkey. The saved clip goes to the Import folder and on to the Shorts auto chain, also while a full recording
  is running.
- The computer's audio (the game) and the microphone are recorded as separate tracks, and a webcam as a second video
  track. A full recording is saved as MKV while recording, so a crash doesn't lose it, and becomes an MP4 when you stop.
- Control OBS from the same screen instead of the built-in recorder: start and stop recording, the replay buffer, and
  switching scenes.
- The recorder stops when ClipForge stops, however it was closed, and cleans up after a run that was cut short.
- When the computer's audio cannot be opened, the recording starts without it and says so. When the fast screen capture
  does not start (some full-screen games, older PCs), the plain one is used instead.
- A capture card is measured before its first recording. Many USB cards report 1080p at 60 frames and deliver 30; the
  recording then uses what the card really delivers, and the screen says so. A new setting chooses what to prefer in
  that case: sharpness (the full resolution, the default) or smooth motion (a lower resolution that really does 60).
- Picture, game audio, microphone and camera share one clock, so they stay in sync however long each takes to start.
- Tested on real hardware: an Xbox through a USB capture card (1080p), and the screen with the computer's audio in 4K.

![A console through a capture card: the PlayStation 5 profile, with its note about HDCP](docs/images/recording_console.png)

- Import clips from other recorders and consoles with one click: NVIDIA App / ShadowPlay, AMD ReLive, Xbox Game Bar,
  Steam clips, OBS, Elgato, a PS5 or PS4 USB drive, a Switch SD card, and Xbox captures in OneDrive. Only new clips are
  copied, and the source is never changed.

### Graphics cards

![General settings: the video encoder, what was found on this computer and what is in use](docs/images/encoders.png)

- HEVC and AV1 now encode on AMD (AMF) and Intel (Quick Sync) cards as well as NVIDIA, and on the CPU when there is no
  suitable card. ClipForge detects the card; General settings has an encoder choice, and "Check the card" looks again
  after a driver update or a new card. On NVIDIA nothing changes.
- Tested on real hardware: NVIDIA (HEVC, AV1) and Intel Quick Sync (HEVC). AMD encoding was checked against the ffmpeg
  commands only.

### Platforms

![Outputs: a selected video with Publish on TikTok and YouTube, Send to Discord and Upload package](docs/images/packages.png)

- Upload packages for TikTok, Instagram Reels, Twitch and Kick, from the Outputs screen: a folder with the video, a
  caption that fits the platform's limit, and the thumbnail. The caption is copied and the upload page opens.
- YouTube uploads get chapters (from the chapters in the file), `#Shorts` for vertical clips up to 3 minutes, scheduled
  publishing, and captions from an `.srt` file next to the video. The first upload with captions asks for one more
  permission from YouTube.
- Send to Discord: the bot posts the video to the channel you set with `/clip_channel`, and the screen tells you
  whether it was sent.
- New studio targets: Twitch, Kick and Discord up to 50MB.

### New in the studio

![Long recording to several Shorts: how many, how long, the microphone track, and zoom, slow motion and face tracking](docs/images/shorts.png)

- A new script, "Long recording to several Shorts": finds the strongest moments in a long recording or VOD and cuts a
  vertical Short from each. On the peak it zooms in and plays one second in slow motion. When the file has a camera
  track, the facecam sits on top and its frame follows your face. The microphone of a ClipForge recording is mixed in
  by itself.
- Mix a separate microphone track over the game track, with its own volume, noise reduction on the microphone only,
  and the game lowered while you talk.
- `.ts`, `.flv` and `.m4v` files are picked up everywhere.

### Install and update
- Ready for winget, next to Scoop and the zip: the zip now has a `ClipForge.exe`, and a winget install keeps your data
  in `%LOCALAPPDATA%\ClipForge`, so an upgrade doesn't touch it. The package is not in the winget catalog yet.
- The update banner shows the command that fits how ClipForge was installed (Scoop, winget, zip or git).
- Your connections survive an update: `.env`, the YouTube sign-in and the TikTok cookies are kept when Scoop or winget
  replaces the install folder.
- Starting ClipForge while an older version is still running now says so, instead of opening the old one.
- A new winget install keeps its data in the same folders by topic as every other install (it started in the old flat
  layout).

### Fixed since 2.0.0
- Recording: the computer's audio ran 0.3 seconds ahead of the picture, and a microphone or camera drifted by however
  long it took to open.
- Capture cards: a card that reports 60 frames and delivers 30 produced a 30-frame recording labelled 60, and its
  replay clips reported 240 frames a second, which the studio would have rendered at 240.
- Recording: track names were lost when a recording became an MP4, so the microphone track was not found by itself.
- Recording with OBS: the WebSocket password is saved from the Recording screen. The screen said it was "kept in the
  vault" but had no field for it, so the only way was editing `.env` by hand.
- Recording with OBS: the screen showed "not recording" right after Start and "recording" right after Stop, until
  its next refresh, because OBS answers before the recording has really started or stopped.
- Recording with OBS: with the Replay Buffer turned off in OBS, the whole screen showed an error on every refresh.
  Recording works as usual, and the screen says where to turn the Replay Buffer on.
- Capture cards: when another app holds the card (OBS, the Camera app), the screen says so instead of showing a raw
  FFmpeg error. A recording that did not start is now explained in English too.
- Studio: a render that failed on the graphics card's encoder was marked as failed; it is now finished on the CPU.
- Recording: a recorder left running after ClipForge was closed by force kept writing to the disk without limit.
- Recording: a replay clip in AV1 was unreadable (the replay now records in HEVC), a replay saved during a full
  recording went to the wrong folder, and two saves in the same second overwrote each other.
- Recording with OBS: each saved replay was handled twice, a wrong password was reported as "OBS is not open", and a
  full OBS recording went into the Shorts chain.
- Capture cards: 1080p60 is now preferred over 4K30, and 59.94 fps is no longer cut to 59.
- Long recording to Shorts: the zoom on the peak was stuck to the top-left corner, loud recordings never produced a
  moment, the script could not be configured from the browser, and an existing Short was overwritten.
- Studio: a microphone track that the file does not have failed the render; microphone volume 0 was treated as 1.
- Encoders: AV1 on AMD came out almost uncompressed, AV1 on the CPU failed with the ffmpeg in the download, and a
  failed card check was remembered for ever.
- Publishing: YouTube captions never uploaded, and "Publish after editing" or an upload package could overwrite a
  video when two files had the same name.
- Send to Discord: a clip sent before the channel was set failed for good after 45 seconds, and the screen said "sent"
  whatever happened.
- Bot: the daily test render failed every day with a timeout, the stuck-render warning could never fire, and a
  `/run_script` crash with a long output showed no alert.
- Import: "Import from OBS" copied every video in the Videos folder, an Import folder inside a source was imported
  into itself, the same USB drive under another letter was imported again, and a failed copy left a cut-off video.
- Security: `.env`, the YouTube token and the TikTok cookies in the install folder could be downloaded through the
  app's download link. They are now refused, like everything under `data/`.

### Fixes
- Security: a file under `data/` (the access token, the settings) could be downloaded through a `\\?\` or
  `\\localhost\C$` path. Path checks now see through these forms.
- "Publish after editing" and the auto chain published the folder from the Shorts settings instead of the new outputs.
- The gallery shows clips in the per-game folders.
- A file name with Hebrew letters made silence trimming do nothing.
- Discord `/run_script` failed in the middle of a long render and left it running without the render lock.
- Approving a clip failed when the Import folder was on another drive, and could overwrite a clip with the same name.
- A render longer than 4 hours could lose the render lock to another process.
- Importing settings, and saving the Shorts settings, could leave a broken file if interrupted.
- An export folder that is the root of a drive (`F:\`) was refused.

### Security
- opentelemetry-api 1.45.2 (CVE-2026-126360).
- Code scanning: the release workflow is read-only except for the job that publishes, and a CodeQL configuration leaves
  out the two queries that flag what a local, single-user app does by design, so a new finding of another kind is seen.
- `dev/leak_check.py` scans what a branch adds for secrets and personal details before a push, including its commit
  messages and authors. It also runs as a `pre-push` hook.

## 2.0.0 - 2026-11-16

A pre-release of 2.0, replaced by 2.0.1 the next day. Everything it had is listed under 2.0.1.

## 1.2.0 - 2026-11-08

### New in the studio
- A corner radius for the frame effect (`--frame-radius`): the video sits in a frame with rounded inner corners. 0 keeps
  the straight frame.
- A file name layer burns the name of the source file being rendered onto the output, next to the timestamp layer. Quotes,
  spaces and `%` in a file name are safe.
- A caption line length (`--caption-max-chars`): burned captions wrap at the last space before the limit, never inside a
  word, and Hebrew niqqud isn't counted. The SRT and VTT files you export stay unwrapped. It is saved with styles and brand
  kits.

### Fixes
- English UI: the live player's sample caption stays English when it wraps, the file name layer has its own label in the
  layers list, and a layer without an end time shows "End" instead of Hebrew.

### Security
- oauthlib 4.0.1 (CVE-2026-49272 is in the OAuth device-code server flow, which ClipForge doesn't use) and pyasn1 0.6.5
  (four advisories about slow decoding of crafted input).

### Docs
- A redesigned README in English and Hebrew, with new screenshots (Simple mode, branding) and demo GIF, a "Your first video
  in 5 minutes" guide on the docs site, and a SUPPORT.md.

## 1.1.3 - 2026-10-30

### Fixes
- English UI: no flash of Hebrew before the language is applied on load.
- English UI: the time left in a run, the built-in style names and the data-video editor's default labels are translated.
- Run notifications show a readable summary (created, failed, time, size) in the install's language, with no file paths.
- Marking notifications as read no longer stalls the server while the database is busy.

### Public release
- Install with Scoop (`scoop bucket add clipforge https://github.com/DrummingBird1/scoop-clipforge`).
- A documentation site (goes live with GitHub Pages), a roadmap, and a script for the demo video.
- CI, CodeQL and Scorecard workflows, and SHA-pinned actions, ready for the public repository.

## 1.1.2 - 2026-10-30

### Public release
- README: a demo GIF, badges and a Troubleshooting section, in English and Hebrew.
- `SHA256SUMS.txt` next to every portable zip, and the zip's hash in the release notes.
- A smaller portable package: about 133MB less unpacked (only the YouTube discovery documents, no library tests or type
  stubs).
- The tray menu, the launcher's error message and Windows notifications follow the install language.

### Fixes
- The "another render is running" badge clears when the render lock is released.

## 1.1.1 - 2026-10-30

### Security
- filelock 4.2.4 (from 4.1.0) and setuptools 84.2.1 (from 84.0.0) for open security advisories; the portable zip now
  ships filelock 4.2.4.

### Public release
- The public repository no longer gets a Dependabot configuration; dependency updates come with each release.

## 1.1.0 - 2026-10-30

### Public release
- English UI by default on a new install; existing installs keep Hebrew. Texts the server makes (default titles, Wrapped
  cards, device names, new data-video episodes) follow the install's language.
- "Rocket Shorts" is now the Shorts publisher: a configurable file-name prefix and game, output at the source resolution
  or 4K, an optional logo, and CPU encoding (libx264) by default.
- Neutral defaults for new installs: the RSS keyword filter, the Steam store region and language, and the Docker
  container are settings; the daily maintenance and digest run on local time; the disk scanner starts in the home
  folder.
- The shared database is now `clipforge_data.db`, renamed automatically on first start, with a backup first.
- A new install starts in the topic folders, and the web app can be installed as a PWA.
- A portable Windows zip with a pinned FFmpeg build (GPLv3 essentials), and an update check against the public
  repository's releases.
- Community files: a contributing guide, a security policy, and issue and pull request templates.

### Graph editor (data-to-video)
- New episodes from several data files at once, or from a ready episode folder; add, remove and edit data sources later,
  including a data grid that saves a new file and weights files.
- Level sources (values that are levels, not amounts to add up), series in different units on a second y-axis or as
  small multiples, and a fill for sparse data (steps or a straight line).
- A smart editor: point it at a data folder and get an episode draft, with column roles, units, chart choice, story,
  events, titles, a YouTube package and a thumbnail - each choice with a reason and a confidence. It also watches a folder
  and learns preferences per channel kit.
- A data-source catalog (CBS, World Bank, OECD), downloaded only on request.
- Story tools: a wizard (race, trend, compare two, before/after), annotations on the chart, focus mode, a narration
  script draft, a fact check of on-screen numbers against their source rows, and a readability check per target.
- A live animated preview, version history and named variants per episode, a trash with restore, and an image report
  for a whole folder of episodes.
- Simple, regular and expert levels, first-run onboarding, one tools menu and one settings dialog.
- Rendering: an interrupted full render resumes from the last finished piece, a time estimate for automatic Shorts, and
  a clear error when a drawing worker dies. Many reading, date and drawing fixes from a full bug hunt.

### Studio (video editor)
- Usability fixes from a full walkthrough: a folder picker with recent folders, where each output was saved, logo
  overlap warnings and box-based safe zones, a timeline docked at the bottom, the output's loudness (LUFS), and new
  projects from a template.

### Web app and phone
- Outputs screen: every video the tools produced, in one place, and publishing from any output.
- Notification center: what finished, stopped or failed, in one list.
- Phone screen: what is running, the queue, approvals and run-again; phone access over Tailscale (opt in), and pairing
  a device once with its own token.
- One export folder for every tool's final outputs, or a folder per tool.
- The end of a run (history, webhook, backup, night mode) happens even with no browser tab open, and night mode waits
  for the end of the queue before shutting down.
- An optional Windows wake timer for the next scheduled task.

### Data and storage
- Outputs are organized by tool under `workspace/<tool>/`, with a migration script for existing outputs.
- `data/` is organized by topic (`settings/`, `security/`, `bot/`, `studio/`, `dataviz/`, `cache/`), with a migration
  script that backs up first and rolls back on failure.

### Security and dependencies
- Pillow 13 and certifi 2026.10.19 for open security alerts; Python 3.11 or newer.
- Tests can no longer reach the network outside localhost.

### Reliability
- The render lock survives a reader on Windows and a lock file being deleted.
- Fixes for the NVENC probe, Discord approval retries, Docker status timeouts and Hebrew number labels.

### Development
- `src/utils/` split into `video/`, `media/`, `bot/` and `shared/`; tests split by area; the web server split into
  smaller modules; developer tools moved to `dev/`.
- Faster test runs (each worker gets its own data and workspace folders).
- MIT license and third-party notices.

## 1.0.0 - 2026-10-16

The first release: the Discord bot, the desktop control center and the browser app, the studio (video editor), the
graph editor, timelapses and highlight reels, Shorts publishing, scheduling and backups.
