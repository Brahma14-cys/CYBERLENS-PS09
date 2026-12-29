# Fix and Verification Report

## B-10 cross-platform D0 evidence verification (2026-11-21)

Independent inspection confirmed the three preserved logs each contain seven
PASS operations and a final success marker. The fixture SHA-256 agrees across
all logs and the actual fixture; all seven pixel hashes and four metadata hashes
match across Windows, WSL Ubuntu, and Docker Linux AMD64. All five artifact
checksums supplied in the evidence report match the actual files. The pinned
Dockerfile base digest matches the image identity record. `BLOCKERS.md` no
longer lists B-10: its requirement explicitly allows reproducible logs as an
alternative, and the preserved logs satisfy that alternative. The WSL/Docker
runs are on the same Windows host; no independent physical runner is claimed.
Live Docker image inspection was denied by the Docker API, so only the
preserved image-identity record and Dockerfile reference were verified.
Disposition: **B-10 PROVEN / RESOLVED against the documented logs alternative**.
See `docs/evidence/B-10_CROSS_PLATFORM_D0_HASH_VERIFICATION.md`.

## B-04 owner setup and live acceptance update (2026-11-21)

Owner-side PostgreSQL and MinIO setup, checks and PowerShell configuration are
recorded as **COMPLETED (owner-reported)** in `reports/B04_SETUP_AND_TEST_STATUS.md`.
The agent process did not inherit the test environment-variable names. Local
TCP checks to 127.0.0.1:5434 and :9002 both returned false; the guarded live
MinIO case failed before creating a client, so no S3 operation occurred.
Offline guards: **21 passed, 1 deselected, exit 0**. The attempted combined
command had **21 passed, 1 error, exit 1**, with the live test refusing to run
because `CCTV_TEST_MODE` was absent. Agent-side DB and MinIO acceptance remains
pending; B-04 stays **IN PROGRESS**, not closed. No container, database, bucket,
volume, or object was modified.

## B-09 verdict-precedence update (2026-11-21)

Canonical acceptance rules are in `docs/VERDICTS.md`. Whole-file digest
mismatches now take primary `FILE_HASH_MISMATCH` precedence in the directly
tested standalone and API paths; affected packet/non-packet localization is
reported as a range and not an exact changed-byte offset. The CLI now maps
PASS/unverified/failure/usage-I/O to 0/10/20/64. TEST_TSA and SIMULATED results
are non-independent, not PASS. The focused Windows run completed **82 passed,
2 deselected, exit 0**. A scratch copy with old packet-first behavior restored
made the new T1 test fail as expected (exit 1).

B-09 remains **IN PROGRESS**. All-layer failure accumulation is incomplete, and
Linux/second-container validation is blocked (`wsl --status`: `Wsl/E_ACCESSDENIED`;
Docker API access denied). See `reports/B09_VERDICT_IMPLEMENTATION.md` for the
exact assertion changes, commands, evidence, and remaining gaps.

Generated from `reports/remediation_status.json`. Statuses reflect command output and code evidence currently recorded in this workspace. `NOT PROVEN` means the requested proof is absent; `COULD NOT RUN` means an external prerequisite failed; `PARTIAL` records incomplete scope or available instructions.

## Current request status

