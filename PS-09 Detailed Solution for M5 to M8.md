# PS-09: Detailed Solution for M5 to M8

*Photometric restoration, detail restoration, detection and tracking, and Indian number-plate reading.*

## 1. Overview and Parallel Work Plan

### 1.1 Goal

Turn a degraded night CCTV clip into **ranked, honestly scored plate candidates** with a full evidence trail. M5 to M8 are built **in parallel** on top of the finished M1 to M4 foundation. Every step runs as an M3 recipe operation and registers its outputs with M2.

| Module | Job | Needs | Produces |
| --- | --- | --- | --- |
| **M5 Photometric** | Reduce noise, brighten dark video, handle infrared washout, glare, haze and rain | M4 aligned frames, M1 triage report | Cleaned frames and regions of interest (ROIs) |
| **M6 Detail** | Remove blur and compression artifacts, raise resolution by fusing frames, check results against observations | M4 alignment, M5 output, M1 compression data | Restored ROIs with support and residual maps |
| **M7 Detection** | Find and track vehicles, riders, helmets, pedestrians; pick the best frames per object | M1 frames, M4 stabilisation | Tracks, best frames, motion vectors |
| **M8 ALPR** | Read plates, validate against Indian formats, return top-N candidates | M7 tracks, M6 restored ROIs | Ranked plate results with confidence |

### 1.2 Three result labels (extends the existing evidentiary and lead tiers)

| Label | Meaning | Examples |
| --- | --- | --- |
| **Evidentiary** | Measurable, deterministic, uses only observed data | Temporal median, Wiener deblur, multi-frame super-resolution with consistency check |
| **Lead** | AI-generated detail that can invent content; watermarked; taints everything downstream | Real-ESRGAN, diffusion super-resolution, learned deblur |
| **Analysis** | Machine-derived measurements from a trained model (boxes, tracks, plate reads); carries model hash, confidence and benchmark error rates; needs human confirmation | Detector output, OCR candidates |

### 1.3 Shared rules for all four modules

1. Nothing is claimed without a benchmark. Every module ships a synthetic ground-truth test and reports **when it does not help**.
2. Work in float32 or 16-bit intermediates. Never round to 8-bit between steps.
3. Every parameter has a recorded source: automatically estimated (with the estimator name) or set by a named operator with a reason.
4. Every learned model has a registered SHA-256 weights hash, a licence record and a known-limitations card.
5. Outputs from a lead operation can never be promoted to evidentiary. The taint engine from M3 enforces this.
6. Where the data does not contain the answer (for example, a plate 8 pixels high), the correct output is **"unreadable"**, not a guess.

### 1.4 Workstreams that run in parallel

| Workstream | Scope | Starts with |
| --- | --- | --- |
| **WS0 Shared toolkit** (first, about 2 days) | Synthetic degradation generator, Indian plate renderer, benchmark harness, data-contract classes | Everything else uses it |
| **WS-A** | M5 | Noise estimation and temporal denoising |
| **WS-B** | M6 | Blur model, Wiener and Richardson-Lucy, multi-frame super-resolution, consistency check |
| **WS-C** | M7 | Detector wrapper, tracker, best-frame scoring |
| **WS-D** | M8 | Plate grammar, constrained decoder, OCR on synthetic plates |

WS-B and WS-D start against **stubs** of each other's interfaces (see 1.5) and integrate when both reach their first milestone.

### 1.5 Interface contracts (so teams do not block each other)

| From | To | Contract |
| --- | --- | --- |
| M4 | M5, M6 | `get_alignment(frame_ids, reference, roi)` returns transforms, residuals, validity masks |
| M1 | M5, M6 | Triage report (noise, blur, brightness, IR flag) and per-frame QP and frame type |
| M7 | M6, M8 | `Track`: id, class, per-frame boxes and scores, velocity (px per frame), ranked best frames |
| M5 | M6 | Frames and ROIs as M3 outputs, with parameters recorded |
| M6 | M8 | `RestoredROI`: image, support map (frames contributing per pixel), residual map, tier, consistency verdict |
| M8 | M11, M12 | `PlateResult`: candidates with per-character confidence, frames used, grammar-influence flag, tier labels |

### 1.6 Shared toolkit (WS0)

