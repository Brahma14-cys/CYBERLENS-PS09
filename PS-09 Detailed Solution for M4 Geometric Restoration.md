# PS-09: Detailed Solution for M4 Geometric Restoration

*Stabilization, deinterlacing, rolling-shutter and lens-geometry correction, and sub-pixel alignment for later fusion.*

## 1. Purpose and Boundaries

M4 fixes the **geometry** of the footage: it removes camera shake, handles interlacing, reduces rolling-shutter wobble, optionally corrects lens distortion, and produces precisely aligned frames. It does not change brightness, noise or detail (M5 and M6 do that).

M4 matters beyond appearance. Multi-frame super-resolution (M6), the most forensically valuable way to read a plate, only works if frames are aligned to a fraction of a pixel. A shaky pole camera makes every later step worse.

|  | Description |
| --- | --- |
| **Inputs** | Lossless working copy and frame index (M1), scan-type, stability and lens info (M1 triage), optional detections and tracks (M7) for masking and subject lock |
| **Outputs** | Per-frame transform table, stabilized or deinterlaced sequence (rendered on demand), validity masks, alignment maps and residuals for M6, a stabilization report |
| **Runs as** | Registered operations inside the M3 recipe engine; every step is logged and replayable |
| **Feeds** | M6 (alignment), M7 and M8 (steadier tracking and plates), M10 (consistent views), M11 (confidence), M12 (report) |

## 2. Problems M4 Solves and How They Hurt Investigations Today

| Problem | Effect on the investigation |
| --- | --- |
| Camera shake (wind, vibration, loose mounts, passing trucks) | Plates and faces wander across the frame, so manual zoom smears and frames cannot be combined |
| Interlacing combs (older analog-to-DVR systems) | Moving vehicles show comb teeth, plates look torn, and detectors misfire |
| Rolling-shutter wobble (CMOS cameras) | Straight poles bend, fast vehicles skew, and alignment fails because one frame is not one instant |
| Wide-angle lens distortion | Plates near the frame edge are curved and stretched, hurting OCR and measurements |
| No sub-pixel registration | Super-resolution cannot add real detail, so officers get blurry enlargements |
| Subject moving through frame | A plate is a few pixels wide and in a different position every frame, so it cannot be inspected steadily |

## 3. Forensic Design Principles for Geometry

Geometry operations **resample pixels**, which changes pixel values by interpolation. So M4 follows four rules:

1. **Single-resample rule.** All geometric corrections (deinterlace aside) are composed into **one transform per frame**, and each output pixel is interpolated **once from the original**. Stacking several resamples compounds blur and arguably alters evidence.
2. **Transforms are the evidence.** The primary stored artifact is the **table of transform matrices**, not the rendered video. The video can always be regenerated from the original plus the table.
3. **Estimate on a proxy, apply on the original.** Night footage is noisy, so motion can be estimated on a lightly denoised copy, but the final warp is applied to the original pixels, so denoising never leaks into the geometry step.
4. **Never fill in what was not seen.** Borders that appear after warping are marked invalid or cropped, never inpainted or generated.

**Two-stage determinism (honest about floating point):**

| Stage | Class | Why |
| --- | --- | --- |
| Estimating transforms (features, RANSAC, optical flow) | D1 | Floating-point and library differences can change results slightly |
| **Applying** stored transforms (warp, remap) | **D0** | Matrices are stored rounded to fixed precision (for example, 1/65536), and a reference fixed-point resampler renders them, so replay is bit-identical from the stored table |

Replay therefore uses the **stored** transform table. Re-estimating from scratch is also possible and is checked within a stated tolerance (for example, 0.05 px).

## 4. Pipeline

```
Working copy (M1)
  -> 1. Interlace detection and handling
  -> 2. Lens model (optional, only if calibration is known)
  -> 3. Motion estimation (global + local) on a proxy copy
  -> 4. Reliability check per frame
  -> 5. Path smoothing or reference registration
  -> 6. Rolling-shutter model (optional)
  -> 7. Compose one transform per frame
  -> 8. Render once from the original (fixed-point), with validity mask
  -> 9. Subject-locked views and alignment export (for M6)
  -> 10. Stabilization report
```