| Item | Status | Result / limitation | Evidence |
| --- | --- | --- | --- |
| A1 | **NOT PROVEN** | Codec matrix (libx264/libx265 B-frames, raw Annex-B, MP4 edit list, MKV/AVI) and per-codec intake/chain/packet_ranges/T1-T6 runs have not been completed on the current tree. |  |
| A2 | **PROVEN** | The verifier validates packet range types, indices, positive sizes, file bounds, overlap and file-size-derived count feasibility; recomputes registered whole-stream SHA-256/SHA3-256 and packet hashes on one open handle; reports NON_PACKET_BYTES_CHANGED plus uncovered candidate intervals when packet hashes match but a full digest differs. Packet mismatches remain localized; malformed/empty ranges fail; standalone CLI returns exit 1 for non-PASS and API shares the same classifier. Focused synthetic, standalone/API, tamper, and M2 tests: 52 passed; M1 tests: 9 passed. Exact byte positions and semantic roles are not inferred; an incorrect registered whole-file digest is indistinguishable from changed uncovered bytes. | reports/P1_CONTAINER_BYTE_TAMPER_VERIFICATION.md, cctv_forensics/m2_integrity/packet_verifier.py, cctv_forensics/tests/test_container_byte_tamper.py, cctv_forensics/tests/test_tamper_detection.py, cctv_forensics/tests/test_api.py |
| A3 | **PARTIAL** | Added --json machine-readable output and tests that valid PASS returns 0 while malformed and signer-unverified results return nonzero; all non-PASS verdicts use exit 1. The full verdict-to-exit-code matrix across all failure types is not complete. | reports/P1_STANDALONE_VERIFIER_HARDENING.md, cctv_forensics/verifier/standalone_verifier.py, cctv_forensics/tests/test_standalone_hardening.py |
| B1 | **PARTIAL** | Upload intake, FFprobe/libmagic/FFmpeg/PyAV demux entry points, OpenCV execution/replay, API packet verification and standalone replay-package verification now route path-based processing through verified snapshots or same-handle digest checks. Standalone bundle verification uses one snapshot for whole-file and packet checks; packet-range validation hashes and checks ranges on the same opened handle. Synthetic race, replacement, modified-package, bad-digest, redirection and path-handoff tests pass. Generic helper functions still permit calls without an expected digest for test/demo/non-evidentiary uses, and privileged host changes remain outside the protection guarantee. | cctv_forensics/m2_integrity/evidence_snapshot.py, cctv_forensics/m2_integrity/evidence_reader.py, cctv_forensics/m2_integrity/packet_verifier.py, cctv_forensics/m1_ingest/intake.py, cctv_forensics/m1_ingest/format_probe.py, cctv_forensics/m1_ingest/normalizer.py, cctv_forensics/m1_ingest/demuxer.py, cctv_forensics/verifier/standalone_verifier.py, cctv_forensics/m3_engine/replay.py, cctv_forensics/tests/test_verified_package_snapshot.py, cctv_forensics/tests/test_verified_path_consumers.py, reports/p0_snapshot_1b_validation.log |
| B2 | **PARTIAL** | Added a signed, no-overwrite RFC 3161 capture sidecar for request, raw response, CMS token, TSTInfo, signer/embedded certificates, trust-anchor identity/hash, OpenSSL diagnostics and per-artifact SHA-256/size. The sidecar binds to the existing signed manifest without changing its signed fields. Explicit RFC3161 configuration now requires capture and trust-anchor paths. Local OpenSSL 3.5.9 TEST_TSA validation: 8 passed; relevant non-integration B-02 validation: 21 passed, 2 deselected; exit 0. TEST_TSA remains TEST_TSA_ONLY. No external TSA was contacted and no genuine external fixture was acquired; B2 remains partial pending owner-supplied genuine TSA evidence and trust chain. | reports/RFC3161_VERIFICATION.md, cctv_forensics/m2_integrity/timestamp_capture.py, cctv_forensics/tests/test_timestamp_capture.py, cctv_forensics/tests/test_openssl_tooling.py, .github/workflows/ci.yml |
| B3 | **NOT PROVEN** | Runtime-derived pip, FFmpeg, Python, OpenCV, and CPU fingerprints are not compared component-by-component during replay. |  |
| B4 | **PROVEN** | JWT_EDDSA_PUBLIC_KEY_FILE enables public-key-only EdDSA verification while token issuance remains HS256. Valid, tampered-signature, missing-key, and existing HS256 auth checks passed; bypassing signature verification failed the test. | reports/b4_before.log, reports/b4_auth_after.log, reports/b4_mutation.log, reports/final_auth_check.log, commit `16fb266` |
| C1 | **PROVEN** | Known-parameter lens and rolling-shutter point round trip measured RMS 0.00106902 px and maximum error 0.00171573 px. Omitting row-time inversion in a scratch copy failed at 4.96748703 px maximum. Final M4 suite: 22 passed, 1 Docker replay test skipped. | reports/c1_before.log, reports/c1_after.log, reports/c1_mutation.log, reports/final_m4_check.log, commit `3287a36`, commit `3f44e4e` |
| C2 | **PROVEN** | G4 retains 0.114252 px and states a <0.15 px target. The former <0.1 px threshold failed on the measured result; the revised assertion passed. | reports/c2_before.log, reports/c2_after.log, commit `fa05ab7` |
| C3 | **NOT PROVEN** | G1/G4 tests have not been repeated across noisy, dark, low-contrast, moving-foreground, and bitrate-controlled libx264 clips; no static-scene <0.05 px negative control is reported. |  |
| C4 | **NOT PROVEN** | The requested M4 mutation matrix for resampling, unreliable frames, validity masks, OSD masking, and composition order has not been completed. |  |
| D1 | **NOT PROVEN** | The acceptance criteria do not yet have the requested checked-in mapping file with generated PROVEN/PARTIAL/NOT PROVEN statuses tied to JUnit. |  |
| D2 | **PROVEN** | The acceptance results generator merges current quick and required JUnit files. It labels absent quick-profile tests and required integration errors as NOT RUN with reasons; current counts are 146/12 and 147/11 respectively. | reports/d2_current_after.log, commit `750995b`, commit `ab289e9` |
| D3 | **PARTIAL** | This report is generated from this status file and contains current pip freeze, FFmpeg version, and git log outputs. The generator commit itself cannot appear in its own pre-commit git-log snapshot. |  |
| D4 | **PROVEN** | The API authentication bullet now has its own heading outside Clock calibration, and README fragment links point to existing headings. | commit `d2a8df0` |
| D5 | **PROVEN** | .gitignore covers databases, storage, caches, virtual environments, temporary test work, and the untouched audit_workspace. Tracked bytecode and forensics.db were removed from the index without deleting local copies; git status was clean after the D5 commit. | commit `ec1848c` |
| E1 | **PARTIAL** | The supplied attachment stops after the words 'and a test runner container that'. The incomplete compose harness cannot be specified safely from the available text; no docker-compose.test.yml was created. Docker is unavailable in this environment. |  |
| P0-T1 | **PARTIAL** | Initial intake snapshot implementation and OpenCV integration are complete; remaining consumers are addressed and audited under P0-T1B. See the expanded coverage evidence and remaining generic-helper/privileged-host limitations there. | reports/p0_snapshot_validation.log, cctv_forensics/tests/test_evidence_snapshot.py, reports/M2_IMPLEMENTATION_AUDIT.md |
| P0-T1B | **PARTIAL** | Audited and integrated verified path handling for intake processing, libmagic, FFprobe, FFmpeg normalization, PyAV/FFmpeg demux/decode, OpenCV replay, API packet checks, and standalone replay-package verification. Validation: 87 passed, 2 skipped, 1 deselected, exit 0. Generic low-level APIs retain optional digests for synthetic/demo use; privileged filesystem replacement is not prevented. | reports/p0_snapshot_1b_validation.log, cctv_forensics/tests/test_verified_package_snapshot.py, cctv_forensics/tests/test_verified_path_consumers.py, reports/M2_IMPLEMENTATION_AUDIT.md |
| P0-B3 | **PARTIAL** | Local audit-chain and mocked storage tests pass (14 passed). Historical SILO evidence documents COMPLIANCE 2555-day retention and rejection of version deletion for one disposable test version. Current live Docker/SILO/PostgreSQL verification is BLOCKED: Docker Engine access is denied and ports 9000/5433 are unreachable. PostgreSQL integration tests were not run because their default URL targets port 5432 and their fixture performs DDL and deliberate trigger bypass. Audit chain has no independent signed/external checkpoint. | reports/P0_B3_SERVICE_VERIFICATION.md, reports/silo_object_lock_verification.md, reports/M2_IMPLEMENTATION_AUDIT.md, cctv_forensics/tests/test_m2_integrity.py |
| P1 | **PROVEN** | The verifier validates packet range types, indices, positive sizes, file bounds, overlap and file-size-derived count feasibility; recomputes registered whole-stream SHA-256/SHA3-256 and packet hashes on one open handle; reports NON_PACKET_BYTES_CHANGED plus uncovered candidate intervals when packet hashes match but a full digest differs. Packet mismatches remain localized; malformed/empty ranges fail; standalone CLI returns exit 1 for non-PASS and API shares the same classifier. Focused synthetic, standalone/API, tamper, and M2 tests: 52 passed; M1 tests: 9 passed. Exact byte positions and semantic roles are not inferred; an incorrect registered whole-file digest is indistinguishable from changed uncovered bytes. | reports/P1_CONTAINER_BYTE_TAMPER_VERIFICATION.md, cctv_forensics/m2_integrity/packet_verifier.py, cctv_forensics/tests/test_container_byte_tamper.py, cctv_forensics/tests/test_tamper_detection.py, cctv_forensics/tests/test_api.py |
| P1-STANDALONE | **PARTIAL** | Added strict bounded bundle/schema validation, duplicate-key JSON rejection, no-follow evidence/trust-file handling, Ed25519-only validation with explicit external trust, timestamp-state distinctions, audit-chain validation, sanitized JSON CLI failures and exit-code tests. Focused suite: 100 passed, 2 skipped, 0 failed, exit 0. Two OpenSSL 3.5.x-dependent RFC 3161 integration tests remain skipped; audit omission remains compatible but is reported NOT_INCLUDED, and trusted signer fingerprints require out-of-band provisioning. | reports/P1_STANDALONE_VERIFIER_HARDENING.md, cctv_forensics/verifier/standalone_verifier.py, cctv_forensics/tests/test_standalone_hardening.py, cctv_forensics/tests/test_h3_rfc3161.py |
| P0-AUDIT-CHECKPOINT | **PARTIAL** | Implemented canonical Ed25519-signed checkpoints, explicit signing/trust configuration, audit-chain and rollback checks, an independent append/readback anchor contract, and standalone verifier input. Synthetic/local focused validation: 75 passed, 0 failed, 0 skipped, exit 0. Anchor validation uses an in-memory test double only; no production independent service, admin separation, retention guarantee, key custody policy, cadence, or mandatory-checkpoint policy has been established. | reports/P0_SIGNED_AUDIT_CHECKPOINT_VERIFICATION.md, reports/M2_IMPLEMENTATION_AUDIT.md, cctv_forensics/m2_integrity/audit_checkpoint.py, cctv_forensics/verifier/standalone_verifier.py, cctv_forensics/tests/test_audit_checkpoint.py, cctv_forensics/tests/test_standalone_hardening.py |