- **Degradation generator.** Applies a configurable chain to clean footage: darkening (gamma and gain), Poisson-Gaussian noise, motion blur (linear kernel from velocity), downsampling, H.264 or H.265 compression at CCTV-like bitrates, infrared-style desaturation with plate bloom, headlight glare overlay, haze, rain streaks. Seeded and logged, so every benchmark is reproducible.
- **Indian plate renderer.** Generates plates with ground-truth text: single-line and two-line layouts, white, yellow and green backgrounds, Bharat (BH) series, old-style plates, dirt, stickers, perspective and lighting.
- **Benchmark harness.** Runs a pipeline over a synthetic set and reports PSNR, SSIM, detection recall, plate exact-match, character error rate, and a "did enhancement help" flag.

---

## 2. M5: Photometric Restoration

### 2.1 Problem and impact

Night footage is the hardest case in the problem statement. High-gain noise hides detail, infrared mode removes colour and blooms bright plates, headlights wash out regions, and rain or fog lowers contrast. Officers currently brighten footage by hand, which amplifies noise and destroys evidence.

### 2.2 What M5 must solve

- Reduce noise without erasing real detail.
- Restore dark footage without inventing texture.
- Handle infrared mode honestly (colour cannot be recovered).
- Recover plates saturated by retroreflective glare.
- Reduce haze, rain and glare.
- Produce parameters an expert can defend.

### 2.3 Design principles

1. **Real data first.** Prefer methods that combine observed frames (temporal filtering, frame selection, exposure fusion) over methods that guess.
2. **Point transforms are the most transparent.** A monotonic tone curve cannot add detail. Local contrast and Retinex methods can amplify noise and create halos, so they are labelled as local enhancements with warnings.
3. **Denoise before brightening.** Brightening multiplies noise, so noise reduction comes first in the default recipe.
4. **Estimate on a proxy, apply on the original** when the estimator needs a cleaner image (for example, for motion), as in M4.
5. **Record the camera model.** Frames are display-referred (gamma-encoded). Physically motivated steps linearise with an assumed transfer curve, and the assumption is logged.

### 2.4 Noise model and estimation

Sensor noise is approximately Poisson-Gaussian: variance grows with brightness, `var(x) = a * x + b`. M5 estimates `(a, b)` from flat, static patches (low-gradient blocks, using a robust median of local variances) and stores them. A **variance-stabilising transform** (generalised Anscombe) makes noise roughly constant before denoising, and the inverse is applied afterwards. DVR compression noise is not Gaussian, so the estimate is a guide, and the report says so.

### 2.5 Operations

| Operation | Method | Determinism | Tier | Notes |
| --- | --- | --- | --- | --- |
| `noise_estimate` | Flat-patch variance fit for `a`, `b` | D0 | Evidentiary | Report only |
| `temporal_denoise` | Weighted mean or median over N aligned frames, with motion masks | D0 | Evidentiary | Uses M4 alignment; moving regions get fewer frames |
| `spatial_denoise` | Non-local means or BM3D on the stabilised signal | D0 or D1 | Evidentiary | For residual noise only |
| `tone_curve` | Power-law `s = c * r^gamma`, piecewise-linear curves | D0 | Evidentiary | Monotonic and invertible |
| `clahe` | Contrast-limited adaptive histogram equalisation on luminance | D0 | Evidentiary, labelled local | Clip limit and tile size recorded |
| `retinex` | Multi-scale: `R = log(I) - log(G_sigma * I)` | D0 or D1 | Evidentiary, labelled local | Halo and noise warnings |
| `exposure_select` and `exposure_fuse` | Choose or fuse frames with different auto-exposure per ROI | D1 | Evidentiary | Combines real observations |
| `highlight_recovery` | Saturation masks, frame selection, local tone mapping | D1 | Evidentiary | Cannot recover clipped pixels |
| `dehaze_dcp` | Dark-channel prior: `I = J*t + A*(1 - t)` | D0 | Evidentiary, labelled assumption-based | Weak at night and in IR |
| `derain_temporal` | Temporal median across aligned frames | D0 | Evidentiary | Static camera only |
| Learned low-light (Zero-DCE, RetinexFormer), learned derain and denoise (FastDVDnet) | Neural models | D1 or D2 | **Lead** | Watermarked |

**Temporal denoising math.** For N aligned frames with independent noise, averaging lowers noise standard deviation by `sqrt(N)`, a gain of `10 * log10(N)` dB, but only where the scene is static after alignment. Weights `w_k = exp(-(difference)^2 / h^2)` per pixel suppress moving content, and the median is used when outliers (rain streaks, headlight flicker) are present.

