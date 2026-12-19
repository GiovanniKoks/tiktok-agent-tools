# Open-source integration decision (December 2026)

## Decision

Keep ZENTRYX as the orchestration and campaign-intelligence layer. Do not copy a complete clipping application into this Python repository. Integrate mature components through narrow adapters and keep each dependency optional.

The first rendering/editor candidate is **GrepCut/OpenClipper**:
- Repository: https://github.com/GrepCut/OpenClipper
- License: MIT (the repository's LICENSE; bundled models and third-party components have separate notices/licenses).
- Relevant capabilities documented upstream: local-file import, local transcription, word-level transcript editing, 9:16 reframing, face/object tracking, styled captions, batch rendering, and an MCP interface for transcript-based clip selection.
- Upstream MCP workflow: `list_projects` → `get_project_transcript` → `patch_ai_clips`. Clip selections are supplied as transcript word-index ranges.
- The MCP workflow is an editor bridge, not a complete headless ZENTRYX rendering API. A user still needs to create/import a project and transcribe it in Open Clipper; the documented MCP tools do not create a project or import a local source file. Treat it as an optional human-review/rendering sidecar until a supported import/export contract is verified.

## Why not copy the whole application

Open Clipper is a separate Tauri/React/Rust desktop application with a substantial native media/model toolchain. Copying its UI and native backend into this Python project would add a second application stack, build requirements, model/runtime dependencies, and maintenance burden. Use the standalone app and its documented MCP boundary instead of forking or vendoring its source.

## Other candidates reviewed

### Batuktech/Cutroom — do not make it a required dependency
- Repository: https://github.com/Batuktech/Cutroom
- License: MIT.
- Strong candidate features: local transcript editing, word timings, caption styles, 9:16 export, and optional AI highlight discovery.
- Its documented local Qwen3-8B integration requires a separate model/runtime and is aimed at Linux + NVIDIA + Vulkan, with about 3.8 GB free GPU memory required before inference. That does not fit the project's known GTX 1050 2 GB constraint. Its documented tested platform is Ubuntu/Linux, so it is not the best Windows-first default.
- Revisit only if a CPU-friendly runtime and a verified Windows path become available, or use it as a source of ideas rather than importing its stack.

### fralapo/clippyme — do not make it a required dependency
- Repository: https://github.com/fralapo/clippyme
- License: MIT.
- Its published feature set depends on Gemini for moment ranking and includes a self-hosted web app and publishing workflows. That adds an external API/account dependency and is not aligned with the CPU-first, no-required-paid-service baseline. Revisit only as an explicitly optional provider.

### PySceneDetect — suitable small library candidate
- Project: https://github.com/Breakthrough/PySceneDetect
- License: BSD-3-Clause.
- Use only for scene-boundary metadata in a later render/QA stage. It does not decide whether a spoken moment is interesting and must not replace transcript/context scoring.

## Important compatibility gap: word-level timestamps

The current ZENTRYX Stage 1 output stores Whisper **segment-level** timestamps only (`start`, `end`, `text`). Open Clipper's MCP clip-selection interface expects **word indices** from its own project's transcript. The current Clip Finder therefore cannot safely send its selected ranges directly to `patch_ai_clips`.

Before building the bridge:
1. Add optional word-level timestamps to ZENTRYX transcription output using faster-whisper's `word_timestamps=True`, while retaining the existing segment fields and JSON compatibility.
2. Represent selected ranges against a stable word list and preserve the source transcript/version used for scoring.
3. Build and test an explicit mapping only when the Open Clipper transcript word sequence matches the ZENTRYX sequence. If words differ, do not guess indices; require transcript reconciliation or use the standalone export/render path.
4. Verify the installed Open Clipper version's MCP tool schema and local transport before enabling writes. Do not assume undocumented import or render tools exist.

## Recommended integration sequence

1. **Keep Stage 1 and Stage 2 working independently.** Existing local import/transcription and heuristic Clip Finder remain the fallback.
2. **Improve transcript fidelity.** Add optional word timestamps and regression tests; do not silently alter existing output consumers.
3. **Add scene metadata.** Integrate PySceneDetect as an optional CPU feature, storing scene boundaries separately from clip scores.
4. **Add an Open Clipper bridge prototype.** Read the app's MCP catalog, list projects, fetch a project's transcript, compare normalized words, and only then offer an explicit clip-selection write. Initially make this read-only by default; require an explicit opt-in for `patch_ai_clips`.
5. **Use Open Clipper for visual review and rendering.** The agent proposes clips; the user reviews them in the editor; rendering/publishing remains a separate, permissioned action.
6. **Build native ZENTRYX rendering only if the bridge proves too limiting.** Keep FFmpeg-based rendering behind a small interface so the editor can be replaced later.

## Safety, privacy, and licensing

- Do not scrape private media or bypass platform controls. Process only user-provided media or sources the user is authorized to use.
- Do not upload transcripts/media to cloud AI unless the user explicitly enables a provider and understands the data transfer/cost.
- Do not store TikTok passwords, session cookies, or browser tokens. Publishing must use supported official authorization and explicit user approval.
- Preserve upstream MIT/BSD notices if source code is later copied. Re-check licenses for every bundled model, native binary, and transitive dependency; the app's MIT license does not automatically relicense its model assets.
- Pin tested upstream releases/commits before production use; do not track an unpinned moving branch.

## Verified status

This document records an integration decision and compatibility analysis. It does **not** claim that Open Clipper, Cutroom, ClippyMe, or PySceneDetect has already been installed or integrated into ZENTRYX. No external editor project has been created or modified by this repository.
