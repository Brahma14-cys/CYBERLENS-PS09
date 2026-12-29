# PS-09: Tools and Models by Module

*Every tool, library and model in the plan, and the module that uses it.*

## 1. Tools and Models Module-wise

### M1: Ingestion & Normalization

| Tool / Model | Purpose |
| --- | --- |
| FFmpeg / ffprobe | Decode, remux, probe streams and metadata |
| PyAV | Python access to packets and frames |
| MediaInfo | Extra container and codec metadata |
| libmagic (python-magic) | File signature detection |
| Vendor SDKs / converters (Hikvision, Dahua, CP Plus and others) | Open proprietary DVR formats (run in a sandbox) |
| Tesseract or PaddleOCR | Read the burned-in timestamp (OSD) |
| OpenCV | Frame handling, quality metrics (blur, noise, brightness) |
| NumPy / SciPy | Metric calculations |
| FFV1 codec / PNG-TIFF sequences | Lossless working copy |
| Docker / microVM sandbox | Isolate untrusted vendor tools |

### M2: Evidence Integrity & Chain of Custody

| Tool / Model | Purpose |
| --- | --- |
| Python `hashlib` (SHA-256, SHA3-256) | File, packet and frame hashing |
| `cryptography` library (Ed25519) | Digital signatures |
| RFC 3161 Time-Stamp Authority client | Trusted timestamps |
| X.509 Digital Signature Certificate (licensed CA) | Legally recognised signing (optional) |
| Merkle tree (custom or library) | Clip inclusion proofs |
| MinIO or S3 with Object Lock | Write-once evidence storage |
| AWS KMS / HashiCorp Vault / HSM | Key storage |
| PostgreSQL | Audit log, manifests, custody records |
| Standalone Python verifier (standard library only) | Independent verification by third parties |
| TLS 1.3, AES-256-GCM | Encryption in transit and at rest |

### M3: Non-Destructive Processing Engine

| Tool / Model | Purpose |
| --- | --- |
| FastAPI | Recipe and engine API |
| Celery + Redis (or RQ) | Job queue and workers |
| Docker (images pinned by digest) | Reproducible execution environments |
| JSON Schema | Parameter and recipe validation |
| Canonical JSON (RFC 8785 style) | Stable recipe hashing |
| PostgreSQL | Recipes, nodes, execution logs, attempt log |
| Content-addressed object storage | Output cache and artifacts |
| PyTorch deterministic mode settings | Reproducibility for learned operations |

### M4: Geometric Restoration

| Tool / Model | Purpose |
| --- | --- |
| OpenCV (ORB / SIFT features) | Feature tracking |
| RANSAC homography | Robust motion estimation |
| Kalman filter / low-pass smoothing | Trajectory smoothing |
| Optical flow (Farneback / RAFT) | Fallback motion estimation |
| yadif / bwdif (FFmpeg) | Deinterlacing |
| Rolling-shutter correction routines | Skew removal |

### M5: Photometric Restoration

| Tool / Model | Purpose |
| --- | --- |
| Temporal median / mean filters | Safest denoising using real frame data |
| BM3D | Classical denoising |
| FastDVDnet | Learned video denoising (lead tier by default) |
| Gamma, CLAHE | Contrast and brightness |
| Retinex-based enhancement | Low-light restoration |
| Zero-DCE / RetinexFormer | Learned low-light enhancement (lead tier) |
| Dark-channel prior dehazing | Fog and haze removal |
| Learned de-raining models | Rain removal (lead tier) |
| Local tone mapping | Headlight glare and highlight recovery |

### M6: Detail Restoration (Deblur and Super-Resolution)

| Tool / Model | Purpose |
| --- | --- |
| Richardson-Lucy / Wiener deconvolution | Deblur with an estimated blur kernel |
| Multi-frame MAP super-resolution (custom, conjugate-gradient solver) | Evidentiary super-resolution from aligned frames |
| Deblocking filters | Compression artifact reduction |
| NAFNet / Restormer | Learned deblurring (lead tier) |
| Real-ESRGAN | Learned super-resolution (lead tier) |
| BasicVSR++ | Learned video super-resolution (lead tier) |
| Diffusion-based super-resolution | Generative super-resolution (lead tier, watermarked) |
| BasicSR / MMagic | Training and inference framework |
| PyTorch, ONNX Runtime, TensorRT | Model execution |

### M7: Detection and Tracking

| Tool / Model | Purpose |
| --- | --- |
| YOLO family (YOLOv8 or newer) / RT-DETR | Detect persons, cars, two-wheelers, autos, trucks, helmets |
| ByteTrack (or DeepSORT) | Persistent object tracking |
| CVAT / Label Studio | Annotating Indian traffic data |
| MLflow | Experiment tracking |

### M8: ALPR (License Plates)

| Tool / Model | Purpose |
| --- | --- |
| YOLO-based plate detector | Locate plates |
| OpenCV homography | Perspective rectification |
| PARSeq / CRNN / TrOCR | Plate text recognition (fine-tuned on Indian plates) |
| PaddleOCR | Alternative OCR baseline |
| Regex / rule engine (Indian format: state, RTO, series, number) | Format validation and character-confusion correction (8/B, 0/O, 1/I, 5/S) |
| Multi-frame fusion (from M6) | Combine sharp frames of the same plate |
| Fuzzy / pattern search against vehicle database | Partial-plate lookup |