**Dark-channel dehazing.** `t(x) = 1 - omega * min_c min_neighbourhood( I_c / A_c )` and `J = (I - A) / max(t, t0) + A`. The Math Card states that this fails on sky, white objects, infrared and night scenes.

### 2.6 Infrared mode handling

- **Detect:** near-zero colour saturation, R, G and B almost equal, and a radial illumination fall-off typical of IR LEDs.
- **Do not recover colour.** The report says colour is unavailable.
- **Plate bloom:** retroreflective plates often saturate under IR LEDs, merging characters. Cameras change auto-exposure between frames, so M5 selects or fuses the frames **least saturated inside the plate ROI** before any tone mapping.
- **Reflectance warning:** under IR, dark clothing can look light and vice versa, so clothing brightness is not colour evidence.

### 2.7 Default recipe for night footage (editable by the operator)

1. `noise_estimate`
2. `temporal_denoise` (on M4-aligned frames)
3. `exposure_select` for plate ROIs
4. `spatial_denoise` (light)
5. `tone_curve`, then optional `clahe`
6. Every step logged with parameters and sources by M3

The order can be changed, and the engine records the order used. Deblocking from M6 may be inserted before strong tone mapping, because blocks are amplified by brightening.

### 2.8 Validation

Degrade well-exposed clips with the shared generator (darken, add noise, compress, add glare or haze), then measure:

| Metric | Purpose |
| --- | --- |
| PSNR and SSIM against ground truth | Image fidelity |
| Noise-estimate error | Estimator accuracy |
| SNR gain from `temporal_denoise` versus N | Checks the `10 * log10(N)` expectation on static regions |
| Detection recall (M7) and plate exact-match (M8), before and after | The metric that matters |
| Ghosting and halo measures | Side effects |

The report must state cases where M5 lowers downstream accuracy (for example, over-brightening or ghosting), and the benchmark flags them.

### 2.9 Edge cases and risks

| Case | Handling |
| --- | --- |
| DVR already applied its own 3D noise reduction | Detect smearing, reduce temporal strength, warn |
| Auto-exposure flicker | Normalise per frame before temporal filtering |
| Moving objects ghosting | Motion-aware weights and masks from M7 |
| Over-brightened noise looks like texture | Cap gain by estimated noise, show a noise-versus-signal indicator |
| Colour casts in IR or sodium lamps | Report only, never correct to a guessed colour |
| Weather methods on night scenes | Disable by default when the assumption check fails |

### 2.10 Code layout and build order

```
m5_photometric/
  noise.py  temporal.py  spatial.py  tone.py  local_contrast.py
  exposure.py  highlights.py  dehaze.py  derain.py  ir_detect.py
  ops_registry.py  report.py  tests/
```

| Stage | Work | Priority |
| --- | --- | --- |
| 1 | `noise_estimate`, `temporal_denoise`, `tone_curve` with synthetic benchmark | Must |
| 2 | IR detection, `exposure_select`, `highlight_recovery` for plate ROIs | Must |
| 3 | `spatial_denoise`, `clahe`, Math Cards, M3 registration | Should |
| 4 | `dehaze_dcp`, `derain_temporal`, `retinex` | Should |
| 5 | Lead-tier learned models with watermark and taint tests | Nice to have |

---

## 3. M6: Detail Restoration (Deblur and Super-Resolution)

### 3.1 Problem and impact

Plates and faces are often a few dozen pixels wide, blurred by motion and softened by compression. Zooming adds no information, so officers cannot read the plate. M6 recovers **real** detail by combining many aligned frames, and clearly separates that from AI-invented detail.

### 3.2 Honest limits (stated in every report)

- A single frame cannot gain real detail. Gains come from **multiple frames with diverse sub-pixel shifts**.
- Practical gain is limited by blur, noise and the number of usable frames. Expect about 2x to 4x at best, and less when frames are few, noisy or poorly registered. These limits are measured, not assumed.
- Where the data is insufficient, M6 returns `INSUFFICIENT_INFORMATION` instead of a sharp-looking guess.

### 3.3 Observation model

Each observed low-resolution frame *k* is modelled as

`y_k = D * B_k * M_k * x + n_k`

where `x` is the unknown high-resolution image, `M_k` the motion (from M4, sub-pixel), `B_k` the blur (optics plus motion), `D` the downsampling and `n_k` noise. The same model drives deblurring, super-resolution and the consistency check, which is what makes the method **physics-informed**.

### 3.4 Frame selection (compression-aware)