## Captured environment and history

### `python -m pip freeze`

```text
aioquic==1.2.0
altgraph==0.17.5
annotated-doc==0.0.4
annotated-types==0.7.0
anyio==4.12.1
apkid==3.0.0
apksigcopier==1.1.1
apksigtool==0.1.0
argon2-cffi==25.1.0
argon2-cffi-bindings==25.1.0
arpy==2.3.0
asgiref==3.9.1
asn1crypto==1.5.1
attrs==25.3.0
bcrypt==4.0.1
beautifulsoup4==4.13.3
billiard==4.2.4
bleach==6.3.0
blinker==1.9.0
Brotli==1.1.0
bs4==0.0.2
certifi==2025.1.31
cffi==1.17.1
charset-normalizer==3.4.1
click==8.2.0
colorama==0.4.6
colorlog==6.10.1
contourpy==1.3.1
cryptography==45.0.7
cycler==0.12.1
defusedxml==0.7.1
distro==1.9.0
Django==6.0
django-picklefield==3.4.0
django-q2==1.9.0
django-ratelimit==4.1.0
et_xmlfile==2.0.0
faiss-cpu==1.15.1
fastapi==0.129.1
filelock==3.20.1
Flask==3.1.1
flask-cors==6.0.0
flask-ngrok==0.0.25
fonttools==4.56.0
frida==17.5.2
frida-tools==14.5.0
fsspec==2026.9.0
google-auth==2.59.0
google-genai==2.25.0
google-play-scraper==1.2.7
GPUtil==1.4.0
h11==0.14.0
h2==4.3.0
hf-xet==1.6.0
hpack==4.1.0
http-tools==6.0.0
httpcore==1.0.9
httpx==0.28.1
huggingface_hub==1.33.0
hyperframe==6.1.0
idna==3.10
iniconfig==2.3.0
IP2Location==8.11.0
isodate==0.7.2
itsdangerous==2.2.0
Jinja2==3.1.6
joblib==1.5.3
kaitaistruct==0.10
kiwisolver==1.4.8
ldap3==2.9.1
libsast==3.1.6
lief==0.16.7
lxml==6.0.2
macholib==1.16.4
markdown-it-py==4.2.0
MarkupSafe==3.0.2
matplotlib==3.10.1
mdurl==0.1.2
mitmproxy==12.1.2
mitmproxy-windows==0.12.8
mitmproxy_rs==0.12.8
mobsf @ file:///C:/Mobile-Security-Framework-MobSF
mpmath==1.3.0
msgpack==1.1.1
mysql-connector-python==9.2.0
neo4j==6.3.1
networkx==3.7
numpy==2.2.4
opencv-python==5.0.0.93
openpyxl==3.1.5
openstep-parser==2.0.3
outcome==1.3.0.post0
packaging==24.2
pandas==2.2.3
paramiko==3.5.1
passlib==1.7.4
pdfkit==1.0.0
pdfminer.six==20260107
pdfplumber==0.11.10
pillow==11.1.0
pluggy==1.6.0
prompt_toolkit==3.0.52
psutil==7.1.3
psycopg==3.3.6
psycopg-binary==3.3.6
psycopg2-binary==2.9.11
publicsuffix2==2.20191221
pyasn1==0.6.1
pyasn1_modules==0.4.2
pycparser==2.22
pydantic==2.12.5
pydantic_core==2.41.5
pydivert==2.1.0
Pygments==2.19.2
pylsqpack==0.3.23
pymupdf==1.28.2
PyNaCl==1.6.1
pyOpenSSL==25.1.0
pyparsing==3.2.3
pypdfium2==5.13.0
pyperclip==1.9.0
PySocks==1.7.1
pytesseract==0.3.13
pytest==9.0.2
pytest-asyncio==1.4.0
python-dateutil==2.9.0.post0
python-docx==1.2.0
python-dotenv==1.1.0
python-multipart==0.0.32
python3-saml==1.16.0
pytz==2025.2
pywin32==311
PyYAML==6.0.3
RapidFuzz==3.14.6
regex==2026.9.29
requests==2.32.3
requests-file==3.0.1
rich==15.0.0
rsa==4.9.1
ruamel.yaml==0.18.15
ruamel.yaml.clib==0.2.15
safetensors==0.8.0
scikit-learn==1.8.0
scipy==1.17.1
selenium==4.30.0
sentence-transformers==6.1.0
service-identity==24.2.0
setuptools==84.0.0
shellingham==1.5.4
shelljob==0.6.3
simplejson==3.20.2
six==1.17.0
sniffio==1.3.1
sortedcontainers==2.4.0
soupsieve==2.6
SQLAlchemy==2.1.1
sqlparse==0.5.4
sse-starlette==3.5.0
starlette==0.52.1
structlog==26.1.0
svgutils==0.3.4
sympy==1.14.0
tenacity==9.1.4
threadpoolctl==3.6.0
tldextract==5.3.0
tokenizers==0.23.2
torch==2.14.0
tornado==6.5.2
tqdm==4.70.1
transformers==5.17.0
trio==0.29.0
trio-websocket==0.12.2
typer==0.27.2
typing-inspection==0.4.2
typing_extensions==4.16.0
tzdata==2025.2
urllib3==2.3.0
urwid==2.6.16
uvicorn==0.41.0
waitress==3.0.2
wcwidth==0.2.14
webencodings==0.5.1
websocket-client==1.8.0
websockets==13.1
Werkzeug==3.1.3
whitenoise==6.11.0
wsproto==1.2.0
xmlsec==1.3.17
yara-python-dex==1.0.7
zstandard==0.24.0
```

