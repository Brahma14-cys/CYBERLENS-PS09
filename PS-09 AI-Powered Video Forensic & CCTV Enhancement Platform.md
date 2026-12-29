# PS-09: AI-Powered Video Forensic & CCTV Enhancement Platform

*Module-wise problem breakdown and solution plan*

## 1. The Problem Statement in Plain Terms

CCTV footage recovered from crime scenes is often too degraded to identify a suspect or read a number plate. Investigators need a platform that can:

1. Stabilize shaky footage
2. Reduce digital noise
3. Enhance spatial resolution
4. Restore dark (night-vision) video
5. Detect objects
6. Read license plates (ALPR)
7. Enhance faces
8. Track people and vehicles across different cameras (Re-ID)
9. Keep a mathematically transparent, tamper-evident record so the result is acceptable in court
10. Avoid hallucinating biometric features (AI must not invent a face or a plate character)

The central tension: AI enhancement *adds* information the camera never captured, while forensics demands that evidence is never invented or altered. The platform must resolve this tension, not just run enhancement models.

**Real-world context (India):** In urban hit-and-run, robbery and hit-job cases, police struggle to extract readable plates or faces from night-vision commercial CCTV, which severely delays suspect identification.

## 2. Module Overview

| # | Module | Demand it covers |
| --- | --- | --- |
| M1 | Ingestion & Normalization | Footage from any DVR or camera |
| M2 | Evidence Integrity & Chain of Custody | SHA-256 frame hash chaining, raw evidence integrity |
| M3 | Non-Destructive Processing Engine | Overlay parameters, mathematical transparency |
| M4 | Geometric Restoration | Stabilize camera motion |
| M5 | Photometric Restoration | Reduce noise, restore dark video, weather |
| M6 | Detail Restoration | Motion blur, compression, resolution |
| M7 | Detection & Tracking | Detect objects |
| M8 | ALPR | Read license plates |
| M9 | Face Enhancement | Facial enhancement |
| M10 | Multi-Camera Re-ID | Track across non-overlapping feeds |
| M11 | Trust & Validation Layer | No hallucination, explainability |
| M12 | Forensic Reporting & Legal Compliance | Court presentation |
| M13 | Platform, Access Control & Deployment | Usability, security, compute |

---

## 3. Module Details

### M1: Ingestion & Normalization

**Problem it solves:** Footage arrives in proprietary DVR/NVR formats (Hikvision, Dahua, CP Plus and others) that ordinary players cannot open, with unreliable timestamps and inconsistent metadata.

**How this problem affects investigations now:**

- Officers lose days finding vendor software or a technician to open the files.
- Re-exporting through the DVR often re-compresses the video, destroying detail before analysis even starts.
- DVR clocks are frequently wrong or drifting, so events cannot be reliably placed on a timeline or matched across cameras.

**What we have to solve:**

- Open any common and proprietary format without altering the original file.
- Extract codec, GOP structure, bitrate, FPS, resolution, device info and creation time.
- Record a DVR clock offset (for example, from a photo of the DVR screen next to a real clock) as a stored correction parameter, never by editing the original.

**Approach:** FFmpeg and vendor SDK converters; a working copy is created and the original stays untouched; a metadata record is stored.

**Output:** Normalized working copy, metadata record, clock-offset parameter.

---

### M2: Evidence Integrity & Chain of Custody

**Problem it solves:** Any enhanced or handled footage can be challenged in court as tampered with, and there is usually no proof of who touched the evidence and when.

**How this problem affects investigations now:**

- Defense lawyers can argue the evidence was altered, leading to rejection or reduced weight.
- Case outcomes can hinge on paperwork rather than on what the footage shows.
- Without per-frame proof, deleted or reordered frames cannot be detected.

**What we have to solve:**

- Prove the original is unaltered from the moment of upload.
- Make any frame deletion, reordering or edit detectable.
- Attribute every action to a named user with a time.

**Approach:**

- Whole-file SHA-256 at upload, plus per-frame hash chaining: `H_n = SHA256(frame_n || H_(n-1) || timestamp_n)`. Changing one frame breaks every later hash.
- Anchor the chain root with an RFC 3161 trusted timestamp and an Ed25519 signature by the investigator.
- Write-once (WORM) storage for originals; append-only, hash-linked audit log.
- A standalone verifier script so a third party can re-check the chain without trusting our platform.

**Output:** Verifiable integrity manifest and a tamper-evident audit log.

---

### M3: Non-Destructive Processing Engine

**Problem it solves:** Conventional enhancement overwrites footage and cannot be explained or reproduced, so the result is a black box.

**How this problem affects investigations now:**

- A defense expert cannot reproduce the enhanced image, so its credibility collapses.
- Courts reject "the software did it" with no stated method.
- Investigators cannot go back to an earlier stage if an enhancement step was wrong.

**What we have to solve:**

- Store every enhancement as parameters over the untouched original (non-destructive overlay).
- Make every result exactly reproducible.
- Provide mathematical transparency: each algorithm's equations and assumptions must be documented.

**Approach:**

- Each step is a recipe entry: operation, algorithm, parameters, model version and weights hash, random seed, input hash, output hash, operator, timestamp.
- Pinned library versions and seeds, run in containers.
- A documentation card per algorithm, for example the degradation model `y = D(H x) + n` (blur H, downsampling D, noise n) and the formulation being solved.

**Output:** Versioned processing graph that regenerates any result from the original plus the recipe.

---

### M4: Geometric Restoration

**Problem it solves:** Camera shake, interlacing and rolling-shutter distortion make frames unstable and misaligned.

**How this problem affects investigations now:**

- Shaky footage makes plates and faces move around the frame, blurring any manual zoom.
- Frames cannot be aligned, which blocks multi-frame fusion, the most reliable way to recover real detail.
- Interlacing combs and skewed vehicles cause misreading of shapes and speed.

**What we have to solve:**

- Stabilize footage, ideally relative to the subject of interest.
- Remove interlacing and rolling-shutter skew.
- Produce accurately aligned frames for later fusion.

**Approach:** ORB/SIFT feature tracking, RANSAC homography, Kalman or low-pass trajectory smoothing, crop-aware warping, yadif/bwdif deinterlacing, rolling-shutter correction. Motion parameters are saved in the recipe.

**Output:** Stabilized, aligned sequence.

---

### M5: Photometric Restoration

**Problem it solves:** Noise, darkness, infrared washout, headlight glare and weather (rain, fog) hide detail.

**How this problem affects investigations now:**

- Night incidents are the most common and the least readable: plates are lost in IR glare and faces in noise.
- Investigators brighten footage manually, which amplifies noise and loses evidence.
- Rain and fog reduce contrast so much that vehicles are barely identifiable.

**What we have to solve:**

- Reduce noise without erasing real detail.
- Restore dark video and recover shadows and highlights.
- Handle IR mode honestly: color cannot be recovered, and the system must say so.
- Reduce haze, rain and glare.

**Approach:**

