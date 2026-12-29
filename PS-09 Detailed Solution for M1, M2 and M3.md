# PS-09: Detailed Solution for M1, M2 and M3

*Ingestion & Normalization, Evidence Integrity & Chain of Custody, and the Non-Destructive Processing Engine*

## 1. Overview

### 1.1 Why these three modules come first

The problem statement asks for two things that pull against each other: **powerful AI enhancement** and **court-grade trust**. M1, M2 and M3 are the foundation that makes trust possible, and every later module (stabilization, denoising, super-resolution, ALPR, face work, Re-ID) sits on top of them.

| Module | Single question it answers |
| --- | --- |
| **M1 Ingestion & Normalization** | "Can we open this footage exactly as it was recorded, and do we know when each frame was really captured?" |
| **M2 Evidence Integrity & Chain of Custody** | "Can we prove nothing was added, removed, reordered or altered after the footage was recovered?" |
| **M3 Non-Destructive Processing Engine** | "Can we prove exactly what was done to the footage, and can an independent expert repeat it and get the same result?" |

### 1.2 How they connect

```
Evidence arrives
   -> M1: identify format, decode, extract metadata, fix timeline, build working copy
   -> M2: hash original FIRST, chain every frame, sign, timestamp, lock in write-once storage
   -> M3: every enhancement = a recipe over the locked original, each output hash-registered back into M2
   -> M4 to M12: restoration, detection, reporting, all running inside this trusted frame
```

Order matters. M2's hashing of the raw bytes happens *before* M1 does anything else, and M3 can only read the original through a read-only path.

### 1.3 What this document contains

For each module: the purpose, the exact problems it solves, the design, the algorithms and formulas, the data model, interfaces, edge cases, tests, build plan and honest risks. Section 5 shows how the three modules work together end to end, and Section 6 gives a combined build order and demo script.

---

## 2. M1: Ingestion & Normalization

### 2.1 Purpose and boundaries

M1 is the front door of the platform. It takes whatever the police physically recovered (a DVR hard disk, a pen drive export, a phone recording of a screen, a cloud download) and turns it into two things: (a) the **untouched original**, preserved exactly, and (b) a **normalized working copy** that every later module can read, with a complete **metadata and timeline record**.

M1 never improves the picture. It does not denoise, resize, crop, brighten or re-encode lossily. Every decision M1 makes is about *access* and *accuracy of metadata*, not *appearance*.

|  | Description |
| --- | --- |
| **Inputs** | Disk images, native DVR/NVR exports, standard video files, screen-recordings, reference photos of the DVR clock, an acquisition form |
| **Outputs** | Original (handed to M2 for hashing and locking), lossless working copy, stream/metadata record, timeline-correction parameters, frame-continuity report, quality-triage report |
| **Feeds** | M2 (original and hashes), M3 (working copy), M4 to M6 (GOP and quality hints), M10 (clock offsets) |

### 2.2 The six problems M1 must solve

1. **Unknown or proprietary formats.** Many Indian CCTV systems (Hikvision, Dahua and its many OEM brands such as CP Plus, plus smaller local brands) export vendor-specific containers or raw bitstreams that generic players cannot open.
2. **Silent quality loss during export.** Re-exporting through the DVR menu or a vendor player often transcodes the video, discarding detail before analysis starts.
3. **Untrustworthy timestamps.** Cheap DVR clocks are often wrong, drift, or reset after power cuts. The on-screen overlay, the container timestamp and real time can all disagree.
4. **Hidden gaps and irregular frames.** Motion-triggered recording, dropped frames and variable frame rate create gaps that distort timelines and break multi-frame processing.
5. **Incomplete metadata.** Colour space, pixel aspect ratio, interlacing and camera identity are frequently missing or wrong.
6. **Unsafe tooling.** Vendor converters are unvetted executables, and running them on a police workstation is a security and tampering risk.

### 2.3 Step 1: Acquisition guidance (before the software is used)

The best enhancement result starts at the source. M1 includes an **acquisition wizard and checklist**, because the most common quality loss happens at this step.

| Rank | Method | Why |
| --- | --- | --- |
| 1 | Forensic image of the DVR hard disk (through a hardware write-blocker) | Preserves everything, including partially overwritten segments and system logs |
| 2 | Native export of the original recorded streams (the vendor's "backup" in original format) | Preserves the original compression, no re-encoding |
| 3 | Export to standard MP4/AVI by the DVR | May re-encode, but is usually acceptable if bitrate is not reduced |
| 4 | Screen recording of the vendor player | Last resort; heavily degraded; flagged in every report |

**The wizard collects (mandatory fields):**

- Case number, FIR number, officer name and rank, date and place of seizure
- Device make, model, serial number, firmware version, number of channels
- Camera identity and location for each channel (name, address, GPS coordinates, mounting height, viewing direction)
- Photo of the DVR/NVR, its label and its seal (if sealed)
- **Clock reference photo or video** (see 2.7)
- Acquisition method used, and the tool and version used

If rank 1 or 2 is not available, the wizard warns the investigator that quality may already be reduced and records the downgrade in the evidence record.

### 2.4 Step 2: Format identification

The system never trusts file extensions. It identifies content in layers:

1. **Signature (magic bytes) detection** with libmagic and custom signatures for known vendor headers (for example, the `.dav` container used by Dahua-style systems and vendor-wrapped program streams).
2. **Container probing** with `ffprobe` and MediaInfo to list streams, codecs, profile and level, resolution, frame rate, bitrate and audio.
3. **Raw bitstream probing** when the container is unrecognised: scan for H.264 (NAL start codes `00 00 01` / `00 00 00 01`, SPS/PPS) and H.265 (VPS/SPS/PPS) patterns, and try demuxing as raw `h264` or `hevc`.
4. **Vendor identification** by header strings, structure and the acquisition form (make and model), which selects the correct converter.
5. **Confidence result:** `identified / partially identified / unknown`, with the evidence for the decision stored.

If identification fails, the case is not abandoned. The file goes to a "manual analysis" queue with a hex-level report so a forensic analyst can supply a parser.

### 2.5 Step 3: Decoding strategy (a four-tier fallback)

The platform tries the least invasive method first and records which tier succeeded.

| Tier | Method | When used | Quality impact |
| --- | --- | --- | --- |
| **A** | Direct FFmpeg demux and decode | Standard MP4, AVI, MKV, TS and most raw H.264/H.265 | None |
| **B** | FFmpeg with forced raw-stream demux and timestamp reconstruction | Raw streams with missing or broken timestamps | None (timestamps are synthesised and flagged) |
| **C** | Vendor SDK or converter run inside an isolated sandbox | Proprietary containers or encrypted vendor formats | Prefer a *remux* option (copy the stream into MP4 without re-encoding). Log if the vendor tool transcoded |
| **D** | Screen capture of the vendor player | Only when A to C fail | Significant loss; flagged "degraded acquisition" in every report |

**Critical rule: remux, do not re-encode.** Where possible, the video bitstream is copied unchanged into a standard container (`ffmpeg -c copy`). This keeps the original compression artifacts, which later modules need in order to model the degradation correctly. If a vendor tool re-encodes the video without an option to avoid it, M1 records that this happened.

**Sandboxing vendor tools (security):**

- Run in a disposable container or VM with no network access, a read-only mount of the evidence and a separate write area.
- Scan with antivirus and log the hash of the converter itself.
- Destroy the sandbox after the run. Log the tool name, version and command line in the audit trail.

### 2.6 Step 4: Metadata extraction

M1 builds a structured **Stream Record** for every channel and file.

| Group | Fields |
| --- | --- |
| File | Name, size, container, file-system times, path on source media |
| Video | Codec, profile, level, resolution, display and sample aspect ratio, frame rate (nominal and measured), scan type (progressive/interlaced), bit depth, chroma format, colour primaries/transfer/matrix flags (often missing) |
| Compression | Average and peak bitrate, GOP length and structure (I/P/B pattern), quantiser (QP) statistics, deblocking presence |
| Timing | PTS/DTS per packet, time base, first and last timestamp, duration, variable-frame-rate flag |
| Audio | Codec, sample rate, channels, duration (preserved and hashed even if unused) |
| Device | Make, model, firmware, channel number, camera name, location (from the form and any embedded text) |
| Provenance | Acquisition method, tool and version, operator, time, source device serial |

**Why GOP and QP data matter:** super-resolution and deblocking (M6) work much better when they know the compression structure, for example which frames are keyframes (best quality) and which are heavily predicted. M1 extracts and stores this per frame instead of discarding it.

**Multiple streams per camera.** Many DVRs record a high-resolution **main stream** and a low-resolution **sub-stream**. M1 detects both, prefers the main stream, and keeps the sub-stream for reference (it can help timeline alignment).

### 2.7 Step 5: Timeline reconstruction and clock correction

This is the most important and most error-prone part of M1. Three "clocks" exist and can all disagree:

1. **Container/stream timestamps** (PTS/DTS): relative time inside the file.
2. **On-screen display (OSD) timestamp**: the burned-in date and time overlay reflecting the DVR clock.
3. **True time**: real wall-clock time in IST.

**a) Read the OSD timestamp.** Sample frames at intervals, crop the OSD region (the user marks it once per camera), and read it with OCR (Tesseract or PaddleOCR with a digits-only whitelist and format validation such as `DD-MM-YYYY HH:MM:SS`). Compare against the stream timeline to check consistency and detect clock jumps (for example, from a power cut or manual change). If the OSD is unreadable, fall back to file-system and container times and mark confidence as low.

