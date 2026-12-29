# CCTV Forensics Project

This repository contains a prototype for video intake, integrity metadata, a non-destructive processing engine, and geometric restoration. Its current tests are local Python tests; external service behavior is described separately below. Outputs require validation by qualified investigators and legal counsel before operational or evidentiary use.

## Implemented in the current tree

- **M1:** format probing, staged API upload, streaming file hashes, packet/frame extraction, FFV1 video working copies, and timeline offset/drift helpers.
- **M2:** SHA-256/SHA3-256 hashing, frame chains and Merkle trees, Ed25519 manifests, signer trust records, local simulated read-only storage, and an evidence reader that verifies stored bytes before application reads and decoding.
- **M3:** recipe DAG validation, tier taint checks, processing/cache execution, sealed recipe signature/hash checks, and a `python -m cctv_forensics.replay <bundle>` CLI. Bundles carry original and per-node hashes, runtime versions, weights hashes, and a Docker-inspected image ID. When the API runs inside a container, configure `CCTV_RUNTIME_IMAGE_DIGEST` from `docker image inspect`; otherwise replay bundle export fails closed. The marked test runs in a fresh process and a second container using that image ID; the Docker proof has not run locally.
- **M4:** float64 transform serialization, backward coordinate composition, lens and rolling-shutter correction with explicit calibration status, a single-resample path, OSD/object masks, reliability flags, validity masks, and field-separation/interpolated deinterlacing operations. Known-motion tests measure 0.041612 px for seeded shake registration, 0.001716 px maximum geometric point round-trip error with known lens and rolling-shutter parameters, and 0.114252 px for a plate-region alignment. The separate 8.6020 G2 value is grayscale intensity RMS after image resampling; it is not a geometric pixel error. Low-texture estimates fail closed to identity; phase-correlation fallback, scene segments, PTS duplicate/gap handling, M6 subject-alignment frame exclusion, comb-metric detection, exact field preservation, synthetic-pixel metadata, M2 hash lineage, and fresh-process D0 replay are covered. The second-container replay could not run because Docker was unavailable. M4 is incomplete; see its known-limitations entry.

### Decode tier support

Tier A dispatches to the current direct PyAV or FFmpeg/ffprobe path. Tiers B (raw demux with reconstructed timestamps), C (vendor conversion in a no-network container with read-only evidence), and D (degraded screen capture with an output flag) are not implemented; `decode_with_tier` raises `NotImplementedError` for each. The vendor converter also raises `NotImplementedError` and does not launch FFmpeg. This fail-closed behavior is covered by `test_decode_tiers`.

### Clock calibration

The generated OSD OCR test checks a known true timestamp against the calculated uncertainty interval. Burned-in CCTV OSDs commonly display whole seconds; use an OSD resolution of `1.0` second unless the source provides finer precision. The calibration code records the resulting ±0.5 second quantization component along with reference-reading and shutter uncertainty.

### API authentication