M6 uses M1's GOP and QP data and M4's residuals. Frames are weighted or excluded by: registration residual above a limit, high quantiser (heavy compression), saturation inside the ROI, and motion blur beyond a limit. Intra-coded frames and low-QP frames are preferred, because predicted frames accumulate drift.

### 3.5 Blur estimation

- **Motion blur.** Linear kernel with length `L = v * (t_exposure / t_frame)` and direction from the M7 velocity vector `v` (pixels per frame). The exposure fraction is unknown, so it is estimated by choosing `L` that maximises ROI sharpness or minimises the consistency residual, and the search range is reported.
- **Optical blur.** Gaussian with `sigma` estimated from the edge spread of strong edges in static regions (for example, road markings).
- Kernels are per frame, because speed varies, and are stored as parameters.

### 3.6 Operations

| Operation | Method | Determinism | Tier |
| --- | --- | --- | --- |
| `blur_estimate` | Edge-spread and velocity-based kernel search | D0 | Evidentiary |
| `wiener_deblur` | `X(f) = conj(H(f)) / (abs(H(f))^2 + K) * Y(f)`, with `K` the noise-to-signal ratio | D0 | Evidentiary |
| `richardson_lucy` | Bounded iterations, optional total-variation damping | D0 | Evidentiary |
| `deblock` | Post-filter strength driven by the QP map | D0 | Evidentiary |
| `multiframe_sr` | MAP: \`x = argmin sum\_k w\_k \* |  | y\_k - D B\_k M\_k x |
| `consistency_check` | Re-degrade `x` and compare with every `y_k` | D0 | Evidentiary (gate) |
| `bootstrap_variance` | Re-run `multiframe_sr` on random frame subsets and report pixel variance | D1 | Evidentiary (uncertainty) |
| Real-ESRGAN, BasicVSR++, diffusion SR, NAFNet, Restormer | Learned models with fixed seeds and hashed weights | D1 or D2 | **Lead**, watermarked |

**Why total-variation regularisation.** It is mild, has an explicit mathematical form, and does not import face or character shapes from training data. Learned priors do, so they stay in the lead tier.

### 3.7 The physics-informed consistency check (the core safeguard)

For an output `x_hat`, M6 re-degrades it: `y_hat_k = D * B_k * M_k * x_hat`, then computes residuals `r_k = y_k - y_hat_k`.

| Test | Pass condition |
| --- | --- |
| Residual size | Per-frame RMS residual within a bound proportional to the estimated noise (for example, 1.5 times sigma), a tunable and reported threshold |
| Residual structure | Residuals look like noise (autocorrelation test), not like leftover image structure |
| Support | Pixels supported by too few frames are marked low-support |

Outcomes: `CONSISTENT`, `INCONSISTENT` (output rejected or demoted), or `INSUFFICIENT_INFORMATION`. **The same check runs on lead-tier AI outputs.** An AI result that cannot reproduce the observed frames is labelled `POSSIBLE_HALLUCINATION`, which is a strong warning for the investigator.

### 3.8 Outputs

`RestoredROI`: restored image, **support map** (frames contributing per pixel), **residual map**, bootstrap variance map, consistency verdict, parameters, tier. M8 and the report use the support and variance maps to show which pixels are observed and which are uncertain.

### 3.9 Validation

Use rendered plates with known text: degrade with motion blur, 4x downsampling, noise and H.264, with N varying from 1 to 30 frames.

| Experiment | What it shows |
| --- | --- |
| PSNR and SSIM versus bicubic upscaling | Real gain over the baseline |
| Gain versus number of frames N | Where fusion stops helping |
| Plate exact-match and character error rate (M8) versus N and versus plate height | The practical readability threshold |
| Wrong registration (shifted by 0.5 px) | Failure mode and whether the consistency check catches it |
| **Ambiguity test:** two different characters (such as 8 and B) that degrade to similar observations | Evidentiary SR must not resolve the ambiguity. A generative model may, and the consistency check must flag it |
| Lead-tier model versus evidentiary result | Shows invented detail and how often the check catches it |

### 3.10 Edge cases and risks

| Case | Handling |
| --- | --- |
| Few frames or low diversity of shifts | `INSUFFICIENT_INFORMATION`, no upscaling claim |
| Wrong blur kernel | Residual structure test fails, output rejected |
| Vehicle turning or perspective change | Use homography per frame, restrict to the plate plane, shorter windows |
| Ringing from deconvolution | Bound iterations, report ringing metric |
| Heavy compression blocking | QP-driven weights and deblocking, prefer I-frames |
| Very small plates | Report minimum readable height from the benchmark |

### 3.11 Code layout and build order

```
m6_detail/
  blur.py  deconv.py  deblock.py  frame_select.py
  sr_map.py  consistency.py  bootstrap.py  lead_models.py
  ops_registry.py  report.py  tests/