**b) Measure the DVR clock error.** At acquisition, the officer records a short video or photo showing the **DVR screen displaying its live time next to a trusted time source** (a phone with network time, or an official time display). From this:

`offset = T_true - T_dvr` (measured at reference moment `t0`)

If a second reference exists (for example, a second visit days later, or a known event in the footage), the system also estimates **drift**:

`drift = (offset_2 - offset_1) / (T_dvr2 - T_dvr1)`

**c) Apply the correction as a parameter.**

`T_true(t) = T_dvr(t) + offset + drift x (T_dvr(t) - t0)`

- The correction is stored in the metadata record and applied only in the *timeline and presentation layer*. Original timestamps are never rewritten.
- An **uncertainty bound** (for example, +/- 2 s) is stored with the correction and shown wherever times are displayed, because evidence presented with false precision is easily attacked.
- All times are stored in UTC and displayed in IST (India has no daylight saving, which removes one common source of error).

**d) Handle discontinuities.** If the OSD jumps (for example, a power failure reset the clock), the timeline is split into **segments**, each with its own offset, and the report states this explicitly.

**e) Cross-camera synchronisation (for M10).** Each camera gets its own offset. Where possible, the system refines relative offsets using a shared visible event (a vehicle passing between two cameras with overlapping coverage, a light switching on).

### 2.8 Step 6: Frame-continuity analysis

M1 scans the packet and frame sequence and produces a **continuity report**:

- Missing intervals (gaps larger than expected frame spacing), with start and end times
- Duplicate frames (identical content repeated by the DVR to fill gaps)
- Measured versus nominal frame rate, and variable-frame-rate detection
- Motion-triggered recording segments (long gaps between active periods)
- Corrupt or undecodable packets, with their positions
- Keyframe interval irregularities

**Why this matters:** an apparent "missing 40 seconds" can be innocent (motion-triggered recording) or suspicious (deletion). The report states what is observable and avoids concluding intent. M2's frame chain later proves nothing was removed *after* acquisition.

### 2.9 Step 7: Normalization into a working copy

| Property | Rule | Reason |
| --- | --- | --- |
| Container | MKV or MOV with the original stream copied unchanged ("mezzanine"), plus a **lossless decoded intermediate** | Keeps the evidence-grade stream and a fast-to-process version |
| Lossless intermediate | FFV1 (video) or a PNG/TIFF frame sequence, in the decoder's native pixel format | No further loss; widely supported |
| Resolution | **Unchanged** | No resizing in M1 |
| Frame rate | Unchanged; variable frame rate recorded with each frame's original PTS | Preserves timing |
| Colour | Original matrix and range preserved. Where flags are missing, an assumption is used (BT.601 for standard definition, BT.709 for high definition) and **logged as an assumption** | Avoids silent colour shifts |
| Interlacing | Detected and **flagged**; deinterlacing is deferred to M4 | Keeps M1 non-destructive |
| Pixel aspect ratio | Stored as metadata, not baked into pixels | Preserves geometry honestly |
| Audio | Copied and hashed | May be relevant evidence |
| Frame index | Every frame gets a stable ID (`camera/segment/frame_number`) used by every later module | Needed for hash chains and recipes |

A deterministic decoder version (a pinned FFmpeg build inside a container) is used so the same input always yields bit-identical frames, which is what lets M2 and M3 verify results later.

### 2.10 Step 8: Quality triage

After decoding, M1 runs cheap measurements on sampled frames and produces a **Quality Triage Report** that guides the investigator and sets sensible defaults for M4 to M6.

| Measurement | Method | Used for |
| --- | --- | --- |
| Brightness and contrast | Histogram statistics | Suggest low-light handling (M5) |
| IR mode detection | Near-zero colour saturation plus IR illumination pattern | Tell the user colour is unrecoverable |
| Noise level | Estimated from flat regions (MAD of high-pass residual) | Denoiser strength (M5) |
| Sharpness / blur | Variance of the Laplacian, edge spread | Deblur suitability (M6) |
| Blocking | Boundary discontinuity at 8x8/16x16 block edges | Compression artifact removal (M6) |
| Effective resolution | Bitrate-to-pixel ratio, spectral cut-off | Realistic expectations for super-resolution |
| Stability | Global motion estimate between frames | Stabilisation need (M4) |
| Scene activity | Frame differencing | Find relevant time windows |