- Temporal denoising first (uses real data), then BM3D or learned video denoisers (FastDVDnet).
- Gamma, CLAHE and Retinex-based enhancement for the evidentiary tier; Zero-DCE or RetinexFormer for the lead tier.
- IR-mode detection, local tone mapping for glare, dark-channel dehazing, learned de-raining.

**Output:** Cleaned, brightened video with every operation logged.

---

### M6: Detail Restoration (Deblur & Super-Resolution)

**Problem it solves:** Motion blur, heavy compression artifacts and low resolution leave plates and faces at only a few dozen pixels.

**How this problem affects investigations now:**

- Plates blur into unreadable shapes, so a vehicle cannot be traced.
- Simple zoom or bicubic upscaling only makes pixels bigger without adding information.
- Blocking from low-bitrate DVR recording destroys fine detail permanently unless handled correctly.

**What we have to solve:**

- Remove blur using a measured degradation model rather than a guess.
- Reduce compression artifacts.
- Increase spatial resolution using real information from multiple frames, and clearly separate that from AI-generated detail.

**Approach:**

- Blur-kernel estimation (for example, from tracked velocity), then Richardson-Lucy or Wiener deconvolution.
- **Evidentiary tier:** multi-frame fusion, which aligns N frames and solves a MAP inverse problem with data-consistency, recovering true sub-pixel information.
- **Lead tier:** Real-ESRGAN, BasicVSR++ or diffusion super-resolution, always watermarked.
- Physics-informed check: the output, when re-degraded with the estimated camera model, must reproduce the observed frames; outputs that fail are rejected.

**Output:** High-resolution region of interest with a consistency score.

---

### M7: Detection & Tracking

**Problem it solves:** Hours of footage must be searched manually to find the relevant people and vehicles.

**How this problem affects investigations now:**

- Officers watch long recordings frame by frame, delaying leads by days.
- Small, distant or partly hidden objects are missed.
- There is no way to automatically pick the clearest view of a vehicle or person.

**What we have to solve:**

- Detect persons, cars, two-wheelers, autos, trucks and helmets in Indian traffic conditions.
- Maintain persistent identities over time.
- Ensure enhancement cannot create false detections.

**Approach:** YOLO-family detectors fine-tuned on Indian traffic, ByteTrack for tracking, detection run on both original and enhanced footage with both results logged, and best-quality frame selection per track.

**Output:** Tracks with boxes, confidence and best frames, feeding M6, M8, M9 and M10.

---

### M8: ALPR (License Plate Recognition)

**Problem it solves:** Plates are unreadable in night, blurred and low-resolution footage, and Indian plates are highly varied.

**How this problem affects investigations now:**

- In hit-and-run cases the plate is often the only identifier, and failure to read it can stall the entire case.
- Officers guess characters by eye, risking wrong suspects.
- Generic ALPR fails on HSRP versus old plates, two-line two-wheeler plates, regional scripts, stickers, dirt and fonts.

**What we have to solve:**

- Read plates from degraded night footage.
- Support the diversity of Indian plates.
- Never present a single guess as certain, and never let a model invent characters.

**Approach:**

1. Detect the plate and rectify perspective.
2. Pick the sharpest frames and fuse them (M6).
3. OCR (PARSeq or CRNN) fine-tuned on Indian plates.
4. Validate against Indian format (state code, RTO code, series, number) and correct likely confusions such as 8/B, 0/O, 1/I, 5/S.
5. Output the top-N candidates with per-character confidence.
6. For partial reads, output a pattern like `TN 09 ?? 4?21` for database search.

**Output:** Ranked plate hypotheses and partial-plate search.

---

### M9: Face Enhancement

**Problem it solves:** Faces are too small, blurred or noisy to be useful, and generative models can invent a face that is not the suspect.

**How this problem affects investigations now:**

- Perpetrator faces from night CCTV are rarely usable, delaying identification.
- Generative "beautification" tools produce confident but fabricated faces, which can point at an innocent person.
- Face models can perform worse on darker Indian skin tones and poor lighting, causing biased errors.

**What we have to solve:**

- Improve faces without hallucinating biometric features.
- Keep real information separate from generated information.
- Test and report bias.

**Approach:**

- **Evidentiary tier:** best-frame selection (pose, sharpness), alignment, multi-frame fusion, denoise and deblur only. No identity-generating priors.
- **Lead tier:** generative restoration, watermarked "AI-RECONSTRUCTED, NOT FOR IDENTIFICATION".
- Face matching outputs similarity scores with documented error rates, always as a lead for human review.
- Bias testing across skin tones, lighting and age groups.

**Output:** Aligned best-quality face crops with a quality score and a tier label.

---

### M10: Multi-Camera Re-ID

**Problem it solves:** A suspect's route across several non-overlapping cameras with different resolutions, color profiles and clocks cannot be followed manually.

**How this problem affects investigations now:**

- Reconstructing an escape route requires officers to review each camera separately and match people by eye.
- Inconsistent clocks and colors cause missed or false links.
- The vehicle may be unreadable at one camera but clear at another, and that connection is lost.

**What we have to solve:**

- Link the same person or vehicle across different cameras.
- Reject impossible matches.
- Present results as leads, not proof.

**Approach:**

- Appearance embeddings: OSNet or TransReID for persons, VeRi-style models for vehicles (type, color, damage, stickers), searched with FAISS.
- Spatio-temporal filtering using a camera graph (distances and travel times).
- Clock-offset correction from M1 and cross-camera color normalization.

**Output:** Ranked match list, cross-camera timeline and map view, each link needing human confirmation.

---

### M11: Trust & Validation Layer

**Problem it solves:** Enhancement AI can produce sharp but false detail, and outputs have no stated reliability.

**How this problem affects investigations now:**

- A plausible but wrong plate or face can cause a wrongful arrest or let the real culprit go.
- Courts cannot weigh evidence whose error rates are unknown.
- Investigators cannot tell which pixels are real and which are guessed.

**What we have to solve:**

- Prevent hallucinated evidence from entering the court record.
- Make reliability measurable and visible.
- Keep a human responsible for every identification.

**Approach:**

- Two tiers: Evidentiary (deterministic and measurable) and Lead (AI-generated, watermarked, excluded from the report by default).
- Uncertainty maps from multiple seeds or ensembles, flagging regions where outputs disagree.
- Re-degradation (data-consistency) check from M6.
- Benchmarking on synthetically degraded footage with known ground truth: PSNR/SSIM, plate exact-match, character error rate and face-verification accuracy before and after enhancement. If enhancement does not help, the system reports that.
- A human-in-the-loop approval gate.

**Output:** Tier labels, uncertainty maps, validation scores and an approval record.

---

### M12: Forensic Reporting & Legal Compliance

**Problem it solves:** Technical results are hard to present in court and need a formal certificate and verifiable documentation.

**How this problem affects investigations now:**

