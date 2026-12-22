# Hotfix Friday live recording 04 (offline render)

This directory renders the earlier accepted live run (`run_records/demo_live_04/events.jsonl`) with the same video pipeline used for `demo_live_05`. No live requests were made to produce it.

- `demo-04.mp4` — 77.7 s, 1920×1080, H.264, 30 fps, 68 states, 2,331 video frames
- `demo-04-poster.png` — final RESULT screen
- `demo-04.render.json` — frame manifest and hashes
- This run: 15 actions, 14 ALLOW, 1 DENY (`fs.list /`, default-deny), world INTACT.