The report states plainly what is achievable, for example: *"Estimated plate height is 11 px at best; a reliable read is unlikely without multi-frame fusion."* Honest expectations are part of the platform's credibility.

### 2.11 Architecture and data model

```
Upload / Acquisition Wizard
   -> Intake Service (hands bytes to M2 for hashing FIRST)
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

- `POST /evidence` starts intake; the first action is always a call to M2 to hash and lock the original.
- `GET /evidence/{id}/streams` returns Stream Records.
- `POST /camera/{id}/clock-reference` adds a reference and recomputes the offset.
- `GET /evidence/{id}/continuity` and `GET /evidence/{id}/triage` return the reports.

### 2.12 Edge cases and how M1 handles them

| Case | Handling |
| --- | --- |
| Truncated or partly corrupted file | Decode what is valid, mark the damaged range, never fill the gap silently |
| Footage recovered from a disk with deleted or overwritten segments | Work from the forensic disk image and carve H.264/H.265 streams by NAL signature; mark carved segments with reduced provenance confidence |
| Encrypted or password-protected DVR export | Request the key or password from the owner or manufacturer under legal process; do not attempt to bypass encryption inside the platform |
| Multi-channel export in one file | Split into one stream record per channel |
| Fisheye or wide-angle camera | Record lens type; geometric correction is a separate, logged step in M4 |
| Footage from a mobile phone or screen recording | Flag as secondary evidence and capture the device details |
| Time zone mismatch (UTC versus IST) | Store UTC, display IST, log the assumption |
| Cloud-service downloads (for example, a shop's cloud camera) | Record URL, account and download time; these are typically already re-compressed, and the system notes it |

### 2.13 Validation and acceptance criteria

| Test | Pass condition |
| --- | --- |
| Format coverage | Files from at least 5 DVR brands and 3 raw-stream variants open successfully or are routed to a documented fallback |
| No hidden re-encode | For Tier A and B, the remuxed stream hash equals the source stream hash (packet level) |
| Bit-exact reproducibility | Decoding the same file twice produces identical frame hashes |
| OSD reading accuracy | At least 98% of sampled timestamps read correctly on a test set; unreadable ones are reported, not guessed |
| Clock correction | Applying the stored offset on a test clip with known truth gives the expected time within the stated uncertainty |
| Continuity detection | Synthetic gaps, duplicates and corrupt packets inserted into a clip are all reported |
| Sandbox isolation | A vendor tool cannot reach the network or write to the evidence mount |

### 2.14 Tools, build plan and risks

**Tools:** FFmpeg and ffprobe, PyAV, MediaInfo, libmagic, OpenCV, Tesseract or PaddleOCR (for OSD), NumPy/SciPy for metrics, Docker or microVMs for the sandbox, FastAPI with Celery or RQ for jobs, PostgreSQL for records, MinIO or S3 for storage.

| Stage | Work | Priority |
| --- | --- | --- |
| 1 | FFmpeg-based ingestion for standard formats, ffprobe metadata, frame index | Must |
| 2 | Hand-off to M2 so hashing happens before anything else | Must |
| 3 | Lossless working copy, deterministic container | Must |
| 4 | OSD OCR, manual clock offset entry, timeline display | Must |
| 5 | Continuity analysis and quality triage report | Should |
| 6 | Raw-stream identification and vendor converter sandbox | Should |
| 7 | Drift estimation, multi-segment clocks, disk-image carving | Nice to have |

**Risks and limits (state these openly):**

- Some proprietary formats cannot be decoded without the vendor's tools or keys. The platform documents this instead of guessing.
- If the DVR has already re-encoded or reduced the footage, no software can recover what was lost; M1 flags the loss rather than hiding it.
- Clock correction depends on a good reference. Without one, times are reported as "as recorded by device, unverified".

---

## 3. M2: Evidence Integrity & Chain of Custody

### 3.1 Purpose and boundaries

M2 answers one question that a defense lawyer will always ask: **"How do we know this footage, and everything you did to it, is exactly what was recovered, and that nothing was added, removed or reordered?"**

M2 makes that provable with mathematics and signatures rather than with trust in the police, the vendor or our platform.

|  | Description |
| --- | --- |
| **Inputs** | The original bytes (from M1's intake), user identities, every later action in the system |
| **Outputs** | Integrity manifest (hashes, frame chain, Merkle root), signatures, trusted timestamps, locked original in write-once storage, tamper-evident audit log, a standalone verifier |
| **Feeds** | M3 (parent hashes for derived artifacts), M11 (integrity status), M12 (verification section of the report, Section 63 certificate hash values) |

**What M2 proves, and what it does not.** M2 proves the data has not changed *since the moment it was hashed*. It cannot prove that the DVR itself recorded the truth. Source authenticity (for example, a wrong DVR clock, or a tampered camera) is a separate question handled by M1's metadata and a forensic examiner. The platform states this limit openly in every report.

### 3.2 Threat model: what M2 defends against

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

### 3.3 Design principles

1. **Hash first.** Hashing is the very first operation on the bytes, before any other processing.
2. **Hash the raw, not just the derived.** The compressed packets are the true original data, independent of any decoder.
3. **Standard primitives only.** SHA-256, Ed25519 (or RSA/ECDSA under a recognised certificate), RFC 3161. Nothing home-made, because courts and experts accept what they can look up.
4. **Independent verification.** A third party must be able to verify with a small script and no access to our servers.
5. **Append-only everywhere.** Nothing is overwritten, whether data, manifests or logs. Corrections are new entries that reference the old ones.
6. **Separation of duties.** The person who acquires, the person who analyses and the person who administers the system are different roles with different keys.

### 3.4 Layer A: File-level hashing at intake

**What is hashed:** the entire byte stream of every acquired object: the disk image (if any), each exported file, the reference photos, and the acquisition form.

**How:**

- Streaming SHA-256 computed as the data arrives, so the file is never processed before it is hashed.
- When the source is a physical drive, a **hardware write-blocker** is used and the drive's own hash is computed and recorded in the acquisition form. The platform compares the hash the officer computed on site with the hash computed on upload. A mismatch means the file changed in transit and raises an alert.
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

### 3.5 Layer B: Packet-level and frame-level hashing

A single file hash proves the file is unchanged, but it cannot tell you *where* a change occurred, and it cannot prove that a clipped segment is authentic. The frame-level layer solves this.

| Hash | Computed over | Strength | Weakness |
| --- | --- | --- | --- |
| **Packet hash** | The compressed bytes of each video packet, as stored in the original | Independent of any decoder. The truest form of the original data | Does not show what a viewer sees |
| **Decoded-frame hash** | The raw decoded pixel data of each frame, in the decoder's native pixel format | Binds what the viewer actually sees | Depends on a pinned decoder to be reproducible |

- Decoding of standard H.264 and H.265 is specified bit-exactly by the standards, so conformant decoders give identical frames. Even so, the platform pins the decoder build (a fixed FFmpeg version in a container) and records it, because colour conversion and scaling steps are *not* guaranteed identical. The hash is therefore computed on the decoder's native output, before any conversion.
- Each hash entry stores: frame number, PTS, packet byte offset and size, frame type, packet hash and decoded hash.

**Scale check:** one hour of 1080p CCTV at 25 fps has 90,000 frames. At 32 bytes per hash that is under 3 MB of hash data, and hashing runs at hundreds of MB/s on ordinary hardware, so the cost is negligible compared with the AI processing that follows.

### 3.6 Layer C: The frame hash chain (precise definition)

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

### 3.7 Layer D: Merkle tree over the frame hashes (clips and partial disclosure)

A chain is perfect for proving order but awkward for proving that *one segment* belongs to the whole. So M2 also builds a **Merkle tree** whose leaves are the per-frame digests.

- The Merkle root is stored beside the chain root in the signed manifest.
- To present a 40-second clip in court, the platform exports the clip's frames plus the small set of sibling hashes (an **inclusion proof**, about log2(N) hashes) that lets anyone confirm those frames belong to the signed full recording, without sharing the rest of the footage.
- This matters for **privacy**: unrelated people appear in CCTV, and the court may need only a small portion.

### 3.8 Layer E: Signing, trusted timestamps and external anchoring

A hash chain alone can be recomputed by someone who changes the data and rebuilds every link (threat T6). Signing and timestamping close that gap.

**Signed manifest.** At the end of ingestion, M2 builds a **manifest** (file hashes, N, chain root, Merkle root, decoder version, M1 stream record hash, evidence ID, UTC time) and the acquiring investigator **digitally signs** it.

- Signature scheme: Ed25519 for the platform, with the option of an **X.509 Digital Signature Certificate** issued by a licensed Indian certifying authority for legal weight under the Information Technology Act. The private key lives in a hardware token, HSM or cloud KMS and is never stored in the application database.
- A **countersignature** by the platform's own key proves the manifest was created by the platform software at that time.

**Trusted timestamp (RFC 3161).** The manifest hash is sent to an independent **Time-Stamp Authority**, which returns a signed token binding that hash to a time. This proves the manifest existed *no later than* that time and defeats backdating (T7).

**External anchoring (optional but recommended).** The signed manifest hash is also published to an independent notary service, a second TSA, or a public transparency log or ledger. A blockchain is not required. Independence is what matters, not the technology.

**Periodic checkpoints.** For long recordings and the audit log, a signed checkpoint is created every fixed number of entries (for example, every 250 frames or every hour), so verification can start from the last good checkpoint and tamper localisation is faster.

### 3.9 Layer F: Write-once storage and protection of the stored original

| Control | Implementation |
| --- | --- |
| Immutability | Object storage with **Object Lock in compliance mode** (S3 or MinIO): not even administrators can delete or overwrite during the retention period |
| Retention | Retention period set by case policy (for example, until final disposal of the case and appeals); legal hold flag for active cases |
| Redundancy | At least two copies in separate locations, each with its own verification |
| Encryption | AES-256-GCM at rest with envelope encryption (keys in KMS or HSM); TLS 1.3 in transit |
| Verify-on-read | Every time the original is opened, its hash is recomputed and compared. A mismatch blocks use and raises an alert |
| Scrubbing | A scheduled job re-hashes stored evidence and compares copies to detect silent corruption (T10) |
| Read-only mounts | Processing modules receive the original through a read-only mount; they can never write to it |
| Working copy separation | The working copy (from M1) is distinct from the original and can be regenerated and re-verified from it at any time |

### 3.10 Layer G: Chain of custody (physical and digital)

**Physical custody** (before upload) is captured by forms in the acquisition wizard: seizure memo number, who seized, from where, time, seal numbers, each handover (name, rank, time, purpose), storage location, and any transport. The scanned forms are hashed and stored as evidence too.

**Digital custody** begins at upload and is recorded in an **append-only, hash-linked audit log**:

`E_n = SHA256( E_(n-1) || canonical_json(entry_n) )`

Each entry contains: entry number, UTC time (from a trusted server clock), actor ID and role, action, target object ID and hash, IP address, device, result (success or fail) and a reason or case reference.

**Events logged (non-exhaustive):** login and logout, failed logins, evidence upload, evidence view, download, export, every processing step and parameter set (linked to M3), report generation, signature, role change, key use, verification runs, permission changes, deletion requests, export of the verification bundle.

**Protection of the log itself:**

- Stored in a database where the application account has *insert-only* permission (no update or delete), with database-level triggers as a second barrier.
- Each entry is chained; signed checkpoints are created regularly and externally timestamped.
- A daily "log root" is anchored externally (same mechanism as 3.8).
- Logs are mirrored to a separate system the platform administrators cannot alter.

### 3.11 Layer H: Integrity of derived (enhanced) artifacts

Every output created by later modules is registered with M2 as a node in a **provenance graph**:

```
Original (hash A)
   -> Recipe step 1 (denoise) -> Artifact (hash B)
         -> Recipe step 2 (stabilise) -> Artifact (hash C)
               -> Report frame set (hash D)
