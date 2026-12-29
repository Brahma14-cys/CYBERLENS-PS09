# Verification verdicts and exit codes

Status: owner-approved rule (B-09). Code, tests, README and user guide must match this file.
Indexes are 0-based. Do not edit without owner approval.

## Principle
- The verifier checks every layer and records ALL failures in `all_failures`.
- The primary verdict is the FIRST failing layer in the order below.
- PASS is returned only when every layer passes.
- The platform API returns the same verdict names in JSON.

## Layer order and primary verdicts

| Order | Layer | Primary verdict | Details to include |
|---|---|---|---|
| 1 | Whole-file hash differs from signed manifest | FILE_HASH_MISMATCH | `localization` (see Localization rule) |
| 2 | File hash matches but packet bytes differ from signed ranges | PACKET_MISMATCH | packet index, offset and size of the signed range (indicates an inconsistent manifest) |
| 3 | Frame chain or Merkle root differs | CHAIN_MISMATCH | first failing frame index |
| 4 | Manifest signature invalid | MANIFEST_SIGNATURE_INVALID | |
| 5 | Signer is not the trusted signer | SIGNER_NOT_TRUSTED | signer fingerprint, trusted fingerprint |
| 6 | Timestamp token invalid or does not match | TIMESTAMP_TOKEN_MISMATCH or TIMESTAMP_INVALID | provider label |

## Localization rule
- With only the manifest and the file, report the first signed packet range (index, offset, size) whose hash differs, or the first non-packet region that differs, or `kind=structural` when the ranges cannot be read.
- `localization.kind` is one of: packet, non_packet, structural.
- Give an exact first-differing-byte offset ONLY when a pristine copy is supplied (tests, demos).
- Never report a byte offset the verifier cannot know.

## Results that are not failures but also not PASS

| Situation | Verdict |
|---|---|
| All integrity checks pass, no trusted signer supplied | INTEGRITY_CONSISTENT_SIGNER_UNVERIFIED |
| Real timestamp token present, no CA supplied | TIMESTAMP_UNVERIFIED |
| Timestamp provider is SIMULATED or TEST_TSA | TIMESTAMP_NOT_INDEPENDENT (never a clean PASS) |

## Timestamp provider labels
REAL, TEST_TSA, SIMULATED. Only REAL is independent proof of time.

## Expected results for the tamper matrix

| Case | Primary verdict | Localization |
|---|---|---|
| T1 one byte changed inside a packet | FILE_HASH_MISMATCH | kind=packet, first affected packet range |
| T2 a whole packet removed | FILE_HASH_MISMATCH | kind=packet (first affected range) or kind=structural |
| T3 two equal-sized packets swapped | FILE_HASH_MISMATCH | kind=packet, first swapped packet |
| T4 end of file truncated | FILE_HASH_MISMATCH | first missing packet, or kind=non_packet if only trailing bytes |
| T5 whole file replaced | FILE_HASH_MISMATCH | first differing packet range |
| T6 content changed, chain and manifest rebuilt, signed with another key | SIGNER_NOT_TRUSTED (trust anchor supplied) | no frame index |
| T6 without a trust anchor | INTEGRITY_CONSISTENT_SIGNER_UNVERIFIED | |
| Container-only bytes changed (header, timing, creation time) | FILE_HASH_MISMATCH | kind=non_packet, region name |
| Manifest edited after signing | MANIFEST_SIGNATURE_INVALID | |

## Exit codes

| Code | Meaning |
|---|---|
| 0 | PASS (all layers passed, trusted signer verified, timestamp verified and independent) |
| 10 | Integrity consistent but something is unverified (signer unverified, timestamp unverified or not independent) |
| 20 | FAIL (any tamper or verification failure listed above) |
| 64 | Usage or input/output error (missing file, bad arguments, unreadable bundle) |