## 5. Step Details

### 5.1 Interlacing

**Detection:** compute a comb metric (energy of line-to-line differences between adjacent rows versus rows two apart) over moving regions. Detect field order (top or bottom field first) and telecine patterns from the metadata and the comb pattern. Progressive content is left alone.

**Options and forensic status:**

| Method | What it does | Status |
| --- | --- | --- |
| **Field separation** (each field becomes a half-height frame) | Keeps every captured line; nothing invented | **Preferred evidentiary option**, at half vertical resolution |
| Weave | Combines two fields into one frame | Fine for static scenes, combs on motion |
| Bob | Doubles frame rate by line-doubling each field | Simple, interpolated |
| yadif / bwdif (motion-adaptive) | Keeps lines in still areas, interpolates missing lines in moving areas | Deterministic (D0), but **synthesises lines**, so it is labelled "interpolated" in the report |

The system defaults to field separation for evidentiary analysis (and for plate reading on moving vehicles) and offers yadif/bwdif for viewing, labelled accordingly.

### 5.2 Lens distortion (optional)

- **Best case:** a checkerboard calibration captured from the actual camera (OpenCV `calibrateCamera`), giving intrinsics and distortion coefficients stored with the camera record.
- **Fallback:** a known or estimated radial model (for example, one or two radial coefficients) estimated from straight lines in the scene, always shown with its uncertainty.
- Distortion correction is folded into the **single transform** (as a remap), not a separate resample.
- Skipped when no reliable model exists, and the report says plates near the edges may remain curved.

### 5.3 Motion estimation

**Camera assumption.** Most CCTV cameras are *meant* to be static, so the true camera motion is shake, and the ideal result is every frame registered to one **reference frame**. PTZ and vehicle-mounted cameras are detected (large, persistent motion) and handled by smoothing only.

**Model hierarchy (chosen by model selection, to avoid overfitting):** translation, then similarity (translation, rotation, scale), then affine, then homography. A homography is exact for pure camera rotation (the typical pole-shake case) and for planar scenes such as a road surface. The simplest model whose residual is acceptable is used.

**Method A: Feature-based (default for textured scenes)**

1. Detect ORB or SIFT features (SIFT is available in mainline OpenCV).
2. Match with a ratio test and cross-check.
3. Estimate the transform with a robust estimator (RANSAC or MAGSAC++ via OpenCV USAC) with a **fixed random seed**.
4. **Mask out** regions that must not drive the estimate: moving objects (detections from M7 when available, otherwise a motion-consistency test), and the **burned-in timestamp overlay (OSD)**, which is static in screen space and would otherwise pull the estimate toward zero motion.

**Method B: Intensity-based (low texture, night)**

- Coarse-to-fine **ECC** (enhanced correlation coefficient) alignment, or phase correlation for translation. ECC maximises the normalised correlation between the reference image and the warped image over transform parameters *p*:

`rho(p) = < i_ref_bar , i_warp(p)_bar > / ( || i_ref_bar || * || i_warp(p)_bar || )`

(bars denote zero-mean images). ECC is robust to brightness change and gives sub-pixel accuracy.

**Method C: Dense optical flow (fallback and for local motion)**

- DIS or Farneback flow for evidentiary use; RAFT-style learned flow in the lead tier. Used for per-region motion (for example, rolling-shutter bands) rather than a single global model.

**Reliability checks (per frame, recorded):** inlier ratio, median reprojection residual in pixels, ECC correlation, and the fraction of the frame supporting the estimate. Frames that fail thresholds are marked **UNRELIABLE**: no warp is applied, they are excluded from fusion, and the report lists them. The system never guesses a transform silently.