```

Each artifact record stores the parent hash, the recipe hash (from M3), the output hash, the operator and the time, and is added to the audit log and signed. This lets a verifier prove that any presented image is the product of a *stated* sequence of operations applied to a *verified* original. It also guarantees that an enhanced image can never be passed off as an original, because the original's hash is only ever linked to the original file.

### 3.12 Layer I: Verification (three modes)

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

**Tamper localisation examples (also your live demo script):**

| Tampering | What verification shows |
| --- | --- |
| One pixel changed in frame 1203 | Packet hash mismatch at 1203; chain differs from 1203 onwards |
| Frame 800 deleted | Frame count differs from signed N; chain breaks at 800 |
| Two frames swapped | Chain breaks at the first swapped index |
| Clip trimmed from the end | Count and root differ from the signed manifest |
| Whole file replaced | File hash differs from the signed manifest |
| Entire chain recomputed | Chain is internally consistent but signature and timestamp fail, so the attempt is exposed |

### 3.13 Layer J: Key management and access control

- **Individual keys.** Each investigator and reviewer has a personal signing key (hardware token preferred), created at onboarding and bound to their identity. Actions are signed with *their* key, which provides non-repudiation.
- **Platform key.** Held in an HSM or cloud KMS, used only by the service for countersignatures.
- **Rotation and revocation.** Keys have validity periods; revoked keys are published, and signatures made before revocation remain valid because the trusted timestamp proves when they were made.
- **Two-person rule** for sensitive operations (legal hold release, retention changes, key recovery).
- **MFA** on every login. Role-based access: Acquirer, Analyst, Reviewer, Auditor (read-only), Administrator (cannot read evidence content, cannot delete).
- **Break-glass access** is possible but loudly logged and alerted.

### 3.14 Data model

| Table / store | Key fields |
| --- | --- |
| `evidence_object` | id, case\_id, type, size, sha256, sha3\_256, storage\_uri, lock\_status, retention\_until |
| `frame_hashes` (compact binary file plus DB pointer) | evidence\_id, frame\_no, pts, offset, size, packet\_hash, decoded\_hash, chain\_value |
| `manifest` | evidence\_id, version, chain\_root, merkle\_root, N, decoder\_version, signature(s), tsa\_token |
| `checkpoint` | scope (video or log), index, root, signature, tsa\_token |
| `custody_event` | seq, prev\_hash, entry\_hash, time, actor, action, target, details |
| `artifact` | id, parent\_id, recipe\_hash, output\_hash, operator, time, tier |
| `signer` | user\_id, public\_key or certificate, status, valid\_from, valid\_to |

### 3.15 Mapping to Indian legal requirements

- **Bharatiya Sakshya Adhiniyam, 2023 (Section 63)** governs admissibility of electronic records and requires a certificate in the prescribed format. The prescribed schedule includes details such as the device, the hash value of the electronic record and the signatures of the person in charge and the expert. M2 supplies the **hash values and verification result automatically** to the report generator (M12), so the certificate is filled with data that can be checked.
- **Information Technology Act, 2000** recognises digital signatures; using a certificate issued by a licensed certifying authority strengthens the signature's legal standing.
- **Data protection:** the platform processes sensitive personal data (faces, vehicles), so encryption, role-based access, retention limits and a full access log directly support lawful handling.

These points describe the engineering design. This is not legal advice, and the exact certificate wording, retention rules and admissibility practice should be confirmed with a legal professional and, ideally, a forensic science laboratory before deployment.

### 3.16 Performance, testing and acceptance

| Item | Estimate |
| --- | --- |
| Hashing throughput | Hundreds of MB/s to over 1 GB/s on a modern CPU with SHA extensions |
| 1 hour of 1080p at 4 Mbps | About 1.8 GB, hashed in a few seconds to a minute |
| Frame hash data per hour (25 fps) | About 90,000 frames, under 3 MB |
| Parallelism | Packet hashing is per-frame parallel; only the cheap chain-combination step is sequential |

| Test | Pass condition |
| --- | --- |
| Tamper detection | All six tampering cases in 3.12 are detected, with the correct first-failing index |
| Determinism | Re-running ingestion on the same file gives identical hashes, chain root and Merkle root |
| Chain recompute attack | A chain rebuilt after tampering passes internally but fails signature and timestamp checks |
| Independence | The standalone verifier, run on a clean machine with no network access to the platform, reproduces the platform's verdict |
| Immutability | An attempt by an administrator to delete or overwrite a locked original fails and is logged |
| Log integrity | Editing or deleting any audit entry breaks the log chain and is detected |
| Verify-on-read | A deliberately corrupted stored copy is detected on open and the replica is used for recovery |
| Clip proof | A Merkle inclusion proof for a 30-second clip verifies against the signed root |

### 3.17 Build plan and risks

| Stage | Work | Priority |
| --- | --- | --- |
| 1 | Streaming file hashing with SHA-256, manifest JSON | Must |
| 2 | Packet and decoded-frame hashing, chain as defined in 3.6 | Must |
| 3 | Standalone verifier script and the tamper demo | Must |
| 4 | Hash-linked audit log with signed entries | Must |
| 5 | Ed25519 signing, RFC 3161 timestamp, write-once storage | Should |
| 6 | Merkle tree and clip inclusion proofs | Should |
| 7 | Hardware-backed keys, DSC certificates, external anchoring, replicated storage and scrubbing | Nice to have |

**Risks and limits (state these openly in the pitch):**

- **Garbage in, certified garbage out.** M2 proves nothing changed after acquisition. It cannot prove the DVR was honest; a tampered DVR needs forensic examination of the device.
- **Decoder dependence.** Decoded-frame hashes are only reproducible with the pinned decoder, which is why packet hashes are the primary anchor.
- **Key compromise.** If a signing key is stolen, later signatures are suspect. Hardware keys, revocation and trusted timestamps limit the damage.
- **Operational discipline.** Cryptography cannot fix an officer copying footage to a personal pen drive before upload. Training, the acquisition wizard and policy are part of the solution.
- **Legal practice varies.** Courts and forensic labs may require specific formats or tools. Early validation with a forensic laboratory is advisable.

---

## 4. M3: Non-Destructive Processing Engine

### 4.1 Purpose and boundaries

M3 is the engine that runs every enhancement (stabilization, denoising, low-light restoration, deblurring, super-resolution and so on) while guaranteeing three things: the original is **never modified**, every step is **fully described by parameters**, and an independent expert can **replay the steps and obtain the same result**. This is what the problem statement means by *"enhancement steps saved as non-destructive overlay parameters over the untampered original"* and *"strict mathematical transparency"*.

|  | Description |
| --- | --- |
| **Inputs** | Verified original and working copy (M1, locked by M2), the operator's chosen operations and parameters |
| **Outputs** | Versioned recipes, rendered derived outputs (frames, clips, regions of interest), execution logs, math cards, replay bundles |
| **Calls** | M2 to register every output as a hash-linked artifact; M4, M5, M6, M7 to M9 supply the operations it runs |
| **Feeds** | M11 (tier labels and consistency scores), M12 (recipe and replay bundle in the court report) |

M3 does not decide *which* enhancement is good. It makes whatever is chosen **recorded, repeatable and explainable**.

### 4.2 The problems M3 must solve

| # | Problem | Why it hurts an investigation |
| --- | --- | --- |
| P1 | Conventional tools overwrite or re-export footage | The original is lost or cannot be shown to be unaltered |
| P2 | Enhancement is a black box ("the AI did it") | Courts reject results nobody can explain |
| P3 | Results cannot be reproduced | A defense expert who cannot repeat the work can dismiss it |
| P4 | Library and model versions drift | The same settings give different pixels a year later |
| P5 | AI models are non-deterministic | Two runs can give two different faces or plates |
| P6 | Generative and measurable methods get mixed | Invented detail can silently enter the evidence stream |
| P7 | Trial-and-error is hidden | Showing only the best of 50 attempts looks like cherry-picking |
| P8 | No way to undo, branch or compare | Investigators fear experimenting, so they get worse results |

### 4.3 Core idea: a recipe over an immutable original

Think of adjustment layers in a photo editor, but with cryptographic and scientific rigor. The footage never changes. A **recipe** (a small structured text file) describes a graph of operations. Outputs are *computed from* the original plus the recipe and can be deleted and regenerated at any time.

```
Original (locked, hash A)
   -> [Node 1: Stabilize]  -> [Node 2: Temporal denoise] -> [Node 3: Multi-frame SR on plate ROI]  -> Output X (hash X)
                                                         \-> [Node 3b: Lead-tier diffusion SR]    -> Output Y (hash Y, TAINTED: LEAD)