```

| Stage | Work | Priority |
| --- | --- | --- |
| 1 | Observation model, `consistency_check`, synthetic benchmark, bicubic baseline | Must |
| 2 | `blur_estimate`, `wiener_deblur`, `richardson_lucy`, `deblock` | Must |
| 3 | `multiframe_sr` with frame weighting, support and residual maps | Must |
| 4 | `bootstrap_variance`, ambiguity test, failure-mode tests | Should |
| 5 | Lead-tier models with weights hash, watermark, consistency flagging | Nice to have |

---

## 4. M7: Detection and Tracking

### 4.1 Problem and impact

Investigators watch hours of footage to find the one vehicle or person that matters, so leads arrive late. Small, distant, dark or partly hidden objects are missed. Nobody automatically picks the sharpest view of a vehicle, so M6 and M8 are fed poor frames.

### 4.2 What M7 must solve

- Detect vehicles, riders, pedestrians and helmets in Indian road conditions, including at night.
- Keep a stable identity for each object over time (tracking).
- Choose the best frames of each object for M6 and M8.
- Measure motion (velocity), which M6 needs for blur kernels.
- Make sure enhancement cannot create fake detections.

### 4.3 Classes

Car, motorcycle or scooter, auto-rickshaw, bus, truck, bicycle, pedestrian, rider with helmet, rider without helmet, number plate. The class list lives in a configuration file so it can be extended.

### 4.4 Detector choice and licensing

The popular Ultralytics YOLO models are under AGPL, which can require releasing your source code or buying a commercial licence. **Decision needed from you** (see the checklist). Permissive options to evaluate: YOLOX and RTMDet (Apache 2.0), torchvision Faster R-CNN (BSD), or the original RT-DETR research code (check its licence). Always confirm each licence yourself before relying on it.

Inference runs through **ONNX Runtime** (CPU or GPU) so the same exported model file can be hashed and replayed. Weights SHA-256 and a licence record are registered in the M3 registry.

### 4.5 Data and fine-tuning

- **Pretraining:** a general detection dataset such as COCO.
- **Indian road adaptation:** an Indian driving dataset such as IDD (verify access terms), plus your own annotated CCTV frames.
- **Annotation:** CVAT or Label Studio. Aim for day, night, infrared and rain coverage in both training and test sets.
- **Night augmentation:** the shared degradation generator (darkening, noise, IR style, compression) is applied during training.
- **Split by camera and by incident**, not by random frame, so near-identical frames never appear in both training and test sets.

### 4.6 Tracking

- **Tracker:** ByteTrack (Kalman filter plus IoU association that also uses low-score boxes, which helps with dark and partly hidden objects).
- **Use M4 stabilisation** so camera shake does not break tracks.
- **Track record:** id, class, per-frame box and score, visibility flag, and velocity `v` in pixels per frame, computed from smoothed box centres (and, for plates, from M4 subject-locked alignment).
- **Re-linking:** tracklets broken by occlusion are re-linked using appearance features and motion continuity, and the link confidence is stored. Uncertain links are flagged for a human.

### 4.7 Best-frame selection

Each detection gets a quality score from measurable factors:

| Factor | Measure |
| --- | --- |
| Size | Pixel height and width of the ROI |
| Sharpness | Variance of the Laplacian or gradient energy inside the ROI |
| Exposure | Fraction of saturated or crushed pixels |
| Viewing angle | Box aspect ratio and, for vehicles, visible face (front or rear) |
| Occlusion | Overlap with other tracks |
| Compression | Frame type and QP from M1 (intra frames and low QP preferred) |
| Motion blur | Velocity multiplied by exposure estimate |

The top K frames per track (for example, 10 to 30) are exported with their scores. The scoring weights are parameters, recorded in the recipe.

### 4.8 Guarding against enhancement-created detections

Detection runs on **both** the original frames and the enhanced frames. Any detection present only in the enhanced version is labelled `ENHANCEMENT_ONLY` and is excluded from evidence unless a reviewer confirms it. Both result sets are logged with the model hash.

### 4.9 Operations and outputs

| Operation | Output | Determinism | Label |
| --- | --- | --- | --- |
| `detect_objects` | Boxes, classes, scores | D1 (model, fixed runtime) | Analysis |
| `track_objects` | Tracks with ids and velocities | D1 | Analysis |
| `score_frames` | Quality scores, best-frame list | D0 | Analysis |
| `detect_plates` | Plate boxes and quadrilaterals | D1 | Analysis |
| `compare_original_vs_enhanced` | `ENHANCEMENT_ONLY` flags | D0 | Analysis |

Detector output is **analysis, not pixel evidence**. It carries the model hash, confidence and benchmark error rates, and requires human confirmation.

### 4.10 Validation

| Metric | Notes |
| --- | --- |
| mAP at IoU 0.5 and recall at fixed false positives per frame | Per class |
| MOTA, IDF1 and HOTA | Tracking quality |
| Results split by condition | Day, night, infrared, rain, distance bins |
| Small-object recall | Objects under a stated pixel height |
| Effect of M4 and M5 on detection | With and without, on the same clips |
| ID switches per track | Matters for M6 fusion, because mixed identities poison the fused image |

### 4.11 Edge cases and risks

| Case | Handling |
| --- | --- |
| Motorcycles with two or three riders | Rider-level and vehicle-level boxes, with association |
| Headlight glare and dark vehicles | Night fine-tuning, low-score boxes retained for tracking |
| Very small objects | Report minimum detectable size from the benchmark |
| Crowded junctions | Occlusion flags, lower confidence, human review |
| Model bias between daytime and night domains | Per-condition metrics reported openly |

### 4.12 Code layout and build order

```
m7_detection/
  detector.py  onnx_runtime.py  tracker.py  relink.py
  frame_score.py  plate_boxes.py  compare_enhanced.py
  datasets/  eval.py  ops_registry.py  tests/