**Other detections:** scene cuts or channel switches (histogram jump), duplicate frames (from M1's continuity report, skipped), and frame-time gaps (timing uses PTS, not frame number).

### 5.4 Path smoothing or reference registration

Let `T_t` be the estimated transform from frame *t* to the reference. The camera path is the cumulative product `P_t`.

- **Static camera (default): full stabilization.** Warp each frame to the reference: `W_t = T_t`. The background becomes fixed, which is ideal for fusion and for measuring.
- **Moving or PTZ camera: smoothing.** Low-pass the path (Gaussian window or Kalman filter, or an L1-optimal path) and apply the correction `C_t = P_smooth_t * inverse(P_t)`.
- Reference frame choice: the sharpest, best-exposed frame in the segment (from M1's triage), recorded in the recipe. A reference is re-chosen when overlap drops, and the segments are logged.
- Gaps in the path (unreliable or missing frames) are bridged for display only, and flagged.

### 5.5 Rolling shutter (optional)

**Model:** row *y* of a frame is exposed at time `t + y * (readout / H)`, where `readout` is the sensor's readout time. Fast camera shake therefore bends straight lines.

**Correction:** a per-row-block translation (or a mixture of homographies) estimated from dense flow, with the readout time taken from camera calibration or estimated by fitting. This reduces global wobble ("jello").

**Important limits, stated in every report:**

- It corrects **camera** wobble only. The skew of a **fast-moving vehicle** is real motion in the image and is **not** removed, because doing so would alter true shapes and any speed estimate.
- Without a reliable readout-time estimate the step is skipped, not guessed.

### 5.6 Composition and rendering

- Compose lens, stabilization and rolling-shutter terms into one transform (or a transform plus a small row-wise term) per frame.
- Render with a **reference fixed-point Lanczos** (or bicubic) resampler, once, from the original working copy, in 16-bit or float intermediate (never rounded to 8-bit between steps).
- **Borders:** produce a **validity mask** per frame. Display options are *crop to the common valid area* (records the crop percentage) or *keep the full canvas with masked borders*. No inpainting.
- Zoom is never applied silently. If a crop-and-zoom is used for viewing, it is a separate, labelled step.

### 5.7 Subject-locked stabilization (plate and face lock)

For reading a plate or studying a face, the **subject** should hold still, not the background.

1. Initialise from an M7 track box (or a user-selected region).
2. Track with ECC or a correlation tracker on the region (not only box centres), giving sub-pixel offsets per frame.
3. Build a transform per frame that registers the region to a reference crop (translation, scale and, for a vehicle turning, a similarity or homography of the plate plane).
4. Output a **locked crop sequence** plus its transform table and per-frame residuals.

This is the exact input M6 needs for multi-frame super-resolution, and M8 for plate rectification. Registration accuracy targets are **under 0.1 px** residual on suitable footage, and frames above a residual limit are excluded from fusion.

## 6. Math Card Summaries (shown in the UI and in reports)

**Homography estimation.** Points map as `x' ~ H x` (homogeneous coordinates, 3x3 matrix, 8 degrees of freedom). H is estimated from at least four point pairs (direct linear transform) and refined with robust estimation. *Assumes* pure camera rotation or a planar scene; *fails* with strong parallax or too few static features.

**Path smoothing.** `P_smooth = G_sigma * P` (low-pass); `C_t = P_smooth_t * inverse(P_t)`. Parameter: smoothing window. *Fails* when the true camera motion is deliberate.

**ECC alignment.** Maximise `rho(p)` above over the parameters of the chosen warp. *Fails* with large displacement (hence the pyramid) or when the frame is mostly dominated by moving objects.

**Rolling shutter.** Row time `t(y) = t0 + y * readout / H`. Row-wise displacement is fitted from flow. *Fails* without a readout estimate or with scene motion mistaken for camera motion.

**Deinterlacing.** Field separation keeps captured lines unchanged; motion-adaptive filters interpolate missing lines where motion is detected. The card states which lines are measured and which are computed.

## 7. M3 Operation Nodes (what gets registered)

| Operation | Determinism | Tier | Notes |
| --- | --- | --- | --- |
| `interlace_detect` | D0 | Evidentiary | Produces a report only |
| `field_separate` | D0 | Evidentiary | No invented lines |
| `deinterlace_yadif` / `bwdif` | D0 | Evidentiary, labelled "interpolated" | Pinned FFmpeg build |
| `estimate_global_motion` | D1 | Evidentiary | Output is the stored transform table; fixed seed, single thread |
| `estimate_subject_motion` | D1 | Evidentiary | ROI registration with residuals |
| `lens_undistort` | D0 given stored parameters | Evidentiary | Needs a calibration record |
| `rolling_shutter_correct` | D1 estimate, D0 apply | Evidentiary when calibrated | Skipped otherwise |
| `apply_transforms` | **D0** | Evidentiary | Fixed-point single-resample render from stored matrices |
| Learned stabilizers (DIFRINT-style, frame-synthesis methods) | D1 or D2 | **Lead** | They synthesise content; watermarked and taint-propagating |

**Example recipe fragment:**

```json
{
  "node_id": "n1", "operation": "estimate_global_motion", "op_version": "0.4.0",
  "params": {"model": "auto", "features": "SIFT", "estimator": "USAC_MAGSAC", "seed": 42,
             "mask_osd": true, "mask_moving": true, "proxy": "temporal_median_3"},
  "determinism_class": "D1", "tier": "evidentiary", "inputs": ["original"]
},
{
  "node_id": "n2", "operation": "apply_transforms", "op_version": "0.4.0",
  "params": {"transform_table_hash": "ab12...", "resampler": "lanczos3_fixedpoint",
             "matrix_precision": "1/65536", "border": "mask"},
  "determinism_class": "D0", "tier": "evidentiary", "inputs": ["n1"]
}
```

## 8. Data Contract

**Transform table (one row per frame):** frame ID, PTS, model type, 3x3 matrix (fixed-point), inlier ratio, residual (px), ECC score, status (`OK`, `UNRELIABLE`, `BRIDGED`, `SKIPPED`), reference frame ID, segment ID, rolling-shutter parameters (if used).

**Alignment API for M6:** `get_alignment(frame_ids, reference, roi)` returns transforms, per-frame residuals and validity masks, so fusion can weight or exclude frames.

**Stabilization report:** shake magnitude before and after (RMS displacement in px), jitter metric, percentage of frames unreliable, crop percentage, methods and parameters, and plain-language limits.

## 9. Edge Cases

| Case | Handling |
| --- | --- |
| Dark, low-texture night frames | ECC or phase correlation on a denoised proxy; mark unreliable when correlation is low |
| Large moving vehicles dominating the frame | Mask foreground using M7 or motion consistency; prefer static background regions |
| Burned-in OSD text | Always masked from motion estimation |
| Repetitive patterns (fences, tiles) | Ratio test, MAGSAC, and a prior favouring small motion |
| PTZ or panning camera | Detect and smooth only; no fixed reference |
| Scene cut or channel switch | Start a new segment and new reference |
| Duplicate or missing frames | Skip duplicates; use PTS for timing; bridge gaps for display only and flag |
| Rain, fog, glare | Lower reliability thresholds trigger UNRELIABLE; M5 runs first on a proxy |
| Camera shake **is** the evidence (for example, impact vibration) | Warn the investigator and keep the original available |
| Variable frame rate | Smoothing in time (PTS), not frame count |

## 10. Tiers and Honesty About Limits

- Stabilization **adds no new information**. It reduces interpolation-free misalignment and enables fusion.
- Any learned stabilizer or frame-synthesis method (it can invent in-between content) is **lead tier**, watermarked, and taints everything downstream.
- Stabilization changes the apparent motion of the scene. Speed or motion estimates must be based on the stored transform table, with the report stating that the camera was stabilized.
- Rolling-shutter correction and lens undistortion are only claimed when calibration exists.

## 11. Software Structure

```
m4_geometry/
  interlace.py          # detect, field_separate, yadif/bwdif wrappers
  lens.py               # calibration records, undistort maps
  motion_global.py      # features, ECC, USAC, model selection
  motion_local.py       # dense flow, rolling-shutter fitting
  reliability.py        # inlier/residual/ECC scoring, scene-cut detection
  trajectory.py         # reference registration, smoothing, Kalman
  compose.py            # one transform per frame, fixed-point matrices
  render.py             # reference fixed-point resampler, validity masks
  subject_lock.py       # ROI tracking and locked crops
  align_api.py          # alignment export for M6
  report.py             # stabilization report and math cards
  ops_registry.py       # registers operations in the M3 registry
```

**API:** `POST /recipes/{id}/nodes` with the M4 operations above; `GET /evidence/{id}/stabilization-report`; `GET /evidence/{id}/transforms`; `POST /subject-lock` (track ID or box in, locked crop and transforms out).

## 12. Tools

OpenCV (features, USAC, ECC, remap, calibration, optical flow), FFmpeg (yadif, bwdif, `separatefields`, pinned build), NumPy and SciPy (filters, fixed-point reference renderer, Kalman), scikit-image (metrics), Kornia (optional differentiable warps), NetworkX not needed here. Learned lead-tier options: RAFT for flow, DIFRINT or FuSta-style stabilizers. **Licence note:** FFmpeg's vid.stab filters depend on a GPL library, so check before shipping. OpenCV is Apache 2.0 in recent versions, and SIFT's patent has expired.

## 13. Validation and Acceptance Criteria

**Synthetic benchmark:** take stable clips, apply known random shake (translation, rotation, scale), known rolling-shutter skew and known interlacing, then compare against ground truth.

| Test | Pass condition (targets to tune on real data) |
| --- | --- |
| Registration accuracy | RMS error under 0.3 px on moderate shake, under 0.1 px for subject-locked plates on textured footage |
| Jitter reduction | At least 80 percent lower RMS frame-to-frame displacement on a static-camera test |
| Inter-frame transformation fidelity (mean PSNR between consecutive stabilized frames) | Higher than the unstabilized baseline |
| Failure honesty | Frames with no usable features are flagged UNRELIABLE, not warped |
| OSD masking | A clip with a static overlay and real shake is still stabilized correctly |
| Single-resample rule | The pipeline performs exactly one interpolation per output pixel (verified by tracing) |
| D0 replay | Applying the stored transform table in a fresh process gives bit-identical output hashes |
| Re-estimation tolerance | Re-estimating transforms gives matrices within the stated tolerance (for example, 0.05 px) |
| Interlace handling | Field separation retains every captured line; comb metric on field-separated output is near zero |
| Downstream value | Plate character error rate (M8) and super-resolution quality (M6) are measured with and without M4, and the report states the difference, including cases where M4 did not help |
| Moving-subject safety | Rolling-shutter correction is not applied to moving vehicles |

Public stabilization datasets (for example, DeepStab and the NUS stabilization set) are useful for generic robustness, but Indian night CCTV is different, so collect a small set of real shaky clips as well.

## 14. Build Plan

| Stage | Work | Priority |
| --- | --- | --- |
| 1 | Feature-based global motion (similarity or homography), reference registration, OSD masking | Must |
| 2 | Fixed-point `apply_transforms`, transform table, validity masks, M3 registration | Must |
| 3 | Reliability checks and the stabilization report | Must |
| 4 | Interlace detection and field separation, yadif/bwdif wrappers | Must |
| 5 | Subject-locked stabilization and the alignment API for M6 | Should |
| 6 | ECC fallback for low texture, smoothing for moving cameras | Should |
| 7 | Lens undistortion with calibration records | Nice to have |
| 8 | Rolling-shutter model, learned lead-tier stabilizers | Nice to have |

## 15. Risks and Limits (state openly)

- Heavily noisy, low-texture night footage may not support reliable motion estimation. The system flags frames rather than guessing.
- Stabilization cannot restore detail that was never captured, and interpolation slightly softens the image, which is why the single-resample rule exists.
- Homography assumptions break with strong parallax or independent motion across the whole frame.
- Rolling-shutter and lens corrections need calibration that police rarely have for a given camera, so they are optional and clearly labelled when used.
- Real-world gains must be measured on actual Indian CCTV clips, not assumed from benchmarks.
