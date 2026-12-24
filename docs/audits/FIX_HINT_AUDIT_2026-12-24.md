# Fix hint audit — 2026-12-24

Question: does every fix hint that names an API, command or option match the vendor documentation?

Sources per entry: [`fix-sources.tsv`](fix-sources.tsv). Re-check with
`python3 scripts/check_fix_sources.py --allow-network`. A hit proves that the source names the term;
whether the hint is correct was read by hand.

## Corrected

| Rule | Was wrong |
|---|---|
| `web.pwa_workbox_api_bypass` | Recommended a `urlPattern` anchored with `^` at the path. Workbox tests a RegExp against the full URL, so it never matched. The passing probes used the same pattern; the check now reports it |
| `web.sms_gsm7_unicode_overflow` | Asked to replace `€`. It is in the GSM-7 extension table and counts as two characters |
| `web.stripe_deposit_immediate_capture` | Named a fixed fee; the fee depends on amount and tariff |

## Limits

- Xcode's "Update to recommended settings" has no Apple documentation page; the source is a forum thread.
- `python.yahoo_chart_last_bar_dropped` names fields of an undocumented Yahoo response. Not verifiable against a vendor source.
- Menu paths in Xcode were checked against Apple's text, not in a running Xcode.

## Rules without an entry

Read as well. Their hints describe a procedure, project files or basic language features, with no
vendor API to look up:

`apple.bridging_header_pragma_once`, `apple.empty_usage_description`, `apple.force_unwrap_or_try`,
`apple.platform_conditional_type_used_unguarded`, `apple.release.asset_contents_json`,
`apple.release.plist_syntax`, `apple.release.scheme_target_reference`,
`apple.release.scheme_test_action_empty`, `apple.release.shared_scheme_xml`, `apple.release.xcstrings_json`,
`apple.release.xcstrings_untranslated`, `apple.swiftui_async_data_focus_write`,
`apple.swiftui_invisible_focus_target`, `apple.swiftui_sensitive_text_blur`,
`brand.derived_asset_named_after_brand`, `brand.hardcoded_in_display`, `brand.manual_derivation_comment`,
`docs.blank_lines_at_eof`, `docs.result_value_not_emitted`, `docs.trailing_whitespace`,
`docs.unquoted_shell_placeholder`, `dotnet.config_field_without_consumer`, `dotnet.data_path_single_source`,
`gate.reads_from_gitignored_artifact`, `gate.runner_accepts_zero_tests`, `gate.unmeasured_without_cause`,
`godot.add_child_before_configure`, `godot.app_config_missing_support_email`, `godot.missing_main_scene`,
`godot.mobile_orientation_mismatch`, `godot.number_in_catalog_text`, `godot.private_call_on_other_object`,
`godot.root_directory_pollution`, `godot.save_dictionary_missing_reset`, `godot.save_per_booking`,
`godot.test_helper_assert_then_success`, `godot.test_wrapper_exit_only`,
`godot.tween_moving_target_position`, `godot.warning_in_hot_loop`, `godot.whats_new_missing_for_version`,
`i18n.catalog_key_parity`, `i18n.orphan_catalog_keys`, `i18n.string_concatenation`,
`media.tts_without_duration_guard`, `protocol.ui_named_runtime_term`, `python.hardcoded_fx_fallback`,
`python.yahoo_chart_last_bar_dropped`, `quality.assistant_trace`, `quality.child_output_head_truncated`,
`quality.contract_expressions`, `quality.contract_proof_without_runner_writer`,
`quality.contract_runtime_evidence`, `quality.display_text_as_anchor`, `quality.duplicate_literal_list`,
`rpi.bare_except`, `rpi.config_not_validated_at_start`, `rpi.hardware_import_not_isolated`,
`rpi.io_without_timeout`, `secrets.credential_in_url`, `secrets.hardcoded_credential`,
`store.ai_generation_safeguards_missing`, `store.apple_trademark_in_description`,
`store.apple_trademark_in_metadata`, `unreal.config_value_without_reader`,
`unreal.definition_without_caller`, `unreal.objectfinder_silent_failure`, `web.anonymous_testimonial`,
`web.checked_input_accent_without_foreground`, `web.empty_catch_block`, `web.hardcoded_endpoint`,
`web.i18n_target_has_children`, `web.ios_push_prompt_on_mount`, `web.legal_pages_missing`,
`web.legal_placeholder`, `web.local_asset_missing`, `web.path_normalize_keeps_double_slash`,
`web.search_selection_resets_category`, `web.secret_reaches_browser`, `web.server_only_reaches_browser`,
`web.swallowed_fetch_error`, `web.textarea_draft_memory_only`