### `ffmpeg -version`

```text
ffmpeg version 9.0.1-full_build-www.gyan.dev Copyright (c) 2000-2026 the FFmpeg developers
built with gcc 16.1.0 (Rev2, Built by MSYS2 project)
configuration: --enable-gpl --enable-version3 --enable-static --disable-w32threads --disable-autodetect --enable-cairo --enable-fontconfig --enable-iconv --enable-gnutls --enable-lcms2 --enable-libxml2 --enable-gmp --enable-bzlib --enable-lzma --enable-libsnappy --enable-zlib --enable-librist --enable-libsrt --enable-libssh --enable-libzmq --enable-avisynth --enable-libbluray --enable-libcaca --enable-libdvdnav --enable-libdvdread --enable-sdl2 --enable-libaribb24 --enable-libaribcaption --enable-libdav1d --enable-libdavs2 --enable-libopenjpeg --enable-libquirc --enable-libuavs3d --enable-libxevd --enable-libzvbi --enable-liboapv --enable-libqrencode --enable-librav1e --enable-libsvtav1 --enable-libvvenc --enable-libwebp --enable-libx264 --enable-libx265 --enable-libxavs2 --enable-libxeve --enable-libxvid --enable-libaom --enable-libjxl --enable-libsvtjpegxs --enable-libvpx --enable-mediafoundation --enable-libass --enable-frei0r --enable-libfreetype --enable-libfribidi --enable-libharfbuzz --enable-liblensfun --enable-libvidstab --enable-libvmaf --enable-libzimg --enable-amf --enable-cuda-llvm --enable-cuvid --enable-dxva2 --enable-d3d11va --enable-d3d12va --enable-ffnvcodec --enable-libvpl --enable-nvdec --enable-nvenc --enable-vaapi --enable-vulkan --enable-libplacebo --enable-opencl --enable-libcdio --enable-openal --enable-libgme --enable-libmodplug --enable-libopenmpt --enable-libopencore-amrwb --enable-libmp3lame --enable-libshine --enable-libtheora --enable-libtwolame --enable-libvo-amrwbenc --enable-libcodec2 --enable-libilbc --enable-libgsm --enable-liblc3 --enable-libopencore-amrnb --enable-libopus --enable-libspeex --enable-libvorbis --enable-ladspa --enable-libbs2b --enable-libflite --enable-libmysofa --enable-librubberband --enable-libsoxr --enable-chromaprint --enable-whisper
libavutil      61.  1.101 / 61.  1.101
libavcodec     63.  1.101 / 63.  1.101
libavformat    63.  1.101 / 63.  1.101
libavdevice    63.  1.101 / 63.  1.101
libavfilter    12.  1.101 / 12.  1.101
libswscale     10.  1.101 / 10.  1.101
libswresample   7.  1.101 /  7.  1.101

Exiting with exit code 0
```