- Reports are assembled by hand, are inconsistent and are easy to challenge.
- Missing certification (Section 63, Bharatiya Sakshya Adhiniyam 2023) can make electronic evidence inadmissible.
- The defense cannot verify the analysis independently.

**What we have to solve:**

- Generate a complete, court-ready report automatically.
- Support the Section 63 BSA certificate requirement.
- Let a third party verify everything.

**Approach:** A signed PDF containing the original hash and chain verification result, the full recipe, before and after frames with tier labels, confidence scores, error rates and limitations, the certificate template and the chain-of-custody log. A verification bundle (hashes, recipe, verifier script) is exported for the defense expert.

**Output:** Signed report and verification bundle.

---

### M13: Platform, Access Control & Deployment

**Problem it solves:** Police units need a usable, secure and deployable system, but lack GPUs and handle highly sensitive footage.

**How this problem affects investigations now:**

- Heavy AI tools are inaccessible to ordinary police stations.
- Footage is passed around on pen drives and messaging apps, risking leaks and tampering.
- Slow processing delays time-critical cases.

**What we have to solve:**

- Provide an interface that non-technical officers can use.
- Protect sensitive footage and restrict access.
- Run heavy models without local GPUs.

**Approach:**

- Web UI with a frame-by-frame viewer, before/after slider, ROI selection, processing timeline and case management.
- Role-based access (investigator, reviewer, admin), MFA, encryption at rest and in transit, per-case isolation.
- Docker deployment with an on-prem GPU server option for data sovereignty, a job queue, heavy models run only on selected ROIs and keyframes, a fast preview mode and a full-quality pass for the final report.

**Output:** Secure, deployable platform.

---

## 4. End-to-End Workflow

Upload, then M1 normalize, then M2 hash and lock the original. Next M4 stabilize, M5 denoise and brighten, M6 deblur and super-resolve (all logged by M3). Then M7 detect and track, M8 plates and M9 faces, and M10 cross-camera Re-ID. M11 validates and tiers the results, a human reviews, and M12 produces the signed report and Section 63 certificate. M13 runs underneath the whole flow.

## 5. Coverage Check: Every Part of the Problem Statement

| Requirement in the problem statement | Module(s) | Status |
| --- | --- | --- |
| Low resolution | M6 | Covered |
| Poor ambient lighting | M5 | Covered |
| Motion blur | M6 | Covered |
| Weather interference | M5 | Covered |
| Extreme compression | M6 | Covered |
| Stabilize camera motion | M4 | Covered |
| Reduce digital noise | M5 | Covered |
| Enhance spatial resolution | M6 | Covered |
| Restore dark video | M5 | Covered |
| Detect objects | M7 | Covered |
| Read license plates (ALPR) | M8 | Covered |
| Facial enhancement | M9 | Covered |
| Strict mathematical transparency | M3 | Covered |
| Raw visual evidence integrity | M2 | Covered |
| Court presentation | M12 | Covered |
| Physics-informed super-resolution AI (CNN and diffusion) | M6 | Covered |
| License plate super-resolution | M6, M8 | Covered |
| Facial unblurring without hallucination | M9, M11 | Covered |
| Multi-camera Re-ID of persons and vehicles across non-overlapping feeds | M10 | Covered |
| Frame-by-frame SHA-256 hash chaining | M2 | Covered |
| Enhancements as non-destructive overlay parameters over untampered original | M3 | Covered |
| Night-vision commercial CCTV in Indian cities | M1, M5, M8, M13 | Covered |
| Delay in suspect identification | M7, M8, M10 | Covered |

Every stated demand, technology and real-world pain point maps to at least one module, and the two cross-cutting concerns (hallucination control and legal defensibility) have their own dedicated modules (M11 and M12) rather than being left implicit.

## 6. Priority and Build Order

| Phase | Modules | Outcome |
| --- | --- | --- |
| 1. Foundation | M1, M2, M3 | Tamper-evident, reproducible pipeline |
| 2. Restoration | M4, M5, M6 | Visible quality improvement |
| 3. Intelligence | M7, M8 | Plates read from degraded night footage |
| 4. Trust | M11, M12 | Court-ready output |
| 5. Extended | M9, M10, M13 polish | Faces, cross-camera tracking, deployment |

Non-negotiable modules for the core story: M2, M3, M8, M11 and M12.

---

## 7. Detailed Solution: M1 Ingestion & Normalization

### 7.1 Purpose and boundaries

M1 is the front door of the platform. Its job is to take whatever the police physically recovered (a DVR hard disk, a pen drive export, a phone recording of a screen, a cloud download) and turn it into two things: (a) the **untouched original**, preserved exactly, and (b) a **normalized working copy** that every later module can read, with a complete **metadata and timeline record**.

M1 never improves the picture. It does not denoise, resize, crop, brighten or re-encode lossily. Every decision M1 makes is about *access* and *accuracy of metadata*, not *appearance*.

|  | Description |
| --- | --- |
| **Inputs** | Disk images, native DVR/NVR exports, standard video files, screen-recordings, reference photos of the DVR clock, an acquisition form |
| **Outputs** | Original (handed to M2 for hashing and locking), lossless working copy, stream/metadata record, timeline-correction parameters, frame-continuity report, quality-triage report |
| **Consumes** | Nothing from other modules |
| **Feeds** | M2 (original and hashes), M3 (working copy), M4 to M6 (GOP and quality hints), M10 (clock offsets) |

### 7.2 The six problems M1 must solve

1. **Unknown or proprietary formats.** Many Indian CCTV systems (Hikvision, Dahua and its many OEM brands such as CP Plus, plus smaller local brands) export vendor-specific containers or raw bitstreams that generic players cannot open.
2. **Silent quality loss during export.** Re-exporting through the DVR menu or a vendor player often transcodes the video, discarding detail before the analysis starts.
3. **Untrustworthy timestamps.** Cheap DVR clocks are often wrong, drift, or reset after power cuts. The on-screen overlay, the container timestamp and real time can all disagree.
4. **Hidden gaps and irregular frames.** Motion-triggered recording, dropped frames and variable frame rate create gaps that distort timelines and break multi-frame processing.
5. **Incomplete metadata.** Colour space, pixel aspect ratio, interlacing and camera identity are frequently missing or wrong.
6. **Unsafe tooling.** Vendor converters are unvetted Windows executables, and running them on a police workstation is a security and tampering risk.

### 7.3 Step 1: Acquisition guidance (before the software is even used)

The best enhancement result starts at the source. M1 includes a short **acquisition wizard and checklist** shown to the officer, because the most common quality loss happens at this step.

**Preferred order of acquisition (best to worst):**

