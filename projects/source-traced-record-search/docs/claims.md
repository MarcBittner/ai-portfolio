# Claims checked for README.md

- "holds the bad records" | src/tracedrag/pipeline.py problems() | pytest test_bad_records_are_held_with_a_reason
- "searches only what the asking role may see" | pipeline.search() | pytest test_role_without_access_gets_no_source_and_the_switch_shows_why_it_matters
- "shows the path from each answer back to its source" | pipeline.answer() | pytest test_answer_comes_from_the_newest_result_with_its_lineage
- "13 labelled questions as a release gate" | data.QUESTIONS | pytest test_release_gate_passes_and_blocks_when_a_guard_is_off
- "three ways of splitting records" | pipeline.CHUNKING | pytest test_chunks_cut_mid_sentence_lose_answers
- "your own HL7 v2 lab result" | api.load | pytest test_a_sent_message_is_checked_and_a_broken_one_is_refused
- "Export the chunks as JSONL" | pipeline.export() | pytest test_export_carries_lineage_and_only_loaded_records