### M9: Face Enhancement

| Tool / Model | Purpose |
| --- | --- |
| RetinaFace / SCRFD | Face detection |
| Face quality assessment model | Best-frame selection (pose, sharpness) |
| Landmark alignment | Face alignment |
| Multi-frame fusion, denoise, deblur (from M5 and M6) | Evidentiary-tier improvement |
| CodeFormer / GFPGAN-style restoration | Generative restoration (lead tier only, watermarked) |
| ArcFace-style embedding model | Face similarity scoring (lead for human review) |
| Bias test sets across skin tones, lighting, age | Fairness evaluation |

### M10: Multi-Camera Re-ID

| Tool / Model | Purpose |
| --- | --- |
| OSNet / TransReID / CLIP-ReID | Person appearance embeddings |
| VeRi-style vehicle Re-ID models | Vehicle embeddings (type, colour, damage, stickers) |
| torchreid | Re-ID training and evaluation toolkit |
| FAISS | Fast embedding similarity search |
| Camera graph (NetworkX) | Spatio-temporal filtering (distance and travel time) |
| Clock offsets from M1 | Timeline alignment across cameras |
| Colour normalisation routines | Cross-camera colour consistency |
| Mapping library (Leaflet or Mapbox) | Route and map view |

### M11: Trust and Validation Layer

| Tool / Model | Purpose |
| --- | --- |
| PyTorch model ensembles / multi-seed sampling | Uncertainty maps |
| Re-degradation (data-consistency) check | Verify outputs match observed frames |
| PSNR / SSIM metrics (scikit-image) | Image quality benchmarks |
| Character error rate and exact-match scoring | ALPR benchmarks |
| Face verification accuracy tests | Face benchmark |
| Synthetic degradation pipeline (blur, noise, low-light, compression) | Ground-truth test data |
| Watermarking routine (OpenCV / PIL) | Mark lead-tier outputs |
| MLflow / Weights & Biases | Benchmark tracking |

### M12: Forensic Reporting and Legal Compliance

| Tool / Model | Purpose |
| --- | --- |
| WeasyPrint or ReportLab | Generate PDF reports |
| Jinja2 | Report templates |
| Section 63 BSA certificate template | Certificate fields filled from M2 data (wording to be confirmed with legal counsel) |
| PDF signing (Ed25519 or X.509 certificate) | Signed report |
| Verification bundle packager | Hashes, recipe, replay command, verifier script |
| Matplotlib / Plotly | Charts for confidence and error rates |

### M13: Platform, Access Control and Deployment

| Tool / Model | Purpose |
| --- | --- |
| React | Web interface (frame viewer, before/after slider, timeline) |
| FastAPI | Backend API |
| PostgreSQL | Case and user data |
| Keycloak | Role-based access and MFA |
| Docker and Docker Compose | Packaging and deployment |
| Kubernetes (optional) | Scaling |
| NVIDIA GPU server with ONNX Runtime / Triton | On-prem model serving |
| Prometheus, Grafana, OpenTelemetry | Monitoring and logging |
| GitHub Actions + pytest | Automated testing |
| HashiCorp Vault / cloud KMS | Secrets and key management |

---

## 2. Quick Index: Which Tool Is Used in Which Modules

| Tool / Model | Modules |
| --- | --- |
| FFmpeg / ffprobe | M1, M4 |
| PyAV | M1, M2 |
| OpenCV | M1, M4, M8, M11 |
| PostgreSQL | M1, M2, M3, M13 |
| Docker | M1, M3, M13 |
| FastAPI | M1, M3, M13 |
| Celery + Redis | M1, M3 |
| MinIO / S3 (Object Lock) | M2, M3 |
| SHA-256 / SHA3-256 (`hashlib`) | M2, M3, M12 |
| Ed25519 (`cryptography`) | M2, M3, M12 |
| KMS / Vault / HSM | M2, M13 |
| PyTorch | M3, M5, M6, M7, M8, M9, M10, M11 |
| ONNX Runtime / TensorRT / Triton | M6, M7, M8, M13 |
| YOLO family / RT-DETR | M7, M8 |
| ByteTrack | M7, M10 |
| PARSeq / CRNN / TrOCR / PaddleOCR | M1 (timestamp OCR), M8 |
| Multi-frame super-resolution (custom) | M6, M8, M9 |
| Real-ESRGAN / BasicVSR++ / diffusion SR | M6 (lead tier) |
| CodeFormer / GFPGAN-style models | M9 (lead tier) |
| OSNet / TransReID / FAISS | M10 |
| MLflow / Weights & Biases | M7, M11 |
| CVAT / Label Studio | M7, M8, M9 |
| WeasyPrint / ReportLab | M12 |
| React | M13 |
| Keycloak | M13 |

---

## 3. Licence Check Before Use

Please verify current licence terms for these before committing, especially for government or commercial use: Ultralytics YOLO (AGPL), MinIO (AGPL), CodeFormer and some pretrained face models such as certain InsightFace weights (non-commercial terms), and FFmpeg (LGPL or GPL depending on the build).