| Rank | Method | Why |
| --- | --- | --- |
| 1 | Forensic image of the DVR hard disk (through a hardware write-blocker) | Preserves everything, including deleted or overwritten-in-progress segments and system logs |
| 2 | Native export of the original recorded streams (the vendor's "backup" in original format) | Preserves the original compression, no re-encoding |
| 3 | Export to standard MP4/AVI by the DVR | May re-encode, but is usually acceptable if the bitrate is not reduced |
| 4 | Screen recording of the vendor player | Last resort; heavily degraded; flagged as such in the report |

**The wizard collects (mandatory fields):**

- Case number, FIR number, officer name and rank, date and place of seizure
- Device make, model, serial number, firmware version, number of channels
- Camera identity and location for each channel (name, address, GPS coordinates, mounting height, field-of-view direction)
- Photo of the DVR/NVR, its label and its seal (if sealed)
- **Clock reference photo or video** (see 7.7)
- Acquisition method used and the tool and version used

If rank 1 or 2 is not available, the wizard warns the investigator that quality may already be reduced and records the downgrade in the evidence record.

### 7.4 Step 2: Format identification

The system must not trust file extensions. It identifies the content in layers:

1. **Signature (magic bytes) detection** with libmagic and custom signatures for known vendor headers (for example, the `.dav` container used by Dahua-style systems and vendor-wrapped program streams).
2. **Container probing** with `ffprobe` and MediaInfo to list streams, codecs, profile and level, resolution, frame rate, bitrate, and audio.
3. **Raw bitstream probing** when the container is unrecognised: scan for H.264 (NAL start codes `00 00 01` / `00 00 00 01`, SPS/PPS) and H.265 (VPS/SPS/PPS) patterns, and try demuxing as raw `h264` or `hevc`.
4. **Vendor identification** by header strings, structure and the acquisition form (make and model), which selects the correct converter.
5. **Confidence result:** `identified / partially identified / unknown`, with the evidence for the decision stored.

If identification fails, the case is not abandoned. The file goes to a "manual analysis" queue with a hex-level report so a forensic analyst can supply a parser.

### 7.5 Step 3: Decoding strategy (a four-tier fallback)

The platform tries the least invasive method first and records which tier succeeded.

| Tier | Method | When used | Quality impact |
| --- | --- | --- | --- |
| **A** | Direct FFmpeg demux and decode | Standard MP4, AVI, MKV, TS and most raw H.264/H.265 | None |
| **B** | FFmpeg with forced raw-stream demux and timestamp reconstruction | Raw streams with missing or broken timestamps | None (timestamps are synthesised and flagged) |
| **C** | Vendor SDK or converter run inside an isolated sandbox | Proprietary containers (for example `.dav`-style or encrypted vendor formats) | Prefer a *remux* option (copy the stream into MP4 without re-encoding). Log if the vendor tool transcoded. |
| **D** | Screen capture of the vendor player | Only when A to C fail | Significant loss; flagged "degraded acquisition" in every report |

**Critical rule: remux, do not re-encode.** Where possible, the video bitstream is copied unchanged into a standard container (`ffmpeg -c copy`). This keeps the original compression artifacts, which later modules need in order to model the degradation correctly. Where a vendor tool re-encodes the video without an option to avoid it, M1 records that this happened.

**Sandboxing vendor tools (security):**

- Run in a disposable container or VM with no network access, a read-only mount of the evidence and a separate write area.
- Scan with antivirus and log the hash of the converter itself.
- Destroy the sandbox after the run. Log the tool name, version and command line in the audit trail.

### 7.6 Step 4: Metadata extraction

M1 builds a structured **Stream Record** for every channel and file. Fields below are examples of what is stored.

| Group | Fields |
| --- | --- |
| File | Name, size, container, creation/modification times from the file system, path on source media |
| Video | Codec, profile, level, resolution, display aspect ratio and sample aspect ratio, frame rate (nominal and measured), scan type (progressive/interlaced), bit depth, chroma format, colour primaries/transfer/matrix flags (often missing) |
| Compression | Average and peak bitrate, GOP length and structure (I/P/B pattern), quantiser (QP) statistics, presence of deblocking, rate-control mode if visible |
| Timing | PTS/DTS per packet, time base, first and last timestamp, duration, variable-frame-rate flag |
| Audio | Codec, sample rate, channels, duration (preserved and hashed, even if not used) |
| Device | Make, model, firmware, channel number, camera name, location (from the form and any embedded text) |
| Provenance | Acquisition method, tool and version, operator, time, source device serial |

**Why GOP and QP data matter:** Super-resolution and deblocking (M6) work much better when they know the compression structure, for example which frames are keyframes (best quality) and which are heavily predicted. M1 extracts and stores this per frame instead of throwing it away.

**Multiple streams per camera.** Many DVRs record a high-resolution **main stream** and a low-resolution **sub-stream**. M1 detects both, prefers the main stream, and keeps the sub-stream for reference (it can help with timeline alignment).

### 7.7 Step 5: Timeline reconstruction and clock correction

This is the most important and most error-prone part of M1. There are three "clocks" and they can all disagree:

1. **Container/stream timestamps** (PTS/DTS), which are relative time inside the file.
2. **On-screen display (OSD) timestamp**, the burned-in date and time overlay, which reflects the DVR clock.
3. **True time** (real wall-clock time, in IST).

**Procedure:**

**a) Read the OSD timestamp.** Sample frames at intervals, crop the OSD region (the user marks it once per camera), and read it with OCR (Tesseract or PaddleOCR with a digits-only whitelist and format validation such as `DD-MM-YYYY HH:MM:SS`). Compare the OSD against the stream timeline to check consistency and detect clock jumps (for example, from a power cut or manual time change). If the OSD is unreadable, fall back to file-system and container times and mark confidence as low.

**b) Measure the DVR clock error.** At acquisition, the officer records a short video or photo showing the **DVR screen displaying its live time alongside a trusted time source** (a phone with network time, or an official time display). From this, the system computes:

`offset = T_true − T_dvr` (measured at reference moment `t0`)

If a second reference exists (for example, a second visit days later, or a known event in the footage such as a clock tower or a timestamped transaction), the system also estimates **drift**:

`drift = (offset_2 − offset_1) / (T_dvr2 − T_dvr1)`

**c) Apply the correction as a parameter.**

`T_true(t) = T_dvr(t) + offset + drift × (T_dvr(t) − t0)`

- The correction is stored in the metadata record and applied only in the *timeline and presentation layer*. The original timestamps are never rewritten.
- An **uncertainty bound** (for example, ±2 s) is stored with the correction and shown wherever times are displayed, because evidence presented with false precision is easily attacked.
- All times are stored in UTC and displayed in IST (India has no daylight saving, which removes one common source of error).

**d) Handle discontinuities.** If the OSD jumps (for example, a power failure reset the clock), the timeline is split into **segments**, each with its own offset, and the report states this explicitly.

**e) Cross-camera synchronisation (for M10).** Each camera gets its own offset. Where possible, the system refines relative offsets using a shared visible event (a vehicle passing between two cameras with overlapping coverage, a light switching on). This improves Re-ID accuracy later.

### 7.8 Step 6: Frame-continuity analysis

M1 scans the packet and frame sequence and produces a **continuity report**:

- Missing intervals (gaps larger than expected frame spacing), with start/end times
- Duplicate frames (identical content repeated by the DVR to fill gaps)
- Measured versus nominal frame rate, and variable-frame-rate detection
- Motion-triggered recording segments (long gaps between active periods)
- Corrupt or undecodable packets, with their positions
- Keyframe interval irregularities

**Why this matters for investigations:** an apparent "missing 40 seconds" can be innocent (motion-triggered recording) or suspicious (deletion). The report states what is observable and avoids concluding intent. M2's frame chain later proves that nothing was removed *after* acquisition.

### 7.9 Step 7: Normalization into a working copy

The working copy is built so that every downstream module reads the same predictable format.

| Property | Rule | Reason |
| --- | --- | --- |
| Container | MKV or MOV with the original stream copied unchanged ("mezzanine"), plus a **lossless decoded intermediate** | Keeps the evidence-grade stream and a fast-to-process version |
| Lossless intermediate | FFV1 (video) or a PNG/TIFF frame sequence, in the decoder's native pixel format | No further loss; widely supported |
| Resolution | **Unchanged** | No resizing in M1 |
| Frame rate | Unchanged; variable frame rate recorded with each frame's original PTS | Preserves timing |
| Colour | Original colour matrix and range preserved. Where flags are missing, an assumption is used (BT.601 for standard-definition, BT.709 for high-definition) and **logged as an assumption** | Avoids silent colour shifts |
| Interlacing | Detected and **flagged**; deinterlacing is deferred to M4 | Keeps M1 non-destructive |
| Pixel aspect ratio | Stored as metadata, not baked into the pixels | Preserves geometry honestly |
| Audio | Copied and hashed | May be relevant evidence |
| Frame index | Every frame gets a stable ID (`camera/segment/frame_number`) used by every later module | Needed for hash chains and recipes |

A deterministic decoder version (for example, a pinned FFmpeg build inside a container) is used so the same input always yields bit-identical frames, which is what lets M2 and M3 verify results later.

### 7.10 Step 8: Quality triage

After decoding, M1 runs quick, cheap measurements on sampled frames and produces a **Quality Triage Report** that guides the investigator and sets sensible defaults for M4 to M6:

| Measurement | Method | Used for |
| --- | --- | --- |
| Brightness and contrast | Histogram statistics | Suggest low-light handling (M5) |
| IR mode detection | Near-zero colour saturation plus IR illumination pattern | Disable colour-recovery expectations; tell the user colour is unrecoverable |
| Noise level | Estimated from flat regions (MAD of high-pass residual) | Denoiser strength (M5) |
| Sharpness / blur | Variance of the Laplacian, edge spread | Deblur suitability (M6) |
| Blocking | Boundary discontinuity at 8x8/16x16 block edges | Compression artifact removal (M6) |
| Effective resolution | Ratio of bitrate to pixels, plus spectral cut-off | Realistic expectations for super-resolution |
| Stability | Global motion estimate between frames | Stabilisation need (M4) |
| Scene activity | Frame differencing | Find relevant time windows |

The report states plainly what is achievable, for example: *"Estimated plate height is 11 px at best; a reliable read is unlikely without multi-frame fusion."* Honest expectations are part of the platform's credibility.

### 7.11 Architecture and data model

```
Upload / Acquisition Wizard
   -> Intake Service (receives file, hands bytes to M2 for hashing FIRST)
   -> Format Identifier
   -> Decoder Orchestrator (Tier A -> B -> C -> D)
        \-> Sandbox runner for vendor tools
   -> Metadata Extractor (ffprobe, MediaInfo, GOP/QP parser)
   -> Timeline Service (OSD OCR, offset and drift, segments)
   -> Continuity Analyzer
   -> Normalizer (working copy, frame index)
   -> Quality Triage
   -> Evidence Record (database) + working copy (object store)
```

**Key entities:**

| Entity | Main fields |
| --- | --- |
| `evidence_item` | id, case\_id, source description, acquisition method, original\_sha256 (from M2), status |
| `stream` | id, evidence\_id, camera\_id, codec, resolution, fps, scan\_type, colour flags, tier\_used |
| `frame_index` | stream\_id, frame\_no, pts, packet\_offset, frame\_type (I/P/B), qp\_avg, osd\_time |
| `clock_correction` | camera\_id, segment\_id, offset\_s, drift\_ppm, uncertainty\_s, method, reference\_media\_id |
| `continuity_event` | stream\_id, type (gap/duplicate/corrupt), start, end |
| `triage_report` | stream\_id, metrics, recommendations |

**Example stored correction record:**

```json
{
  "camera_id": "CAM-07",
  "segment": 1,
  "offset_seconds": 312.4,
  "drift_ppm": 18.0,
  "uncertainty_seconds": 2.0,
  "reference": "photo_dvr_clock_0042.jpg",
  "method": "dvr_screen_vs_ntp_phone",
  "operator": "SI_Sharma",
  "recorded_at": "2026-11-17T10:42:00Z"
}
```

**Interfaces:**

- `POST /evidence` starts intake, and the first action is always a call to M2 to hash and lock the original.
- `GET /evidence/{id}/streams` returns Stream Records.
- `POST /camera/{id}/clock-reference` adds a reference and recomputes the offset.
- `GET /evidence/{id}/continuity` and `GET /evidence/{id}/triage` return the reports.

### 7.12 Edge cases and how M1 handles them