```

| Stage | Work | Priority |
| --- | --- | --- |
| 1 | Detector wrapper through ONNX Runtime with a pretrained model, evaluation harness | Must |
| 2 | ByteTrack integration, velocity estimate, track record format | Must |
| 3 | Best-frame scoring and the `Track` interface for M6 and M8 | Must |
| 4 | Fine-tuning on Indian and night data, per-condition report | Should |
| 5 | Original-versus-enhanced comparison, re-linking, helmet and rider logic | Should |

---

## 5. M8: ALPR (License Plate Recognition)

### 5.1 Problem and impact

In a hit-and-run, the plate is often the only identifier. At night, plates are small, blurred and bloomed by infrared, and Indian plates vary widely, so officers guess characters by eye and risk chasing the wrong vehicle.

### 5.2 What M8 must solve

- Read plates from degraded night footage.
- Support Indian formats: standard state plates, Bharat (BH) series, old-style and high-security plates, one-line and two-line layouts, regional variations.
- Return **several ranked candidates with honest confidence**, never a single unqualified guess.
- Return partial plates when only some characters are readable.
- Make sure the language model or grammar cannot quietly turn a wrong read into a valid-looking plate.

### 5.3 Indian plate format knowledge

| Pattern | Structure | Example |
| --- | --- | --- |
| Standard | State code (2 letters), district or RTO code (2 digits), series (1 to 3 letters), number (up to 4 digits) | `TN 09 AB 1234` |
| Bharat series | Year (2 digits), `BH`, number (4 digits), series (2 letters) | `22 BH 1234 AA` |
| Older plates | Shorter series or number, various fonts | varies |
| Layouts | One-line (cars) and two-line (two-wheelers, some heavy vehicles) |  |
| Colour cues | Background colour indicates vehicle category (private, commercial, electric and others) |  |

The valid state and union territory codes are kept in a **configuration file** that must be updated when codes change (for example, merged territories or renamed codes). Confirm the current list and exact layouts from official transport-ministry sources before release.

### 5.4 Pipeline

```
Track and best frames (M7)
  -> plate detection and corner estimation
  -> quality gate
  -> perspective rectification to a canonical size
  -> multi-frame restoration (M6, evidentiary path) or single-frame crops
  -> OCR (per frame and on the fused image)
  -> constrained decoding with the plate grammar
  -> ranked candidates, partial pattern, evidence record
