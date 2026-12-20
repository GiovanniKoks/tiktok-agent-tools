# ZENTRYX Scene Intelligence

## Goal

Select clips from the whole audiovisual event, not only from speech. Preserve the current transcript-based finder and YuNet face tracker as reliable fallbacks.

## Architecture

The scene-intelligence layer is an optional evidence-fusion stage between media analysis and clip selection. It must not replace the existing pipeline until it has been validated against real footage.

### Evidence streams

1. **Transcript evidence** — Faster-Whisper words, utterance boundaries, questions, punchlines, surprise phrases, and conversational context.
2. **Audio event evidence** — non-speech events such as laughter, cheering, applause, gasps, sudden loudness changes, and meaningful silence. Store timestamps and confidence; do not infer a speaker's identity or emotional state.
3. **Visual event evidence** — sampled frames and short temporal windows classified for actions/events such as unwrapping/opening a gift, showing an object, a reveal, a reaction, a demonstration, or a scene transition. The vision backend must be optional and pluggable (local model first; no mandatory cloud API).
4. **Object/region evidence** — object detections or vision-model regions with timestamps and confidence. These are framing hints, not guaranteed identities.

## Event model

Each evidence item should have start/end in source-video seconds; a kind such as speech_hook, laughter, gift_opening, object_reveal, reaction; confidence in [0, 1]; an optional short explanation and visual regions; and a provenance/backend identifier.

Keep raw evidence separate from final scores so users can inspect why a clip was selected.

## Candidate scoring

Fuse normalized, timestamp-overlapping evidence. Suggested initial weighting:
- transcript/story structure: 0.30
- visual event relevance: 0.30
- audio event salience: 0.20
- reaction/context continuity: 0.10
- technical quality / clean boundaries: 0.10

Weights must be configurable and renormalized over available evidence. Missing visual/audio models must not zero out existing transcript scores. Penalize abrupt starts, missing context, long dead air, duplicate/overlapping candidates, and clips that cut off the payoff. Prefer a complete setup → event → reaction sequence.

A visual event without speech is a valid candidate. For example, opening a gift can score highly when the visual event is clear and followed by a reaction, even if no transcript words exist.

## Smart framing policy

Use a per-time-window target policy rather than always centering on a face:
- face: conversation / talking-head window;
- object: object reveal, unboxing, demonstration, or hands-on activity;
- scene: wide framing when multiple subjects or context matter;
- auto: choose the best available target with hysteresis and smoothing.

Face tracking (YuNet + optical flow) remains the default fallback. Object/region tracking should only be enabled when a vision backend provides stable regions; otherwise use a safe wide/center crop. Avoid rapid target switching. Keep important objects and faces inside the crop where possible.

## Captions

Default vertical-video captions should be more prominent and higher than the current baseline:
- large bold type, initially 72 px at 1080x1920;
- lower-middle placement, target baseline around 68–72% of frame height;
- white fill, dark outline/shadow, optional per-word highlight;
- maximum two lines and safe margins for platform UI.

Caption placement should be configurable and must not obscure detected faces or important object regions when those regions are available. Keep the existing word-timestamp karaoke path and SRT fallback.

## Model strategy

Do not make a large vision model a mandatory dependency. Define a backend interface and start with a small, optional local model. A Qwen2.5-VL-class model may be evaluated for event descriptions, but its size, VRAM/RAM requirements, speed on Windows CPU, license, and quantized availability must be checked before choosing a default. Use sparse frame sampling plus temporal context to control runtime. Cache frame analysis by source fingerprint and model version.

Do not rely on facial-expression classification as the primary signal. Facial expressions are ambiguous; combine observable actions, audio events, transcript context, and scene changes. Avoid claims about a person's internal emotional state.

## Rollout plan

1. Caption polish — larger, higher captions with configurable style; no new model.
2. Evidence schema + deterministic fusion — unit-tested event windows and scoring with transcript/audio evidence; no new heavyweight dependency.
3. Visual event backend — optional sampled-frame event detection, initially report-only and with a clear unavailable/fallback state.
4. Candidate integration — rank speech and non-speech moments together; add event reasons to the manifest.
5. Smart framing — choose face/object/scene targets only when confidence is sufficient; retain face/center fallback.
6. Validation — evaluate on representative clips (unboxing, podcast, gaming, product demo, multi-person conversation) and compare chosen timestamps and crop quality manually.

## Acceptance criteria

- Existing transcript-only workflow remains unchanged when scene intelligence is disabled or unavailable.
- A non-speech visual event can become a clip candidate.
- Candidate output records evidence, confidence, and human-readable selection reasons.
- Missing optional models never prevent normal rendering.
- Tracking does not crop away the main object during an object-centric event when a stable object region is available.
- Captions are visibly larger and placed higher, without covering important content.
- Unit tests cover evidence overlap, score normalization, missing modalities, and target switching hysteresis.