```

Because a recipe is just data, it can be saved, signed, diffed, shared with the defense and replayed on any machine.

### 4.4 The recipe specification

**Recipe = a directed acyclic graph (DAG) of nodes.** Each node stores everything needed to reproduce it.

| Field | Meaning |
| --- | --- |
| `node_id`, `recipe_id`, `version` | Identity; versions are immutable once saved |
| `operation` | Name from the operation registry (for example `temporal_median_denoise`) |
| `op_version` | Exact version of the operation's code |
| `params` | All parameters, validated against the operation's JSON Schema |
| `param_source` | `auto_estimated` (with estimator name) or `operator_set` (with operator ID and reason) |
| `inputs` | Parent node IDs plus the parent output hashes |
| `roi` | Region of interest (frame range and pixel box or track ID), if any |
| `determinism_class` | D0, D1 or D2 (see 4.6) |
| `tier` | `evidentiary` or `lead` |
| `model` | For learned ops: model name, version and **SHA-256 of the weights file** |
| `seed` | Random seed (where applicable) |
| `environment` | Container image digest, library versions, hardware and driver (recorded at execution) |
| `output_hash` | Hash of the produced output (filled after execution) |
| `node_hash` | Hash over all of the above plus the parent node hashes |

**Canonical form.** Recipes are serialised as canonical JSON (RFC 8785 style: sorted keys, fixed number formatting) before hashing, so the same recipe always has the same hash on any machine.

**Node hash (Merkle-DAG style):**

`node_hash = SHA256( canonical_json(node_without_output) || parent_node_hashes )`

Changing any parameter in any earlier node changes every downstream node hash, so a recipe cannot be edited quietly after the fact.

**Example recipe fragment:**

```json
{
  "recipe_id": "RCP-2026-000412-A",
  "original_sha256": "9f2c...e1a7",
  "nodes": [
    {
      "node_id": "n1", "operation": "stabilize_homography", "op_version": "1.3.0",
      "params": {"features": "ORB", "ransac_thresh_px": 3.0, "smooth": "kalman", "crop_policy": "min_crop"},
      "param_source": "auto_estimated:global_motion_v1",
      "determinism_class": "D0", "tier": "evidentiary",
      "inputs": ["original"]
    },
    {
      "node_id": "n2", "operation": "temporal_median_denoise", "op_version": "1.1.0",
      "params": {"window": 5, "motion_compensated": true},
      "param_source": "operator_set:SI_Sharma:noise_visible_in_dark_regions",
      "determinism_class": "D0", "tier": "evidentiary",
      "inputs": ["n1"]
    },
    {
      "node_id": "n3", "operation": "multiframe_sr", "op_version": "0.9.2",
      "params": {"scale": 4, "frames": 12, "lambda": 0.02, "solver": "cg", "iterations": 40},
      "roi": {"track_id": "veh_17", "box": "plate"},
      "determinism_class": "D0", "tier": "evidentiary",
      "inputs": ["n2"]
    }
  ]
}
```

### 4.5 The operation registry (every operation is a controlled plug-in)

No operation can run unless it is registered with a full **contract**:

- Name, version, author, license
- Parameter schema (types, ranges, defaults, units)
- Input and output types (frame, clip, ROI, mask, metadata)
- **Determinism class** and **tier**
- Link to its **math card** (see 4.7)
- For learned models: weights file hash, training data summary, known limitations, bias test results
- Validation record: results on benchmark data (see M11)

Example catalogue (operations come from M4 to M9):

| Operation | Module | Determinism | Tier |
| --- | --- | --- | --- |
| Deinterlace (yadif/bwdif) | M4 | D0 | Evidentiary |
| Homography stabilization | M4 | D0 | Evidentiary |
| Temporal median / mean denoise | M5 | D0 | Evidentiary |
| Gamma, CLAHE, Retinex tone mapping | M5 | D0 | Evidentiary |
| BM3D denoise | M5 | D0 or D1 | Evidentiary |
| Richardson-Lucy / Wiener deconvolution | M6 | D0 | Evidentiary |
| Multi-frame super-resolution (MAP) | M6 | D1 | Evidentiary (with consistency check) |
| Learned denoise/deblur (FastDVDnet, NAFNet) | M5, M6 | D1 | Lead by default |
| Real-ESRGAN, BasicVSR++ | M6 | D1 | Lead |
| Diffusion super-resolution, CodeFormer-style face restoration | M6, M9 | D2 | Lead (watermarked) |

### 4.6 Determinism and reproducibility engineering

Reproducibility is not automatic, especially with GPUs and AI. M3 defines three **determinism classes** and states honestly what each guarantees.

| Class | Meaning | Guarantee | Typical operations |
| --- | --- | --- | --- |
| **D0** | Bit-exact deterministic (integer or fixed-order floating-point on a reference CPU path) | Same inputs and recipe give a **bit-identical** output hash everywhere | Geometry, filters, tone mapping, deconvolution |
| **D1** | Deterministic given a fixed seed, software stack and hardware family | Identical on the reference environment; elsewhere **numerically close within a stated tolerance** | Iterative solvers on GPU, learned models |
| **D2** | Stochastic by design (sampling) | Not reproducible as a single output; the **stored output is the record**, and reproducibility is statistical (distribution of outputs over seeds) | Diffusion and GAN-style generation |

**Engineering measures:**

- **Pinned environments.** Every operation runs in a container image referenced by **digest** (not by a floating tag). Python dependencies are locked with hashes. FFmpeg, OpenCV, NumPy and PyTorch versions are fixed and recorded.
- **Seeds.** All random number sources (Python, NumPy, framework, data loaders) are seeded from the recorded seed. Parallel scheduling that changes summation order is disabled for D0 and D1 operations.
- **Deterministic algorithms.** Frameworks are configured for deterministic kernels (for example, deterministic algorithm modes and disabled auto-tuning), and fast math modes that change results (such as TF32) are turned off for evidentiary operations.
- **Reference CPU path.** Each evidentiary operation has a CPU reference implementation. GPU versions are accepted only if they match the reference within tolerance, and the reference result is what the replay bundle checks against.
- **High-precision intermediates.** Intermediate results are kept as 16-bit or 32-bit float, not rounded to 8 bits between steps, so rounding noise does not accumulate or vary.
- **Hardware record.** CPU and GPU model, driver and library versions are logged with each execution.
- **Weights integrity.** A learned model whose weights hash does not match the registry is refused.

**Honest statement for the report:** D0 results are bit-identical on replay. D1 results are reproducible on the reference environment and within a stated tolerance elsewhere. D2 results are never presented as evidence, only as investigative leads, with the exact stored output preserved.

### 4.7 Mathematical transparency: the Math Card

Every operation ships with a **Math Card**, a one-page, plain-language and equation-level description that an examiner can read and challenge. The UI shows it beside the result (an "Explain this step" panel), and M12 includes it in the report.

**Math Card template:** purpose; the degradation or image model assumed; the equations; what each parameter means and its units; the solver or algorithm; assumptions and when they fail; what the operation can and cannot recover; known artifacts; validation results; references.

**Example 1: Temporal median denoise.** For pixel position *p* in aligned frame *t*, output = median of the values at *p* over frames *t-k .. t+k*. Assumption: the scene is static after alignment and noise is independent between frames. Failure mode: moving objects are removed or ghosted unless motion compensation is on. Recovers only information actually present in several frames; creates none.

**Example 2: Richardson-Lucy deconvolution.** Observation model `y = h * x + n`, where `h` is the blur kernel (estimated from measured motion) and `n` is noise. Iteration: `x_(k+1) = x_k * ( h_flipped * ( y / (h * x_k) ) )`. Parameters: kernel length and angle, iteration count. Failure mode: noise amplification and ringing with too many iterations, so the iteration count is bounded and reported.

**Example 3: Multi-frame super-resolution (the forensically valuable method).** Each observed low-resolution frame *k* is modelled as `y_k = D B M_k x + n_k`, where `x` is the unknown high-resolution image, `M_k` the estimated motion (sub-pixel shift or homography), `B` the camera blur and `D` the downsampling. The solver finds

`x_hat = argmin_x  sum_k || y_k - D B M_k x ||^2  +  lambda * R(x)`

where `R(x)` is a mild smoothness prior and `lambda` its weight. The first term forces the answer to agree with **real observations**; the prior only stabilises the solution. The **data-consistency check** then re-degrades `x_hat` and confirms it reproduces the observed frames within noise, and the residual is reported to M11. Failure modes: wrong motion estimates, too few frames, and an over-strong prior.

**Example 4: Learned or generative models.** The card states plainly: *"This model fills in detail from patterns in its training data. Detail not present in the footage may be invented. Output is a lead only."* It lists training data, known failure cases and bias test results.

**Parameter provenance.** For every parameter the recipe records *how it was chosen*: automatically estimated (and by which estimator) or set by a named operator with a recorded reason. This answers the common cross-examination question, "Who picked these numbers, and why?"

### 4.8 Execution engine

```
Recipe (DAG)
   -> Validator (schema, operation exists, weights hash, tier policy)
   -> Planner (topological order, cache lookup by node_hash, ROI/keyframe selection)
   -> Scheduler (job queue; CPU and GPU workers)
   -> Sandboxed worker (pinned container, read-only original, write-only scratch)
   -> Output writer (content-addressed storage, hash computed)
   -> Registration (M2: artifact record with parent hash, recipe hash, output hash, operator, time)
   -> Execution log (timings, environment, metrics, warnings)