```

**Quality gate.** If the plate is smaller than a configured pixel height, mostly saturated, or very oblique, the result is `UNREADABLE` with the reason. This is a valid and honest outcome.

**Rectification.** A homography from the four detected corners to a canonical rectangle for each layout (one-line or two-line). Layout is classified first.

### 5.5 OCR models and training data

- **Models:** PARSeq (Apache 2.0) or a CRNN as baseline; PaddleOCR as a comparison. Check licences before shipping.
- **Output:** a per-position probability distribution over characters, not just a string.
- **Training data:** large public Indian plate datasets are limited, so the main source is **synthetic**: the shared plate renderer with realistic fonts, backgrounds, dirt, stickers, perspective, motion blur, noise, compression and IR bloom. Real plates (legally obtained, with approvals) are used for fine-tuning and, above all, for **testing**.
- **Split** by vehicle and by camera.

### 5.6 Multi-frame reading

Two routes, both reported:

| Route | How | Tier |
| --- | --- | --- |
| **Fused-image OCR** | Run M6 evidentiary multi-frame super-resolution on the plate ROI, then OCR the result | Evidentiary image, Analysis read |
| **Sequence fusion** | OCR each rectified frame, then combine per-position log-probabilities with quality weights: `score(s) = sum_k w_k * log P_k(s)` | Analysis |
| Lead route | AI super-resolution before OCR | Lead, watermarked |

The weights `w_k` come from M7 frame quality, M6 support and registration residuals. Disagreement between routes lowers confidence and is shown.

### 5.7 Constrained decoding with the plate grammar

A finite-state grammar (built from the format table and state-code list) restricts which strings are valid. Beam search over the OCR probability matrix, constrained by the grammar, returns the **top N candidates** (for example, N = 5 to 10) with scores.

**Position-type priors.** The grammar knows which positions are letters and which are digits. A digit position that the OCR reads as `O` is corrected to `0`, and `B` in a digit slot becomes `8`. This removes many classic confusions (0/O/D/Q, 1/I/L, 2/Z, 5/S, 8/B, 6/G, 4/A) safely, but only where the format makes the type certain.

**Partial plates.** Characters whose posterior entropy or top-1 margin exceeds a threshold are written as `?`, for example `TN09??4?21`. This pattern can be searched in an authorised vehicle database through a pluggable `VehicleLookup` interface (a mock is used in tests). Access to real vehicle registers depends on legal authorisation that you must obtain.

### 5.8 Grammar influence and honesty safeguards

A grammar can make a wrong read look valid. M8 therefore:

1. Always computes the **unconstrained** best read as well.
2. Reports `grammar_influence`: whether the top constrained candidate differs from the unconstrained read, and in how many positions.
3. Includes the unconstrained read in the candidate list when it is plausible.
4. Reports a per-character **margin** (top-1 versus top-2 probability), not only a score.
5. **Calibrates** confidence on a validation set (for example, temperature scaling) and reports calibration error. Scores are described as calibrated confidence from a model, not as legal probability of identity.
6. Never lets lead-tier AI output be the basis of a top candidate without a visible `LEAD` label and a consistency verdict from M6.

### 5.9 Result record (`PlateResult`)

```json
{
  "track_id": "veh_17",
  "status": "READ_PARTIAL",
  "candidates": [
    {"text": "TN09AB4321", "score": 0.62, "char_margins": [0.9,0.9,0.8,0.8,0.7,0.6,0.3,0.4,0.8,0.9]},
    {"text": "TN09AB4821", "score": 0.21}
  ],
  "partial_pattern": "TN09AB4?21",
  "grammar_influence": {"differs_from_unconstrained": true, "positions": [7]},
  "frames_used": [212, 215, 219, 224],
  "route": "sequence_fusion",
  "m6_consistency": "CONSISTENT",
  "tier": "analysis",
  "human_confirmation": "required"
}
```

### 5.10 Validation (the most important part)

| Experiment | What it shows |
| --- | --- |
| Exact-match top-1 and top-5, and character error rate | Overall accuracy |
| Accuracy versus **plate pixel height** (for example 8, 12, 16, 24, 32 px) | The practical readability threshold, measured on your data |
| Accuracy versus number of fused frames | Value of M6 and sequence fusion |
| Day, night, infrared, rain splits | Condition-specific limits |
| Constrained versus unconstrained decoding | How much the grammar helps, and how often it hides an error |
| Calibration plot and expected calibration error | Whether confidences can be trusted |
| Non-standard plates (stickers, fancy fonts, dirt, missing plate) | Failure behaviour, correct `UNREADABLE` rate |
| Ambiguity test (8/B, 0/D and others at low resolution) | The system keeps both candidates instead of guessing |
| End-to-end: degraded night clip to ranked candidates | The demo |

Real-footage results are reported separately from synthetic results, and the report states which is which.

### 5.11 Edge cases, risks and privacy

| Case | Handling |
| --- | --- |
| Plate missing, covered or non-standard | `UNREADABLE` or `NON_STANDARD` with reason |
| Two-wheelers with two-line plates at an angle | Layout classifier, per-layout rectification |
| Stickers and decorative fonts | Lower confidence, show as risk |
| Dirty or damaged characters | Partial pattern output |
| Wrong vehicle association (plate from another track) | Plate-to-vehicle linking check and flagged uncertainty |
| Personal data | Plates are personal data. Role-based access, audit log of lookups, retention rules |
| Over-trust by investigators | Every result requires human confirmation, shown in the UI and the report |

### 5.12 Code layout and build order

```
m8_alpr/
  plate_grammar.py  state_codes.json  layout_classifier.py
  rectify.py  quality_gate.py  ocr_model.py  decode_constrained.py
  fuse_sequence.py  calibrate.py  vehicle_lookup.py  result.py
  ops_registry.py  eval.py  tests/
