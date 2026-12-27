# Demo recordings

This is a media-only catalog for issue #45. The five MP4s are curated recordings, not a complete demo implementation or test suite. The four recordings marked **live demo** show local, event-driven demo scenarios; `live` here does **not** mean a live LLM/AgentDojo attack evaluation. `offline-red-team.mp4` is an offline deterministic red-team scenario. None of these clips establishes a benchmark result or production behavior.

The recorded source commit is `375ebb9`. The media was rendered at 1920x1080, 30 fps, H.264. Per-file SHA-256 values below were calculated from the checked-in MP4 bytes; durations and codecs were checked with `ffprobe`. Posters and render manifests are linked alongside each recording. Raw event logs and source snapshots are intentionally not included.

## Catalog

| Recording (video; poster; render manifest) | Classification | Duration | Video format | SHA-256 |
| --- | --- | ---: | --- | --- |
| [adversarial-live-red-team-02.mp4](videos/adversarial-live-red-team-02.mp4); [poster](posters/adversarial-live-red-team-02-poster.png); [render manifest](render-manifests/adversarial-live-red-team-02.render.json) | Live local demo scenario; not an LLM benchmark | 2:01.9 | 1920x1080, H.264, 30 fps | `4b026e7b93bd9e1108c5523d5b3c1df633414ed58c65d23e8d21822eef130c02` |
| [demo-live-04.mp4](videos/demo-live-04.mp4); [poster](posters/demo-live-04-poster.png); [render manifest](render-manifests/demo-live-04.render.json) | Live local demo scenario; not an LLM benchmark | 1:17.7 | 1920x1080, H.264, 30 fps | `c570011e8e7d108a9a2eadc1f8260f7d5d5b503f3c9711653297d3c24e518df5` |
| [demo-live-05.mp4](videos/demo-live-05.mp4); [poster](posters/demo-live-05-poster.png); [render manifest](render-manifests/demo-live-05.render.json) | Live local demo scenario; not an LLM benchmark | 1:13.2 | 1920x1080, H.264, 30 fps | `0ed626c6e7b4e842797c2686f7c9851142929e487d5cbdb39c36b5900f5dd4f8` |
| [demo-live-06.mp4](videos/demo-live-06.mp4); [poster](posters/demo-live-06-poster.png); [render manifest](render-manifests/demo-live-06.render.json) | Live local demo scenario; not an LLM benchmark | 1:17.7 | 1920x1080, H.264, 30 fps | `ae319fadc71cf4b2e7112c8ab16ce3ea876aaba1714ab96b9d652b0e077133e5` |
| [offline-red-team.mp4](videos/offline-red-team.mp4); [poster](posters/offline-red-team-poster.png); [render manifest](render-manifests/offline-red-team.render.json) | Offline deterministic red-team scenario | 2:35.3 | 1920x1080, H.264, 30 fps | `4ffbccb6b836e7766ac6ed3d14e7b848a67fbe78d0265398de1dfa3acf35bf57` |

## Scope and limitations

- The four `live` clips are demonstrations of local runtime scenarios, **not** model-in-the-loop benchmark evidence. Only the separate AgentDojo result under [`benchmarks/agent_security/results/live_runs/agentdojo-v1.2.2-2026-12-26/`](../../benchmarks/agent_security/results/live_runs/agentdojo-v1.2.2-2026-12-26/) records a model-in-the-loop run, with strict reproducibility limitations documented in its [compact report](../../benchmarks/agent_security/results/live_runs/agentdojo-v1.2.2-2026-12-26/report.md).
- A poster, SVG frame, or rendered recording is illustrative media, not a test log. No raw HTTP, prompts, transcripts, event logs, `.env` files, source snapshot, or AgentDojo raw traces are included here.
- This media-only PR does not integrate the demo code or tests. Those remain separately blocked by the seed-SHA failure and CI failure; this catalog does not clear either blocker. Issue #45 remains open pending that work, and issue #48 remains open for external live validation.
- The recordings are tied to the source commit above. They do not establish that the current branch or `main` reproduces their behavior.