```

- **Content-addressed caching.** Output is stored under its hash, and a node with an identical `node_hash` is never recomputed. This speeds up interactive work and makes results self-verifying.
- **ROI and keyframe processing.** Heavy operations (multi-frame SR, diffusion) run on the selected region and frames only, which keeps GPU cost manageable.
- **Preview versus final mode.** Preview runs at reduced size or fewer iterations for speed and is **stamped "PREVIEW, NOT FOR EVIDENCE"**. Only a full-quality run with the recipe frozen can be used in a report.
- **Isolation.** Workers have no network access, see the original only through a read-only mount, and cannot touch the evidence store directly.
- **Failure handling.** A failed node leaves no partial output; the error is logged; downstream nodes do not run.

### 4.9 Tiers and taint propagation (guarding against hallucinated evidence)

Every node is tagged `evidentiary` or `lead`. M3 enforces a policy:

- **Taint propagation:** if any ancestor node is `lead`, every downstream output is automatically `lead`, however many measurable steps follow. A diffusion-upscaled image cannot be "cleaned up" by a later deterministic step into something that looks evidentiary.
- **Forbidden combinations:** a recipe marked "evidentiary" cannot contain a D2 or generative node. The validator rejects it.
- **Visible marking:** lead outputs carry a burned-in watermark ("AI-ENHANCED, NOT EVIDENCE, FOR LEADS ONLY") and a tier badge in the UI, and are excluded from the court report unless a reviewer explicitly includes them with the label.
- **Promotion is impossible:** there is no operation or setting that converts a lead output to evidentiary.

### 4.10 Versioning, branching and the attempt log

- **Immutable versions.** A saved recipe version never changes. Editing creates a new version; "finalised" recipes are sealed and signed by the operator through M2.
- **Branches.** An investigator can fork a recipe to try, for example, a stronger denoise, and compare branches side by side with a diff of parameters and outputs.
- **Attempt log (anti cherry-picking).** *Every* recipe version that was run, including abandoned ones, is retained in the audit trail. The report states how many variants were tried and how the final one was chosen. A parameter **sensitivity sweep** (results at, for example, plus and minus 20 percent of a key parameter) can be attached to show the conclusion does not depend on a lucky setting.
- **Undo** is simply moving the pointer to an earlier recipe version. Nothing is destroyed.

### 4.11 Independent replay

M3 produces a **Replay Bundle** for the court and the defense expert:

1. Original file hash (and instructions to obtain the verified original)
2. The recipe (canonical JSON) and its hash
3. Container image digest and an offline-importable image or build file
4. Model weight files (or their hashes plus a source) for learned operations
5. A `replay` command that executes the recipe and compares every output hash to the recorded hash
6. Math cards for each operation used

**Replay outcome per node:** `IDENTICAL` (bit-exact, D0), `WITHIN TOLERANCE` (D1, with the measured difference), or `NOT REPRODUCIBLE BY DESIGN` (D2, stored output used). The overall result is printed in the report.

### 4.12 Data model

| Table | Key fields |
| --- | --- |
| `recipe` | id, evidence\_id, version, parent\_version, status (draft/sealed), recipe\_hash, created\_by, sealed\_signature |
| `recipe_node` | recipe\_id, node\_id, operation, op\_version, params\_json, param\_source, tier, determinism\_class, node\_hash |
| `operation_registry` | name, version, schema, determinism\_class, tier, math\_card\_uri, weights\_hash, validation\_summary |
| `execution` | node\_hash, status, started, finished, environment\_json, metrics\_json, warnings, output\_hash |
| `output_artifact` | output\_hash, storage\_uri, type, tier, parent\_hashes, registered\_in\_m2 |
| `attempt_log` | evidence\_id, recipe\_version, run\_by, purpose, outcome |

### 4.13 Interfaces and user interface

**API:** `POST /recipes` (create), `POST /recipes/{id}/nodes` (add node), `POST /recipes/{id}/run` (execute), `POST /recipes/{id}/seal`, `GET /recipes/{id}/diff?against=...`, `GET /recipes/{id}/replay-bundle`, `GET /operations` (registry).

**UI:** a layer-style pipeline panel (add, reorder, toggle, tune each step), live before and after slider with the original always one click away, an "Explain this step" math-card panel, a tier badge on every output, a hash badge showing the original's verified status from M2, and a recipe history with compare.

### 4.14 Testing and acceptance criteria

| Test | Pass condition |
| --- | --- |
| Original untouched | After any workload, the original's hash and storage lock state are unchanged |
| D0 replay | Re-running a D0 recipe on a clean machine reproduces every output hash exactly |
| D1 tolerance | GPU and CPU reference outputs differ by less than the stated tolerance |
| Recipe tamper evidence | Editing any parameter in a sealed recipe changes its hash and invalidates the signature |
| Taint propagation | A recipe containing a lead node produces only lead outputs; an evidentiary recipe containing D2 is rejected |
| Weights integrity | A model file with a wrong hash is refused |
| Cache correctness | An identical node hash returns the cached output; a changed parameter forces recomputation |
| Isolation | A worker cannot write to the evidence store or open a network connection |
| Attempt log | Abandoned recipe versions appear in the audit trail and in the report summary |
| Replay bundle | A third party can replay a case from the bundle alone and gets the documented verdict per node |

### 4.15 Build plan and risks

| Stage | Work | Priority |
| --- | --- | --- |
| 1 | Recipe schema, canonical hashing, linear pipeline of 3 to 4 D0 operations (denoise, gamma/CLAHE, stabilize) | Must |
| 2 | Output registration with M2, read-only original, execution log | Must |
| 3 | Math cards and the "Explain this step" panel | Must |
| 4 | Replay command and a replay bundle with hash comparison | Must |
| 5 | Tier tagging, taint propagation, watermarking of lead outputs | Should |
| 6 | Multi-frame super-resolution with data-consistency check | Should |
| 7 | DAG branching, diff view, attempt log, sensitivity sweep, GPU workers and caching | Nice to have |

**Risks and limits (state these openly):**

- **Bit-exact reproducibility is not possible for every GPU or AI operation.** The class system exists to say exactly what is guaranteed instead of overclaiming.
- **A reproducible result is not automatically a correct one.** Replay proves *what was done*, while correctness is checked by M11 (consistency checks and benchmarking).
- **Heavy operations are expensive.** ROI and keyframe processing, caching and a queue are essential for usable response times.
- **Operator choices still matter.** Parameter provenance and the attempt log make those choices visible and challengeable instead of hiding them.

---

## 5. How M1, M2 and M3 Work Together

### 5.1 End-to-end walkthrough (one case)

| Step | What happens | Module |
| --- | --- | --- |
| 1 | Officer seizes the DVR, fills the acquisition form, photographs the DVR clock beside a phone clock | M1 (wizard) |
| 2 | Footage is uploaded; the first operation on the bytes is hashing, with the officer's on-site hash compared | M2 |
| 3 | Format is identified and decoded through the least invasive tier; original is copied to write-once storage | M1, M2 |
| 4 | Streams, GOP data and the corrected timeline are recorded; continuity and quality reports are produced | M1 |
| 5 | Packet and frame hashes, the hash chain, the Merkle root are computed; the investigator signs the manifest and a trusted timestamp is obtained | M2 |
| 6 | Investigator builds a recipe: stabilise, denoise, brighten, multi-frame SR on the plate region | M3 (with M4 to M6) |
| 7 | Each output is computed in a sandbox from the read-only original; its hash and parent link are registered in the audit log | M3, M2 |
| 8 | A lead-tier AI upscale is also tried; it is tagged, watermarked and kept out of the evidentiary stream | M3 |
| 9 | Recipe is sealed and signed; a replay bundle and verification bundle are generated | M3, M2 |
| 10 | A defense expert replays the recipe and re-verifies the chain with no access to our servers | M3, M2 |

### 5.2 Which problem-statement requirement each module satisfies

| Requirement in the problem statement | Satisfied by |
| --- | --- |
| Footage from any commercial CCTV, especially night-vision DVR feeds | M1 |
| Frame-by-frame SHA-256 hash logging | M2 (sections 3.5 and 3.6) |
| Untampered original footage | M2 (sections 3.4 and 3.9) |
| Enhancement steps saved as non-destructive overlay parameters | M3 (sections 4.3 and 4.4) |
| Strict mathematical transparency | M3 (section 4.7, math cards) plus M2 (open, standard primitives) |
| Visual evidence integrity for court presentation | M2 verification and M3 replay bundle |
| Reproducibility by a third party | M3 (sections 4.6 and 4.11) |
| No hallucinated biometric detail entering the evidence stream | M3 tiering and taint propagation, enforced with M11 |
| Admissibility support (Section 63 certificate data) | M2 (hash values and verification results) feeding M12 |

### 5.3 Contracts between the modules

| From | To | Contract |
| --- | --- | --- |
| M1 | M2 | Raw bytes are passed to M2 first; M2 returns file hashes before M1 decodes anything |
| M2 | M1 | Read-only handle to the locked original; verify-on-read on every access |
| M1 | M3 | Working copy, frame index with stable frame IDs, stream records and clock corrections |
| M3 | M2 | Every output registered with parent hash, recipe hash, output hash, operator and time |
| M3 | M11 | Tier labels, determinism classes, consistency scores and the attempt log summary |
| M2 and M3 | M12 | Verification result, hash values, chain-of-custody log, recipe, math cards and replay bundle |

---

## 6. Combined Build Order and Demo Script

### 6.1 Recommended build order for M1 to M3

| Phase | Work | Result |
| --- | --- | --- |
| 1 | M2 file hashing and manifest; M1 FFmpeg ingestion and frame index | Upload gives a hashed, decoded, indexed video |
| 2 | M2 frame hash chain and standalone verifier | Tamper detection works and can be shown |
| 3 | M3 recipe schema, two or three D0 operations, read-only original | First non-destructive enhancement with a recipe |
| 4 | M3 output registration with M2, math cards, replay command | Reproducible, explainable output |
| 5 | M1 OSD clock correction, continuity report; M2 signing and timestamp, audit log | Defensible timeline and attribution |
| 6 | M3 tiering, taint propagation, multi-frame SR; M2 Merkle proofs and write-once storage | Hallucination guard and clip proofs |
| 7 | Hardening: sandboxes, GPU workers, caching, key management, vendor converters | Production readiness |

### 6.2 Three-minute demo that proves the foundation

1. **Upload** a night CCTV clip. The platform shows its SHA-256, format, GOP structure and a corrected timeline with an uncertainty bound.
2. **Enhance** it: stabilise, denoise, brighten. The original stays visible and untouched, and the recipe appears as a short list of parameters with a math card for each step.
3. **Tamper**: change one pixel in frame 1203 of the stored copy. The verifier reports FAIL at frame 1203. Then delete a frame, and the verifier reports the break at that index.
4. **Replay**: run the replay command on a second machine and show every output hash matching.
5. **Show the guard**: add a diffusion upscale node, see its output stamped as a lead, and show it excluded from the evidentiary report.

This sequence demonstrates the three claims the judges care most about: the evidence cannot be altered unnoticed, the enhancement is fully explained, and anyone can repeat it.