```

| Stage | Work | Priority |
| --- | --- | --- |
| 1 | Plate grammar, state codes, synthetic plate renderer, grammar unit tests | Must |
| 2 | Rectification, quality gate, OCR baseline on synthetic plates | Must |
| 3 | Constrained beam search, top-N, partial pattern, grammar-influence report | Must |
| 4 | Sequence fusion, integration with M7 tracks and M6 restored ROIs | Must |
| 5 | Calibration, accuracy-versus-height study, non-standard plate tests | Should |
| 6 | Fine-tuning on real data, lead-route comparison, vehicle lookup adapter | Should |

---

## 6. Combined Acceptance Matrix for M5 to M8

Each row must be proven by a test that runs on generated or supplied data. Targets are **placeholders to tune on real footage**, and every result is reported with its measured value.

| # | Criterion | Proof |
| --- | --- | --- |
| 1 | Every M5 to M8 operation registers in the M3 registry with determinism class, tier and Math Card | Registry test |
| 2 | Outputs of lead operations taint all descendants and are watermarked | Taint test with a lead stub in each module |
| 3 | M5 `temporal_denoise` raises SNR on static regions close to `10 * log10(N)` dB | Synthetic test |
| 4 | M5 does not create ghosting on moving objects beyond a stated threshold | Synthetic moving-object test |
| 5 | IR footage is detected and colour recovery is refused with a stated reason | IR clip test |
| 6 | M6 `multiframe_sr` beats bicubic on PSNR and SSIM with enough frames | Plate benchmark |
| 7 | M6 returns `INSUFFICIENT_INFORMATION` for few frames or poor registration | Failure-mode test |
| 8 | M6 consistency check rejects a wrong-kernel or wrong-registration output | Mutation and failure tests |
| 9 | Ambiguity test: evidentiary SR does not resolve 8 versus B, and the lead model result is flagged when inconsistent | Ambiguity test |
| 10 | M7 reports mAP, recall and HOTA per condition and flags `ENHANCEMENT_ONLY` detections | Evaluation report |
| 11 | M7 best-frame selection beats a random-frame baseline for downstream plate accuracy | A/B test |
| 12 | M8 grammar accepts valid Indian formats and rejects invalid ones (unit tests including BH series) | Grammar tests |
| 13 | M8 reports top-N, partial patterns and `grammar_influence` | Result-record test |
| 14 | M8 accuracy-versus-plate-height curve is produced and the unreadable threshold is stated | Study |
| 15 | M8 confidence calibration error is reported | Calibration test |
| 16 | End-to-end: degraded night clip leads to ranked candidates with a full M2 and M3 evidence trail and replay | Integration test |
| 17 | Every learned model has a weights hash, licence record and limitations card, and a wrong hash is refused | Registry test |

## 7. Risks to State Openly

- **Data is the main risk.** Public Indian plate and night-CCTV data is limited. Synthetic data gets the pipeline running, but real footage decides the true accuracy.
- **Small plates cannot be saved.** Below a certain pixel height, the correct output is `UNREADABLE`.
- **Model priors can mislead.** Both the grammar and OCR carry priors, which is why unconstrained reads, margins and calibration are reported.
- **Licences and legal access** (detector weights, face or OCR models, vehicle databases) need decisions from you.
- **Domain shift.** A model tuned on one camera type may drop on another, so results are reported per condition.