| Case | Handling |
| --- | --- |
| Truncated or partly corrupted file | Decode what is valid, mark the damaged range, never fill the gap silently |
| Footage recovered from a disk with deleted or overwritten segments | Work from the forensic disk image and carve H.264/H.265 streams by NAL signature; mark carved segments with reduced provenance confidence |
| Encrypted or password-protected DVR export | Request the key or password from the owner or manufacturer under legal process; do not attempt to bypass encryption inside the platform |
| Multi-channel export in one file | Split into one stream record per channel |
| Fisheye or wide-angle camera | Record lens type; geometric correction is a separate, logged step in M4 |
| Footage from a mobile phone or screen recording | Flag as secondary evidence and capture the device details |
| Time zone mismatch (UTC versus IST) | Store UTC, display IST, log the assumption |
| Cloud-service downloads (for example, from a shop's cloud camera) | Record URL, account and download time; these are typically already re-compressed, and the system notes it |

### 7.13 Validation and acceptance criteria

| Test | Pass condition |
| --- | --- |
| Format coverage | Files from at least 5 DVR brands and 3 raw-stream variants open successfully or are routed to a documented fallback |
| No hidden re-encode | For Tier A and B, remuxed stream hash equals the source stream hash (packet-level) |
| Bit-exact reproducibility | Decoding the same file twice produces identical frame hashes |
| OSD reading accuracy | At least 98% of sampled timestamps read correctly on a test set; unreadable ones are reported, not guessed |
| Clock correction | Applying the stored offset on a test clip with known truth gives the expected time within the stated uncertainty |
| Continuity detection | Synthetic gaps, duplicates and corrupt packets inserted into a clip are all reported |
| Sandbox isolation | A vendor tool cannot reach the network or write to the evidence mount |

### 7.14 Tools and libraries

FFmpeg and ffprobe, PyAV, MediaInfo, libmagic, OpenCV, Tesseract or PaddleOCR (for OSD), NumPy/SciPy for metrics, Docker or Firecracker-style microVMs for the sandbox, FastAPI and Celery or RQ for the job queue, PostgreSQL for records, MinIO or S3 for storage.

### 7.15 Build plan

| Stage | Work | Priority |
| --- | --- | --- |
| 1 | FFmpeg-based ingestion for standard formats, ffprobe metadata, frame index | Must |
| 2 | Hand-off to M2 so hashing happens before anything else | Must |
| 3 | Lossless working copy, deterministic container | Must |
| 4 | OSD OCR, manual clock offset entry, timeline display | Must |
| 5 | Continuity analysis and quality triage report | Should |
| 6 | Raw-stream identification and vendor converter sandbox | Should |
| 7 | Drift estimation, multi-segment clocks, disk-image carving | Nice to have |

### 7.16 Risks and limits (state these openly)

- Some proprietary formats cannot be decoded without the vendor's tools or keys. The platform documents this instead of guessing.
- If the DVR has already re-encoded or reduced the footage, no software can recover what was lost; M1 flags the loss rather than hiding it.
- Clock correction depends on a good reference. Without one, times are reported as "as recorded by device, unverified".

---

## 8. Detailed Solution: M2 Evidence Integrity & Chain of Custody

### 8.1 Purpose and boundaries

M2 answers one question that a defense lawyer will always ask: **"How do we know this footage, and everything you did to it, is exactly what was recovered, and that nothing was added, removed or reordered?"**

M2 makes that provable with mathematics and signatures rather than with trust in the police, the vendor or our platform.

|  | Description |
| --- | --- |
| **Inputs** | The original bytes (from M1's intake), user identities, every later action in the system |
| **Outputs** | Integrity manifest (hashes, frame chain, Merkle root), signatures, trusted timestamps, locked original in write-once storage, tamper-evident audit log, a standalone verifier |
| **Feeds** | M3 (parent hashes for derived artifacts), M11 (integrity status), M12 (verification section of the report, Section 63 certificate hash values) |

**What M2 proves, and what it does not.** M2 proves the data has not changed *since the moment it was hashed*. It cannot prove that the DVR itself recorded the truth. Source authenticity (for example, a DVR clock being wrong, or a camera being tampered with) is a separate question handled by M1's metadata and a forensic examiner. The platform states this limit openly in every report.

### 8.2 Threat model: what M2 defends against

| # | Threat | Example | Defence in M2 |
| --- | --- | --- | --- |
| T1 | Modifying content of the original | Altering a pixel region to remove a face | File hash, packet hashes, frame chain |
| T2 | Deleting frames | Cutting out the seconds showing a suspect | Chain break plus frame count and index check |
| T3 | Inserting or duplicating frames | Splicing in another clip | Chain break |
| T4 | Reordering frames | Shuffling to change the sequence of events | Chain break (order is bound into each link) |
| T5 | Replacing the whole file | Swapping in a different recording | File hash mismatch against the signed manifest |
| T6 | Recomputing the entire chain after tampering | A skilled insider rebuilds all hashes | Signature, trusted timestamp, external anchor, WORM storage |
| T7 | Backdating | Claiming the file existed earlier than it did | RFC 3161 trusted timestamp from an independent authority |
| T8 | Editing the audit log | Erasing the record of who accessed the file | Hash-linked append-only log, signed checkpoints, anchored |
| T9 | Impersonation | Acting under another officer's name | Per-user keys, MFA, signed actions |
| T10 | Silent corruption | Disk bit-rot over years | Verify-on-read, scheduled scrubbing, replicated copies |
| T11 | Platform-operator tampering | An admin changes the stored original | Admins cannot delete or overwrite (compliance-mode object lock); independent verifier |
| T12 | False claim that the evidence was tampered | Defense alleges alteration | Independently verifiable proof the other way |

### 8.3 Design principles

1. **Hash first.** Hashing is the very first operation on the bytes, before any other processing.
2. **Hash the raw, not just the derived.** The compressed packets are the true original data, independent of any decoder.
3. **Standard primitives only.** SHA-256, Ed25519 (or RSA/ECDSA under a recognised certificate), RFC 3161. Nothing home-made, because courts and experts accept what they can look up.
4. **Independent verification.** A third party must be able to verify with a small script and no access to our servers.
5. **Append-only everywhere.** Nothing is overwritten, whether data, manifests or logs. Corrections are new entries that reference the old ones.
6. **Separation of duties.** The person who acquires, the person who analyses and the person who administers the system are different roles with different keys.

### 8.4 Layer A: File-level hashing at intake

**What is hashed:** the entire byte stream of every acquired object: the disk image (if any), each exported file, the reference photos, and the acquisition form.

**How:**

- Streaming SHA-256 computed as the data arrives, so the file is never processed before it is hashed.
- When the source is a physical drive, a **hardware write-blocker** is used and the drive's own hash is computed and recorded in the acquisition form. The platform stores the hash the officer computed on site and compares it to the hash computed on upload. A mismatch means the file changed in transit and raises an alert.
- A **second hash algorithm** (SHA-512 or SHA3-256) is stored alongside SHA-256 for algorithm agility. If SHA-256 were ever weakened, the second hash would still bind the file. MD5 and SHA-1 may be recorded *in addition* only for compatibility with older forensic tools and forms, but are never the basis of verification.

**Output record (example):**

```json
{
  "evidence_id": "EV-2026-000412",
  "file_name": "CAM07_20261115_2200.dav",
  "size_bytes": 1893421056,
  "sha256": "9f2c...e1a7",
  "sha3_256": "41bd...0c9e",
  "received_at_utc": "2026-11-17T05:12:08Z",
  "received_by": "SI_Sharma",
  "source_hash_declared_by_officer": "9f2c...e1a7",
  "source_hash_match": true
}
```

### 8.5 Layer B: Packet-level and frame-level hashing

A single file hash proves the file is unchanged, but it cannot tell you *where* a change occurred, and it cannot be used to prove that a clipped segment is authentic. The frame-level layer solves this.

**Two kinds of per-frame hash, and why both are needed:**

| Hash | Computed over | Strength | Weakness |
| --- | --- | --- | --- |
| **Packet hash** | The compressed bytes of each video packet, as stored in the original | Independent of any decoder. This is the truest form of the original data | Does not show what a viewer sees |
| **Decoded-frame hash** | The raw decoded pixel data of each frame, in the decoder's native pixel format | Binds what the viewer actually sees | Depends on a pinned decoder to be reproducible |

- Decoding of standard H.264 and H.265 is specified bit-exactly by the standards, so conformant decoders give identical frames. Even so, the platform pins the decoder build (a fixed FFmpeg version in a container) and records it, because colour conversion and scaling steps are *not* guaranteed identical. The hash is therefore computed on the decoder's native output, before any conversion.
- Each hash entry stores: frame number, PTS, packet byte offset and size, frame type, packet hash and decoded hash.

**Scale check:** one hour of 1080p CCTV at 25 fps has 90,000 frames. At 32 bytes per hash that is under 3 MB of hash data, and hashing runs at hundreds of MB/s on ordinary hardware, so the cost is negligible compared with the AI processing that follows.

### 8.6 Layer C: The frame hash chain (precise definition)

**Genesis link:**

`H_0 = SHA256( "CCTVFORENSIC-v1" || len(case_id) || case_id || file_sha256 || stream_params_hash )`

**Link for frame n (n = 1..N):**

`H_n = SHA256( "FRAME-v1" || H_(n-1) || n || pts_n || packet_hash_n || decoded_hash_n )`

**Rules that make it unambiguous and safe:**

- A **domain-separation prefix** (`"FRAME-v1"`) ensures a hash from one purpose can never be mistaken for another.
- All fields are **fixed-width, big-endian** (or length-prefixed) so two different field combinations can never serialise to the same bytes.
- Each frame's payload is hashed *separately* first (`packet_hash_n`), and the chain only combines the small digests. This keeps memory use constant and makes verification streamable.
- The frame number `n` and the timestamp are inside the hash, so reordering or retiming breaks the chain even if every frame's pixels are intact.
- The **chain root** `R = H_N` plus the total frame count `N` summarise the entire video.

**What the chain guarantees:** changing any frame, removing a frame, inserting a frame or reordering frames changes that frame's link and *every link after it*, so verification fails at a specific, reportable index.

### 8.7 Layer D: Merkle tree over the frame hashes (for clips and partial disclosure)

A chain is perfect for proving order but awkward for proving that *one segment* belongs to the whole. So M2 also builds a **Merkle tree** whose leaves are the per-frame digests.

- The Merkle root is stored beside the chain root in the signed manifest.
- To present a 40-second clip in court, the platform exports the clip's frames plus the small set of sibling hashes (an **inclusion proof**, about log2(N) hashes) that lets anyone confirm those frames belong to the signed full recording, without sharing the rest of the footage.
- This matters for **privacy**: unrelated people appear in CCTV, and the court may need only a small portion.

### 8.8 Layer E: Signing, trusted timestamps and external anchoring

A hash chain alone can be recomputed by someone who changes the data and rebuilds every link (threat T6). Signing and timestamping close that gap.

**Signed manifest.** At the end of ingestion, M2 builds a **manifest** (file hashes, N, chain root, Merkle root, decoder version, M1 stream record hash, evidence ID, UTC time) and the acquiring investigator **digitally signs** it.

- Signature scheme: Ed25519 for the platform, with the option to use an **X.509 Digital Signature Certificate** issued by a licensed Indian certifying authority for legal weight under the Information Technology Act. The private key lives in a hardware token, HSM or cloud KMS and is never stored in the application database.
- A **countersignature** by the platform's own key proves the manifest was created by the platform software at that time.

**Trusted timestamp (RFC 3161).** The manifest hash is sent to an independent **Time-Stamp Authority**, which returns a signed token binding that hash to a time. This proves the manifest existed *no later than* that time and defeats backdating (T7).

**External anchoring (optional but recommended).** The signed manifest hash is additionally published to an independent notary service, a second TSA, or a public transparency log or ledger. A blockchain is not required. Independence is what matters, not the technology.

**Periodic checkpoints.** For long recordings and the audit log, a signed checkpoint is created every fixed number of entries (for example, every 250 frames or every hour), so verification can start from the last good checkpoint and tamper localisation is faster.

### 8.9 Layer F: Write-once storage and protection of the stored original

| Control | Implementation |
| --- | --- |
| Immutability | Object storage with **Object Lock in compliance mode** (S3 or MinIO): not even administrators can delete or overwrite during the retention period |
| Retention | Retention period set by case policy (for example, until final disposal of the case and appeals); legal hold flag for active cases |
| Redundancy | At least two copies in separate locations, each with its own verification |
| Encryption | AES-256-GCM at rest with envelope encryption (keys in KMS or HSM); TLS 1.3 in transit |
| Verify-on-read | Every time the original is opened for any purpose, its hash is recomputed and compared. A mismatch blocks use and raises an alert |
| Scrubbing | A scheduled job re-hashes stored evidence and compares copies to detect silent corruption (T10) |
| Read-only mounts | Processing modules receive the original through a read-only mount; they can never write to it |
| Working copy separation | The working copy (from M1) is distinct from the original and can be regenerated and re-verified from it at any time |

### 8.10 Layer G: Chain of custody (physical and digital)

**Physical custody** (before upload) is captured by forms in the acquisition wizard: seizure memo number, who seized, from where, time, seal numbers, each handover (name, rank, time, purpose), storage location, and any transport. The scanned forms are hashed and stored as evidence too.

**Digital custody** begins at upload and is recorded in an **append-only, hash-linked audit log**:

`E_n = SHA256( E_(n-1) || canonical_json(entry_n) )`

Each entry contains: entry number, UTC time (from a trusted server clock), actor ID and role, action, target object ID and hash, IP address, device, result (success or fail) and a reason or case reference.

**Events logged (non-exhaustive):** login and logout, failed logins, evidence upload, evidence view, download, export, every processing step and parameter set (linked to M3), report generation, signature, role change, key use, verification runs, permission changes, deletion requests, export of the verification bundle.

**Protection of the log itself:**

- Stored in a database where the application account has *insert-only* permission (no update or delete), with database-level triggers as a second barrier.
- Each entry is chained; signed checkpoints are created regularly and externally timestamped.
- A daily "log root" is anchored externally (same mechanism as 8.8).
- Logs are mirrored to a separate system the platform administrators cannot alter.

### 8.11 Layer H: Integrity of derived (enhanced) artifacts

Every output created by later modules is registered with M2 as a node in a **provenance graph**:

```
Original (hash A)
   -> Recipe step 1 (denoise) -> Artifact (hash B)
         -> Recipe step 2 (stabilise) -> Artifact (hash C)
               -> Report frame set (hash D)
```

Each artifact record stores the parent hash, the recipe hash (from M3), the output hash, the operator and the time, and is added to the audit log and signed. This lets a verifier prove that any presented image is the product of a *stated* sequence of operations applied to a *verified* original. It also guarantees that an enhanced image can never be passed off as an original, because the original's hash is only ever linked to the original file.

### 8.12 Layer I: Verification (three modes)

| Mode | Who runs it | What it does |
| --- | --- | --- |
| **Platform verify** | Investigator, reviewer, admin | One-click check of file hash, packet hashes, frame chain, Merkle root, signatures, timestamp token and audit log. Shows PASS or FAIL with details |
| **Standalone verifier** | Defense expert, court expert, any third party | Small open-source command-line program (standard library only, a few hundred lines) that takes the verification bundle and the footage and recomputes everything offline |
| **Report-time verify** | Automatic | Verification is re-run immediately before every report and the result is printed in it with a timestamp |

**Verification algorithm (what the standalone verifier does):**

1. Recompute SHA-256 (and the second hash) of the file and compare with the manifest.
2. Demux packets, recompute each packet hash and, with the pinned decoder, each decoded hash.
3. Rebuild `H_0 .. H_N` and compare with the stored chain; report the **first index** where they differ.
4. Recompute the Merkle root and compare.
5. Verify the manifest signature against the signer's certificate or public key.
6. Verify the RFC 3161 token (signature, hash match, time) against the TSA certificate.
7. Verify the audit-log chain and signed checkpoints.
8. Check consistency: frame count `N`, frame numbering without gaps, PTS monotonic where expected.
9. Output a machine-readable and human-readable report.

**Tamper localisation examples:**

| Tampering | What verification shows |
| --- | --- |
| One pixel changed in frame 1203 | Packet hash mismatch at 1203; chain differs from 1203 onwards |
| Frame 800 deleted | Frame count differs from signed N; chain breaks at 800 |
| Two frames swapped | Chain breaks at the first swapped index |
| Clip trimmed from the end | Count and root differ from the signed manifest |
| Whole file replaced | File hash differs from the signed manifest |
| Entire chain recomputed | Chain is internally consistent but signature and timestamp fail, so the attempt is exposed |

This table doubles as the **live demo script** for a presentation.

### 8.13 Layer J: Key management and access control

- **Individual keys.** Each investigator and reviewer has a personal signing key (hardware token preferred), created at onboarding and bound to their identity. Actions are signed with *their* key, which provides non-repudiation.
- **Platform key.** Held in an HSM or cloud KMS, used only by the service for countersignatures.
- **Rotation and revocation.** Keys have validity periods; revoked keys are published, and signatures made before revocation remain valid because the trusted timestamp proves when they were made.
- **Two-person rule** for sensitive operations (legal hold release, retention changes, key recovery).
- **MFA** on every login. Role-based access: Acquirer, Analyst, Reviewer, Auditor (read-only), Administrator (cannot read evidence content, cannot delete).
- **Break-glass access** is possible but loudly logged and alerted.

### 8.14 Data model

| Table / store | Key fields |
| --- | --- |
| `evidence_object` | id, case\_id, type, size, sha256, sha3\_256, storage\_uri, lock\_status, retention\_until |
| `frame_hashes` (compact binary file plus DB pointer) | evidence\_id, frame\_no, pts, offset, size, packet\_hash, decoded\_hash, chain\_value |
| `manifest` | evidence\_id, version, chain\_root, merkle\_root, N, decoder\_version, signature(s), tsa\_token |
| `checkpoint` | scope (video or log), index, root, signature, tsa\_token |
| `custody_event` | seq, prev\_hash, entry\_hash, time, actor, action, target, details |
| `artifact` | id, parent\_id, recipe\_hash, output\_hash, operator, time, tier |
| `signer` | user\_id, public\_key or certificate, status, valid\_from, valid\_to |

### 8.15 Mapping to Indian legal requirements

- **Bharatiya Sakshya Adhiniyam, 2023 (Section 63)** governs admissibility of electronic records and requires a certificate in the prescribed format. The prescribed schedule includes details such as the device, the hash value of the electronic record and the signatures of the person in charge and the expert. M2 supplies the **hash values and verification result automatically** to the report generator (M12), so the certificate is filled with data that can be checked.
- **Information Technology Act, 2000** recognises digital signatures; using a certificate issued by a licensed certifying authority strengthens the signature's legal standing.
- **Data protection:** the platform processes sensitive personal data (faces, vehicles), so encryption, role-based access, retention limits and a full access log directly support lawful handling.

These points describe the engineering design. This is not legal advice, and the exact certificate wording, retention rules and admissibility practice should be confirmed with a legal professional and, ideally, a forensic science laboratory before deployment.

### 8.16 Performance and scalability

| Item | Estimate |
| --- | --- |
| Hashing throughput | Hundreds of MB/s to over 1 GB/s on a modern CPU with SHA extensions |
| 1 hour of 1080p at 4 Mbps | About 1.8 GB, hashed in a few seconds to a minute |
| Frame hash data per hour (25 fps) | About 90,000 frames, under 3 MB |
| Verification time | Dominated by decoding; roughly real-time to many times faster than real-time |
| Parallelism | Packet hashing is per-frame parallel; only the cheap chain-combination step is sequential |

### 8.17 Testing and acceptance criteria

| Test | Pass condition |
| --- | --- |
| Tamper detection | All six tampering cases in 8.12 are detected, with the correct first-failing index |
| Determinism | Re-running ingestion on the same file gives identical hashes, chain root and Merkle root |
| Chain recompute attack | A chain rebuilt after tampering passes internally but fails signature and timestamp checks |
| Independence | The standalone verifier, run on a clean machine with no network access to the platform, reproduces the platform's verdict |
| Immutability | An attempt by an administrator to delete or overwrite a locked original fails and is logged |
| Log integrity | Editing or deleting any audit entry breaks the log chain and is detected |
| Verify-on-read | A deliberately corrupted stored copy is detected on open and the replica is used for recovery |
| Clip proof | A Merkle inclusion proof for a 30-second clip verifies against the signed root |
| Performance | Ingestion of a 2 GB file completes hashing and chain creation in under a few minutes on a standard server |

### 8.18 Build plan

| Stage | Work | Priority |
| --- | --- | --- |
| 1 | Streaming file hashing with SHA-256, manifest JSON | Must |
| 2 | Packet and decoded-frame hashing, chain as defined in 8.6 | Must |
| 3 | Standalone verifier script and the tamper demo | Must |
| 4 | Hash-linked audit log with signed entries | Must |
| 5 | Ed25519 signing, RFC 3161 timestamp, write-once storage | Should |
| 6 | Merkle tree and clip inclusion proofs | Should |
| 7 | Hardware-backed keys, DSC certificates, external anchoring, replicated storage and scrubbing | Nice to have |

### 8.19 Risks and limits (state these openly in the pitch)

- **Garbage in, certified garbage out.** M2 proves nothing changed after acquisition. It cannot prove the DVR was honest, and a tampered DVR needs forensic examination of the device.
- **Decoder dependence.** Decoded-frame hashes are only reproducible with the pinned decoder. This is why the packet hashes are the primary anchor.
- **Key compromise.** If a signing key is stolen, signatures after the compromise are suspect. Hardware keys, revocation and trusted timestamps limit the damage.
- **Operational discipline.** Cryptography cannot fix a case where an officer copies the footage to a personal pen drive before upload. Training, the acquisition wizard and policy are part of the solution.
- **Legal practice varies.** Courts and forensic labs may require specific formats or tools. Early validation with a forensic laboratory is advisable.