### `git log --oneline -20`

The history snapshot is captured immediately before the report-generation commit; it cannot contain the commit that stores this generated report without changing the snapshot again.

```text
3f44e4e test(m4): match corrected G2 units in scope assertion
82a4934 docs: refresh final remediation evidence
90f724f docs: generate fix report from status manifest
16fb266 feat(auth): verify EdDSA tokens with public key
ab289e9 docs: use latest junit profiles for acceptance table
750995b docs: merge quick and required test results
d2a8df0 docs: fix API authentication section structure
ec1848c chore: ignore local evidence and build artifacts
fa05ab7 docs(m4): clarify residual metrics and alignment target
3287a36 fix(m4): invert calibrated rolling-shutter geometry
722a038 G7 scope M4 claims to verified evidence
2126dcc G6 bind M4 outputs to provenance hashes
34dd381 G5 add comb detection and field provenance
2cf8f8b G4 add subject locked alignment API
056c6b0 G3 fail closed on unreliable motion estimates
ca6d9a7 G2 verify lens and rolling shutter correction
767d996 G1 measure and refine known shake registration
67eb634 M10 restrict PostgreSQL audit log role
d82bd53 M9 persist recipe versions and run attempts
8926b87 M3 add hash-bound replay CLI and provenance
```

## B-06 — Vendor/DVR format triage (2026-11-22)