- **API:** authenticated routes with issuer, audience, and expiry validation; `/health` is public. The current JWT implementation uses HMAC-SHA256. See [Access token operations](#access-token-operations) for issuance, custody, expiry, rotation, and revocation limits.

### Access token operations

No HTTP route issues access tokens. A trusted deployment operator or authentication service must call `cctv_forensics.api.auth.create_access_token()` in a controlled process and deliver the resulting bearer token to the user through the deployment's approved identity workflow. The API route source scan `test_api_routes_cannot_issue_access_tokens` guards this boundary.

> **HS256 key warning:** `JWT_SECRET` is shared by the trusted issuer and every HS256 verifier. Anyone who receives it can mint tokens. Never distribute it to clients or external verifiers. For external verification, configure a verification-only EdDSA public key.

The shared HMAC signing secret is configured as `JWT_SECRET` and must contain at least 32 characters. The `create_access_token()` helper issues HS256 tokens and defaults to a one-hour lifetime. The API enforces `exp`, issuer, and audience claims.

Set `JWT_EDDSA_PUBLIC_KEY_FILE` to a PEM encoded Ed25519 public key to enable verification of EdDSA JWTs. The API loads only this public key and has no corresponding EdDSA signing path; the private key stays with the trusted issuer. HS256 issuance remains available. The current implementation has no per-token revocation list or key overlap. Rotating `JWT_SECRET` in a coordinated deployment invalidates all tokens signed with the previous secret; individual token revocation is not available.

Local WORM storage is a filesystem simulation. It does not provide hardware or service-enforced retention. See [Known limitations](#known-limitations) for unimplemented or unverified behavior.

## Running tests

The pinned dependency file is `requirements-pinned.txt`. In this environment an isolated install could not be completed because package-index DNS resolution failed. The completed local test run used `.venv-fixes`, created with system site packages; it is not evidence of a reproducible clean install.

Quick local run:

```powershell
python -m pytest -m "not network and not integration" -v --junitxml=reports/junit-quick.xml
python scripts/make_acceptance_table.py --quick-junit reports/junit.xml --required-junit reports/g7_required_full.junit.xml --readme README.md
```

Required external-service run:

```powershell
python -m pytest --require-integration -v --junitxml=reports/junit-required.xml
```

`--require-integration` makes marked PostgreSQL and public-TSA tests fail when those services cannot be reached. The default run can report those tests as skipped with a reason. The acceptance results below merge the quick and required-profile JUnit reports. Tests excluded from quick selection and required-profile integration errors are shown as **NOT RUN** with their reason; exclusions are not counted as skips.

## JUnit acceptance results

Generated by `scripts/make_acceptance_table.py` from `reports/junit.xml` (current quick profile) and `reports/g7_required_full.junit.xml` (latest required profile):

<!-- TEST_RESULTS_START -->
**Quick profile:** 146 passed, 0 failed, 12 not run (deselected or otherwise missing).
**Required profile:** 147 passed, 0 failed, 11 not run (integration errors/skips include the reason below).

| Suite | Test | Quick profile | Required profile | Reason / detail |
| --- | --- | :---: | :---: | --- |
| `test_acceptance_criteria` | `test_bundle_verifier_accepts_explicit_trusted_fingerprint` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_changed_manifest_chain_root_invalidates_signature` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_clahe_operation_is_bit_identical_when_repeated_in_process` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_clock_uncertainty_components_bound_a_numeric_reference` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_continuity_analyzer_reports_synthetic_frame_metadata_anomalies` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_criterion_1_original_hash_and_storage_lock_unchanged` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_criterion_2_reingesting_same_file_gives_identical_hashes_and_roots` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_criterion_9_model_weights_wrong_hash_refused` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_d0_operation_output_matches_across_fresh_processes` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_editing_one_sealed_recipe_parameter_invalidates_hash_and_signature` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_lead_node_sets_lead_tier_and_d2_is_rejected` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_rfc3161_full_token_cms_and_eku_verification` | **NOT RUN** | **NOT RUN** | quick: Deselected by quick-profile marker expression; required: failed on setup with "Failed: REQUIRED TSA test tools unavailable: openssl" |
| `test_acceptance_criteria` | `test_rfc3161_public_tsa_network_request` | **NOT RUN** | **NOT RUN** | quick: Deselected by quick-profile marker expression; required: failed on setup with "Failed: REQUIRED network service public TSA unavailable: [Errno 11001] getaddrinfo failed" |
| `test_acceptance_criteria` | `test_streaming_upload_hash_matches_independent_hash` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_timeline_drift_and_clock_jump_segmentation` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_timestamp_token_digest_mismatch_fails` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_verifier_rejects_bundle_metadata_and_whole_file_mismatch` | **PASS** | **PASS** |  |
| `test_acceptance_criteria` | `test_worm_storage_scrub_replicas_detects_mismatch` | **PASS** | **PASS** |  |
| `test_api` | `test_api_intake_role_authorization_and_streaming_hash` | **PASS** | **PASS** |  |
| `test_api` | `test_asgi_2gb_upload_stream_stays_under_200mb_rss` | **NOT RUN** | **PASS** | quick: Deselected by quick-profile marker expression |
| `test_api` | `test_auth_rejects_expired_wrong_audience_and_unauthenticated_routes` | **PASS** | **PASS** |  |
| `test_api` | `test_health_endpoint` | **PASS** | **PASS** |  |
| `test_api` | `test_intake_and_verification_pipeline` | **PASS** | **PASS** |  |
| `test_api` | `test_recipe_abandoned_version_and_attempts_remain_queryable` | **PASS** | **PASS** |  |
| `test_api` | `test_recipe_lifecycle_and_replay_bundle` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_integral_float_serializes_without_fractional_zero` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[0000000000000000-0]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[0000000000000001-5e-324]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[3eb0c6f7a0b5ed8c-9.999999999999997e-7]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[3eb0c6f7a0b5ed8d-0.000001]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[41b3de4355555553-333333333.3333332]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[41b3de4355555554-333333333.33333325]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[41b3de4355555555-333333333.3333333]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[41b3de4355555556-333333333.3333334]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[41b3de4355555557-333333333.33333343]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[43143ff3c1cb0959-1424953923781206.2]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[4340000000000000-9007199254740992]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[4430000000000000-295147905179352830000]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[444b1ae4d6e2ef4e-999999999999999700000]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[444b1ae4d6e2ef4f-999999999999999900000]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[444b1ae4d6e2ef50-1e+21]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[44b52d02c7e14af5-9.999999999999997e+22]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[44b52d02c7e14af6-1e+23]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[44b52d02c7e14af7-1.0000000000000001e+23]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[7fefffffffffffff-1.7976931348623157e+308]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[8000000000000000-0]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[8000000000000001--5e-324]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[becbf647612f3696--0.0000033333333333333333]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[c340000000000000--9007199254740992]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_appendix_b_number_serialization_vectors[ffefffffffffffff--1.7976931348623157e+308]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_example_uses_ecmascript_number_formatting_and_string_escapes` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_rejects_lone_surrogates` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_rejects_non_finite_numbers[-inf]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_rejects_non_finite_numbers[inf]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_rejects_non_finite_numbers[nan]` | **PASS** | **PASS** |  |
| `test_canonical_json` | `test_rfc8785_sorts_property_names_by_utf16_code_units` | **PASS** | **PASS** |  |
| `test_decode_tiers` | `test_tier_a_dispatches_to_direct_decoder` | **PASS** | **PASS** |  |
| `test_decode_tiers` | `test_unimplemented_decode_tiers_raise_instead_of_falling_back[B-raw elementary-stream demux with reconstructed timestamps]` | **PASS** | **PASS** |  |
| `test_decode_tiers` | `test_unimplemented_decode_tiers_raise_instead_of_falling_back[C-vendor conversion in a no-network container]` | **PASS** | **PASS** |  |
| `test_decode_tiers` | `test_unimplemented_decode_tiers_raise_instead_of_falling_back[D-degraded screen-capture ingest]` | **PASS** | **PASS** |  |
| `test_decode_tiers` | `test_unknown_decode_tier_is_rejected` | **PASS** | **PASS** |  |
| `test_decode_tiers` | `test_vendor_converter_does_not_claim_an_unimplemented_sandbox` | **PASS** | **PASS** |  |
| `test_h3_rfc3161` | `test_rfc3161_cms_signature_trust_anchor_eku_and_imprint` | **NOT RUN** | **NOT RUN** | quick: Deselected by quick-profile marker expression; required: failed on setup with "Failed: REQUIRED TSA test tools unavailable: openssl" |
| `test_h3_rfc3161` | `test_rfc3161_imprint_is_read_from_signed_tstinfo_and_ca_is_required` | **PASS** | **PASS** |  |
| `test_h3_rfc3161` | `test_standalone_real_timestamp_uses_supplied_ca` | **NOT RUN** | **NOT RUN** | quick: Deselected by quick-profile marker expression; required: failed on setup with "Failed: REQUIRED TSA test tools unavailable: openssl" |
| `test_h3_rfc3161` | `test_standalone_real_timestamp_without_ca_reports_unverified` | **PASS** | **PASS** |  |
| `test_h3_rfc3161` | `test_tsa_request_failure_never_falls_back_to_local_token` | **PASS** | **PASS** |  |
| `test_h3_rfc3161` | `test_unknown_timestamp_provider_is_not_mislabeled_real` | **PASS** | **PASS** |  |
| `test_h5_evidence_reader` | `test_modified_stored_bytes_refused_by_engine_and_m4_routes[clahe_gamma]` | **PASS** | **PASS** |  |
| `test_h5_evidence_reader` | `test_modified_stored_bytes_refused_by_engine_and_m4_routes[m4_stabilize_estimate]` | **PASS** | **PASS** |  |
| `test_h5_evidence_reader` | `test_modified_stored_bytes_refused_by_m1_demux` | **PASS** | **PASS** |  |
| `test_h5_evidence_reader` | `test_modified_stored_bytes_refused_by_verification_endpoint` | **PASS** | **PASS** |  |
| `test_h5_evidence_reader` | `test_stored_evidence_direct_reads_are_reader_mediated_or_documented` | **PASS** | **PASS** |  |
| `test_local_openssl_tsa` | `test_openssl_ts_generates_and_verifies_local_token` | **NOT RUN** | **NOT RUN** | quick: Deselected by quick-profile marker expression; required: failed on setup with "Failed: REQUIRED TSA test tools unavailable: openssl" |
| `test_m1_ingest` | `test_clock_offset_calibration` | **PASS** | **PASS** |  |
| `test_m1_ingest` | `test_continuity_analyzer_synthetic_anomalies` | **PASS** | **PASS** |  |
| `test_m1_ingest` | `test_decoder_subprocess_handles_closed_after_decode_error` | **PASS** | **PASS** |  |
| `test_m1_ingest` | `test_format_probe_and_signature` | **PASS** | **PASS** |  |
| `test_m1_ingest` | `test_lossless_working_copy_creation` | **PASS** | **PASS** |  |
| `test_m1_ingest` | `test_ocr_generated_osd_clock_calibration_contains_true_time` | **PASS** | **PASS** |  |
| `test_m1_ingest` | `test_quality_triage` | **PASS** | **PASS** |  |
| `test_m1_ingest` | `test_two_point_drift_and_clock_jump_segmentation` | **PASS** | **PASS** |  |
| `test_m1_ingest` | `test_working_copy_decoded_frame_hashes_match_source` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_append_only_audit_log_and_trigger_enforcement` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_dual_streaming_hash_consistency` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_evidence_reader_refuses_modified_stored_file` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_execution_engine_uses_evidence_reader_for_decode` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_frame_hash_chain_and_merkle_tree` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_local_worm_rejects_duplicate_and_confirms_readonly` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_manifest_signing_and_verification` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_merkle_clip_inclusion_proof` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_merkle_tree_all_sizes_solitary_promotion_and_forged_proofs` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_s3_storage_requires_service_retention_and_readback` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_s3_verify_on_read_hashes_remote_object` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_trusted_signer_key_and_fingerprint_enforcement` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_worm_storage_deletion_prohibited` | **PASS** | **PASS** |  |
| `test_m2_integrity` | `test_worm_storage_lock_and_verify` | **PASS** | **PASS** |  |
| `test_m3_engine` | `test_d0_operations_execution` | **PASS** | **PASS** |  |
| `test_m3_engine` | `test_dag_cycle_detection` | **PASS** | **PASS** |  |
| `test_m3_engine` | `test_dag_planner_topological_sort` | **PASS** | **PASS** |  |
| `test_m3_engine` | `test_downstream_node_hash_includes_parent_node_hash` | **PASS** | **PASS** |  |
| `test_m3_engine` | `test_init_db_adds_m4_hash_columns_to_legacy_artifact_table` | **PASS** | **PASS** |  |
| `test_m3_engine` | `test_lead_stub_watermarking` | **PASS** | **PASS** |  |
| `test_m3_engine` | `test_m2_derived_artifact_schema_stores_recipe_parent_and_output_hashes` | **PASS** | **PASS** |  |
| `test_m3_engine` | `test_m4_recipe_execution_registers_output_hashes_in_m2` | **PASS** | **PASS** |  |
| `test_m3_engine` | `test_model_weights_verification` | **PASS** | **PASS** |  |
| `test_m3_engine` | `test_provenance_tracker_persists_m4_hash_links_in_sqlite` | **PASS** | **PASS** |  |
| `test_m3_engine` | `test_replay_comparison_verdicts` | **PASS** | **PASS** |  |
| `test_m3_engine` | `test_taint_propagation_and_evidentiary_rules` | **PASS** | **PASS** |  |
| `test_m3_replay` | `test_replay_bundle_matches_in_fresh_process_and_same_image_container` | **NOT RUN** | **NOT RUN** | quick: Deselected by quick-profile marker expression; required: failed on setup with "Failed: REQUIRED Docker service unavailable: failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; check if the path is cor... |
| `test_m3_replay` | `test_replay_bundle_uses_inspected_image_digest_and_runtime_versions` | **PASS** | **PASS** |  |
| `test_m3_replay` | `test_replay_cli_help_is_available` | **PASS** | **PASS** |  |
| `test_m3_replay` | `test_replay_refuses_a_different_source_video` | **PASS** | **PASS** |  |
| `test_m3_replay` | `test_replay_runs_in_fresh_process_and_rejects_changed_expected_hash` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_backward_geometric_composition_order_vs_reversed` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_comb_metric_detects_combing_but_not_a_progressive_gradient` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_deinterlace_preserves_source_lines_and_labels_synthetic_pixels` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_deterministic_replay_d0_in_separate_subprocess` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_duplicate_and_gap_frames_are_classified_from_pts` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_ecc_failure_keeps_the_feature_transform` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_known_lens_and_rolling_shutter_correction_reduce_ground_truth_error` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_low_light_frame_is_unreliable_and_never_reuses_a_motion_warp` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_m4_operations_registered_in_m3_registry` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_m4_transform_table_replays_identically_in_same_image_container` | **NOT RUN** | **NOT RUN** | quick: Deselected by quick-profile marker expression; required: failed on setup with "Failed: REQUIRED Docker service unavailable: failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; check if the path is cor... |
| `test_m4_geometry` | `test_missing_lens_or_readout_calibration_is_reported_as_skipped` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_osd_and_moving_object_masking_during_motion_estimation` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_phase_correlation_fallback_recovers_translation_when_ransac_fails` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_readme_m4_scope_matches_verified_and_unavailable_checks` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_rolling_shutter_compensation_respects_scan_direction` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_scene_cut_starts_a_new_transform_segment` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_seeded_known_shake_estimation_has_subpixel_ground_truth_residuals` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_single_resample_guarantee` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_subject_locked_alignment_is_subpixel_and_excludes_high_residual_frames` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_transform_table_precision_float64_vs_q16_16` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_unreliable_frame_detection_and_fallback` | **PASS** | **PASS** |  |
| `test_m4_geometry` | `test_validity_mask_and_strict_zero_borders` | **PASS** | **PASS** |  |
| `test_m9_attempts` | `test_init_db_migrates_legacy_recipe_and_artifact_rows` | **PASS** | **PASS** |  |
| `test_m9_attempts` | `test_recipe_version_and_run_attempt_tables_are_registered` | **PASS** | **PASS** |  |
| `test_minio_object_lock_live` | `test_minio_object_lock_retention_readback_mutation_and_scrub` | **NOT RUN** | **NOT RUN** | quick: Deselected by quick-profile marker expression; required: failed on setup with "Failed: REQUIRED integration service MinIO unavailable: <urlopen error [WinError 10013] An attempt was made to access a socket in a way forbidden by it... |
| `test_postgres_audit` | `test_postgres_append_only_triggers_block_update_and_delete` | **NOT RUN** | **NOT RUN** | quick: Deselected by quick-profile marker expression; required: failed on setup with "Failed: REQUIRED integration service PostgreSQL unavailable: (psycopg.OperationalError) connection failed: connection to server at "127.0.0.1", port 54... |
| `test_postgres_audit` | `test_postgres_audit_chain_tamper_detection` | **NOT RUN** | **NOT RUN** | quick: Deselected by quick-profile marker expression; required: failed on setup with "Failed: REQUIRED integration service PostgreSQL unavailable: (psycopg.OperationalError) connection failed: connection to server at "127.0.0.1", port 54... |
| `test_postgres_audit` | `test_postgres_restricted_app_role_can_insert_select_only` | **NOT RUN** | **NOT RUN** | quick: Deselected by quick-profile marker expression; required: failed on setup with "Failed: REQUIRED integration service PostgreSQL unavailable: (psycopg.OperationalError) connection failed: connection to server at "127.0.0.1", port 54... |
| `test_security_config` | `test_api_routes_cannot_issue_access_tokens` | **PASS** | **PASS** |  |
| `test_security_config` | `test_minio_client_requires_credentials_without_development_fallback` | **PASS** | **PASS** |  |
| `test_security_config` | `test_production_config_has_no_literal_secret_assignments` | **PASS** | **PASS** |  |
| `test_tamper_detection` | `test_bundle_metadata_changed_packet_and_declared_hash_fail_verification` | **PASS** | **PASS** |  |
| `test_tamper_detection` | `test_bundle_metadata_omitted_frame_records_fail_sequence_check` | **PASS** | **PASS** |  |
| `test_tamper_detection` | `test_bundle_metadata_rebuilt_chain_fails_manifest_signature` | **PASS** | **PASS** |  |
| `test_tamper_detection` | `test_bundle_metadata_supplied_replacement_file_fails_whole_file_digest` | **PASS** | **PASS** |  |
| `test_tamper_detection` | `test_bundle_metadata_swapped_frame_records_fail_sequence_check` | **PASS** | **PASS** |  |
| `test_tamper_detection` | `test_bundle_metadata_truncated_frame_count_fails_manifest_count` | **PASS** | **PASS** |  |
| `test_tamper_detection` | `test_signed_packet_offsets_sizes_pts_and_hashes_are_manifest_bound` | **PASS** | **PASS** |  |
| `test_tamper_detection` | `test_t1_raw_packet_byte_tamper_reports_packet_index` | **PASS** | **PASS** |  |
| `test_tamper_detection` | `test_t2_removing_packet_bytes_reports_first_affected_index` | **PASS** | **PASS** |  |
| `test_tamper_detection` | `test_t3_swapping_equal_sized_packet_bytes_reports_first_swapped_index` | **PASS** | **PASS** |  |
| `test_tamper_detection` | `test_t4_truncating_last_packet_reports_missing_packet_index` | **PASS** | **PASS** |  |
| `test_tamper_detection` | `test_t5_replacing_whole_video_reports_file_hash_mismatch` | **PASS** | **PASS** |  |
| `test_tamper_detection` | `test_t6_rebuilt_manifest_with_new_key_cannot_hide_packet_tamper` | **PASS** | **PASS** |  |
<!-- TEST_RESULTS_END -->

## M4 verification scope

M4 is not complete. This status table describes the geometry checks that ran and the external check that remains unavailable.

| Review item | Evidence-backed result | Status |
| --- | --- | --- |
| G1 | Seeded known-motion registration RMS is 0.041612 px overall and 0.016264 px in the held-out subject region. See `reports/g1_after.log`. | FIXED locally |
| G2 | Combined lens and rolling-shutter **grayscale intensity** RMS is 8.6020 gray levels, versus 52.0222 uncorrected; reversed composition is 43.7396 gray levels. These image-difference values are not geometric pixel errors. Missing calibration is reported as skipped. See `reports/g2_after.log`. | FIXED locally |
| G3 | Low-texture estimates use unreliable identity transforms; ECC failure retains the feature estimate; phase correlation, scene cuts, `DUPLICATE_PTS`, and PTS gaps are tested. See `reports/g3_m4_after.log`. | FIXED locally |
| G4 | Plate-region alignment RMS is 0.114252 px against the explicit test target of <0.15 px; frames [0, 1] are accepted and the high-residual frame 2 is excluded. A <0.1 px threshold failed at 0.114252 px. See `reports/c2_before.log` and `reports/c2_after.log`. | FIXED locally; target documented |
| C1 | With exactly known synthetic calibration, forward distortion and row-time shift followed by inverse correction yields RMS 0.00106902 px and maximum error 0.00171573 px. The mutation omitting the row-time inverse failed at 4.96748703 px maximum. See `reports/c1_after.log` and `reports/c1_mutation.log`. | FIXED locally |
| G5 | Comb detection distinguishes the synthetic combed and progressive patterns; separated rows equal their source rows, and interpolated output records its synthetic pixel count. See `reports/g5_m4_after.log`. | FIXED locally |
| G6 | M2 artifact hash lineage and fresh-process D0 replay pass locally. Replay in a second container could not run because the Docker daemon and `cctv-forensics:ci` image are unavailable. See `reports/g7_required_full.log`. | COULD NOT RUN |
| M4 overall | The second-container replay is unverified; decode tiers B/C/D are not implemented and vendor conversion has no sandbox. | NOT DONE |

## Known limitations

| Item | Status | Limitation |
| --- | --- | --- |
| E1 | NOT DONE | The local `pip download -r requirements-pinned.txt -d wheelhouse` attempt failed because the package index hostname did not resolve. The existing test venv sees system site packages; isolated wheelhouse installation and `pip freeze` are pending CI. |
| E2 | NOT DONE | `.github/workflows/ci.yml` now defines the Linux service, wheelhouse, quick and required profiles, local OpenSSL TSA smoke check, and image health check. CI has not run; local Docker and OpenSSL are unavailable. |
| PHASE 0.3 | FIXED ON WINDOWS | Health tests use HTTPX ASGI transport. The custom selector loop is limited to Windows; other platforms use `asyncio.run`. |
| PHASE 0.4 | FIXED ON WINDOWS | Damaged-video decoding now runs in a managed FFmpeg subprocess with `-loglevel error` and stderr sent to `DEVNULL`; pytest `-s` is removed. The full suite exits 0 with default fd capture on Windows. Linux CI has not run yet. |
| E3 | NOT DONE | The Windows invalid-handle exit is fixed and the full suite passes with default fd capture. A Linux full-suite run is still pending in CI. |
| E4 | NOT DONE | The selector-loop workaround is Windows-only and Linux uses the native event loop. The Linux health test/full-suite result is pending CI. |
| H1 / B4 | FIXED WITH LIMITATION | API secret, expiry, issuer, audience, and route authentication checks are enforced. HS256 issuance remains, and EdDSA verification can use the public key configured by `JWT_EDDSA_PUBLIC_KEY_FILE`; HS256 verifiers still hold minting capability. |
| A1 | ALREADY FIXED | Issuance and custody instructions are documented; the route source scan confirms no API route imports or calls the token issuer. HMAC-SHA256 means verifiers holding the shared secret can also mint tokens; individual revocation is unavailable. |
| H2 | COULD NOT RUN | A marked live MinIO test now checks COMPLIANCE retention, read-back, application delete/overwrite rejection, verify-on-read, and replica scrub. Local MinIO was unavailable; CI has not run yet. Mock tests remain unit coverage only. |
| H3 | COULD NOT RUN | RFC 3161 CMS, supplied-CA chain, timeStamping EKU, genTime, imprint, and standalone `--tsa-ca` checks are implemented with marked OpenSSL tests. Local OpenSSL is unavailable and the public TSA hostname did not resolve; see `reports/h3_after_local.log` and `reports/h3_required.log`. |
| H5 | FIXED | Stored evidence reads and decode paths pass through EvidenceReader. The source scan rejects direct decoder/file reads outside the reader, and modified-byte checks cover engine, verification, M1 demux, and M4 execution. |
| M3 | COULD NOT RUN | The CLI and runtime/weights/per-node provenance bundle are implemented. The Docker-marked test verifies a fresh process and second container using the inspected image ID, but the local Docker daemon is unavailable; CI has not run. See `reports/m3_after_local.log` and `reports/m3_required.log`. |
| M4 | NOT DONE (G1-G5 FIXED; G6 COULD NOT RUN; G7 SCOPE FIXED) | Seeded known-motion registration measures 0.041612 px overall and 0.016264 px in a held-out subject region. G2 reports grayscale intensity RMS (8.6020 gray levels combined versus 52.0222 uncorrected; 43.7396 reversed order), while the separate known-parameter geometric round trip has maximum point error 0.00171573 px. Subject-locked alignment measures 0.114252 px against its stated <0.15 px test target and excludes a high-residual frame. Low-texture frames use unreliable identity transforms, scene changes start segments, and PTS duplicates/gaps are classified. Comb-metric detection, exact field-line preservation, synthetic-pixel metadata, M2 hash lineage, and fresh-process replay pass locally. Second-container replay could not run because the Docker daemon and `cctv-forensics:ci` image are unavailable. Decode tiers B/C/D fail closed; vendor conversion has no sandbox. See `reports/g1_after.log`, `reports/g2_after.log`, `reports/c1_after.log`, `reports/c2_after.log`, `reports/g3_m4_after.log`, `reports/g4_after.log`, `reports/g5_m4_after.log`, and `reports/g7_required_full.log`. |
| M5 | FIXED | Uncertainty inputs are explicit and the generated burned-in timestamp is read by OCR; the known true offset is asserted inside the calculated bound. OSD resolution is documented as usually one second. |
| M6 | FIXED | The registry hashes the actual weights file, requires a registered SHA-256, and rejects unknown model IDs. No production model weights are included; tests use a dummy file. |
| M7 | FIXED | The working copy is documented as video-only because audio is dropped. A test compares decoded source and working-copy frame hashes. |
| M8 | COULD NOT RUN | The Dockerfile now points to `cctv_forensics.api.app:app` and that module imports locally. Docker build and container health checks could not run without Docker. |
| M9 | FIXED | Recipe versions and run attempts are persisted and exposed by API; abandoned snapshots and their attempts remain queryable, and replay bundles include version/attempt counts. Focused results and the mutation check are recorded in `reports/m9_after_api.log` and `reports/m9_mutation.log`. |
| M10 | COULD NOT RUN | Migration and integration tests now create/use a restricted PostgreSQL role, check INSERT/SELECT versus UPDATE/DELETE/TRUNCATE, test triggers separately, and verify that a superuser edit breaks the chain. The default run skipped all three PostgreSQL tests and the required run errored because PostgreSQL is unavailable locally; CI has not run. See `reports/m10_default.log` and `reports/m10_required.log`. |
| M11 | FIXED | A 2 GiB multipart request passes through the ASGI intake handler with streaming hashes and a 200 MiB RSS limit; measured growth and the whole-body-read mutation failure are in `FIX_REPORT.md`. |
| L1 | FIXED | Targeted intake, probe, demux, and OCR paths catch named errors and log fallback/failure details. |
| L2 | FIXED | Compose credentials must come from environment variables, the S3 client requires explicit credentials, and a static secret scan is part of the suite. |
| M12 | FIXED | Unsupported feature and result claims were removed. The test table is rendered from JUnit XML by the checked-in script. |

Additional environment note: the full local JUnit run records the public TSA request and two PostgreSQL tests as skipped when their services are unavailable. The required profile converts those service failures into test failures so they cannot appear as passing integration coverage.

# Evidence verification verdicts and CLI status

The approved rule is [docs/VERDICTS.md](docs/VERDICTS.md). Primary failure
verdicts, in order, are:

1. `FILE_HASH_MISMATCH`
2. `PACKET_MISMATCH`
3. `CHAIN_MISMATCH`
4. `MANIFEST_SIGNATURE_INVALID`
5. `SIGNER_NOT_TRUSTED`
6. `TIMESTAMP_TOKEN_MISMATCH` or `TIMESTAMP_INVALID`

Non-PASS states are `INTEGRITY_CONSISTENT_SIGNER_UNVERIFIED`,
`TIMESTAMP_UNVERIFIED`, and `TIMESTAMP_NOT_INDEPENDENT`. Every evaluated
failure is returned in `all_failures` in precedence order. Failure results
include `localization` with `kind` set to `packet`, `non_packet`, or
`structural`. Range offsets identify affected ranges, not the exact changed
byte. An exact first-differing-byte offset is reported only with a pristine
comparison copy.

CLI exit codes: `0` means `PASS` only; `10` means consistent but unverified or
non-independent test/simulated time; `20` means a verification failure; `64`
means usage or input/output error.

## Windows MP4 H.264/H.265 end-to-end prototype (2026-11-28)

The local [Forensic Workbench](forensic_workbench/README.md) now offers a complete-video job in **M4 → Stabilize Video**. Import an MP4 and select **Process Complete Imported MP4**. It executes isolated M1 intake, M2 verification, conservative M4 geometric restoration and optional M3 CLAHE/gamma, then retains a playable MP4, lossless FFV1, signed provenance and per-frame ledger. Start it from **Normal PowerShell (non-administrator)**:

```powershell
Set-Location -LiteralPath 'Z:\CCTV ANALYSIS PROJECT'
.\forensic_workbench\start_workbench.ps1 -BuildFrontend
```

Open `http://127.0.0.1:8765`. Current workbench jobs use a local test signer, simulated time and simulated WORM. They do not establish independent TSA trust or Object Lock. The full original 300-frame H.265 test completed and its retained [playable MP4](reports/m4_end_to_end_artifacts/owner_h265_mp4_full_20261128/playback_h265.mp4) verifies with the saved source bundle; a research H.264 file produced 255 decodable frames out of 257 declared. See the [end-to-end evidence report](reports/MP4_H264_H265_END_TO_END_PROTOTYPE.md) for measured results, source limitations and the still-open formal M4 gates.
