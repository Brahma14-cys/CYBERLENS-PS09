# Level 2 "engineering-complete" gates for M1 to M3
Stage 2a = generated fixtures, live services, Windows + Linux + second container.
Stage 2b = adds real vendor DVR files (blocked until supplied).

A Environment
 A1 Clean install from wheelhouse in a venv with no system packages.
 A2 Docker image builds, health check passes, digest recorded.
 A3 CI green on Linux for quick and required profiles; results match Windows.
B Tests
 B1 Required profile: 0 failed, 0 errors, 0 skipped (live PostgreSQL, MinIO, TSA, Docker really ran).
 B2 Suite exits 0 with default pytest settings.
 B3 Every integrity/security test fails when its feature is broken (mutation check).
C M1 Ingestion
 C1 Every fixture ingests correctly or fails closed with a documented reason.
 C2 Working-copy decoded frames hash-equal the source decode.
 C3 Burned-in clock read within stated uncertainty: generated known-truth clips (2a); 10+ real clips (2b).
 C4 Injected gaps, duplicates, corrupt packets all reported on encoded clips.
 C5 2 GiB upload through the real handler stays under 200 MiB memory growth.
 C6 Tiers B, C, D and disk carving: implemented and tested, or NOT_SUPPORTED and documented. (2b: 5+ real camera/DVR models.)
D M2 Integrity
 D1 Independent script matches file hash, packet hashes, chain, Merkle root on every fixture; decoded-frame hashes independently recomputed or documented as not.
 D2 Tamper matrix on each codec: byte flip, packet delete, swap, truncate, whole-file replace, container-only bytes, metadata-only, chain rebuilt with another key. Verdicts follow the precedence table in docs/VERDICTS.md.
 D3 PASS only with a trusted signer; exit codes documented.
 D4 Live MinIO Object Lock refuses delete/overwrite and read-back shows retention; live PostgreSQL blocks UPDATE/DELETE/TRUNCATE for the app role.
 D5 RFC 3161 verified on TEST_TSA (2a) and on the real token fixture (2b); every tampered variant fails.
E M3 Engine
 E1 RFC 8785 vectors pass. E2 Node hashes include parent node hashes.
 E3 Sealed recipe hash and signature verified before every final run.
 E4 Taint rules and weights-hash refusal tested.
 E5 D0 operations bit-identical on Windows, Linux and a second container; D1 within: pixel max abs diff <=1, mean <=0.01, PSNR >=60 dB; transforms <=0.05 px.
 E6 Replay CLI reports IDENTICAL for all D0 nodes in a second container.
 E7 Abandoned versions queryable; Math Cards reachable through the API.
 E8 Job queue and isolated workers built, or listed as out of scope.
F Independent confirmation
 F1 Fresh verification agent on the tagged commit: no BROKEN, no IMPLEMENTED_UNPROVEN in scope; every README claim SUPPORTED.
 F2 Owner runs the owner tests and they pass.
Non-claims: not proof the DVR was truthful; not legal compliance or court acceptance; no M4 to M13.