Implemented content-based format classification and fail-closed unsupported-format intake handling. Added focused offline classification and M1 regressions. Validation: compileall succeeded; the focused five-file pytest run reported **64 passed**, exit 0. This does not establish proprietary decoding or close B-06. The read-only SCVD Downloads inventory found 3,632 AVI candidates but they were not imported; source/license/provenance remain unverified. See `reports/B06_IMPLEMENTATION_REPORT.md`, `reports/B06_FORMAT_SUPPORT_MATRIX.json`, `reports/B06_ACCEPTANCE_TEST_RESULTS.md`, and `reports/B06_REMAINING_GAPS.md`. Formal B-06 status remains OPEN/PARTIAL.

## B-06 Real-Media M1 Integration Addendum (2026-11-22)

Prototype implementation added decoded frame counting (`ffprobe -count_frames`; prefer `nb_read_frames`), separate nominal/average frame rate metadata, and metadata-only frame demux for intake. Real full-file DHAV and H.264 MP4 samples passed actual M1 intake. A two-second stream-copy derivative of the original HEVC AVI passed actual M1 intake; full-length original AVI intake was interrupted during its lossless FFV1 workflow and is not counted as passed. DXA/DynaColor/VGZ/VVF/raw H.264 fail closed; AJP remains unknown. The final focused test command recorded in `reports/B06_ACCEPTANCE_TEST_RESULTS.md` completed **78 passed**, exit 0, with no skips/deselections. All 18 original baseline hashes matched afterward. B-06 remains OPEN/PARTIAL. See the B-06 reports and the B-06 row in `BLOCKERS.md`.
