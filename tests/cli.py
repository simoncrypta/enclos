"""Run with python3 tests/cli.py ./enclos as a non-root user on Linux."""

from pathlib import Path
import sys

sys.dont_write_bytecode = True

import cancellation
import copy_cases
import create
import publication
import trees
from helpers import checkout


tests = (
    trees.reports_version_without_git,
    create.creates_from_commit_and_remote_without_extra_branches,
    create.requires_an_existing_local_branch,
    create.refuses_a_branch_that_changes_during_create,
    create.respects_branch_reserved_by_bisect,
    create.refuses_alias_to_occupied_branch,
    create.refuses_branch_replaced_by_alias,
    create.checks_out_existing_branch_in_configured_parent,
    create.refuses_collisions_and_bad_inputs,
    create.rolls_back_failed_branch_creation,
    create.rolls_back_partial_checkout_and_keeps_existing_branch,
    create.preserves_competing_branch_and_ignored_work,
    create.keeps_checkout_when_git_cannot_inspect_it,
    create.preserves_tracked_edit_despite_ignore_stat,
    create.never_recreates_a_vanished_branch_from_a_remote,
    cancellation.stops_update_ref_on_cancellation,
    cancellation.stops_captured_git_on_kill,
    cancellation.group_cancellation_stops_git_filter,
    copy_cases.copies_only_main_ignored_files,
    copy_cases.skips_excluded_folders_and_worktrees,
    copy_cases.preserves_existing_paths_and_does_not_follow_links,
    copy_cases.refuses_wrong_directory_or_extra_arguments,
    copy_cases.skips_files_that_disappear_after_listing,
    copy_cases.forwards_git_warnings_on_success,
    copy_cases.reports_git_failure,
    copy_cases.reports_unreadable_file_without_leaving_a_partial_copy,
    publication.interrupted_copy_leaves_a_private_orphan_and_reruns_safely,
    publication.competing_copies_publish_only_a_complete_tree,
    publication.merges_when_a_destination_appears_during_copy,
    publication.failed_publish_cleans_read_only_subtrees,
    publication.merges_after_staging_an_execute_only_subdirectory,
    copy_cases.copies_a_read_only_directory,
    trees.lists_registered_trees,
    trees.removes_only_the_checkout,
    trees.refuses_non_roots_and_locked_trees,
    trees.refuses_untracked_and_uncommitted_work,
    trees.refuses_same_size_edit_with_restored_mtime,
    trees.refuses_replaced_and_nested_trees,
    trees.refuses_redirected_checkout,
    trees.refuses_submodule_storage,
    trees.refuses_filters_without_running_them,
    trees.rechecks_dirty_state_at_removal,
    trees.refuses_uncertain_status,
    trees.reports_unreadable_tracked_file,
    trees.refuses_hidden_changes,
    trees.refuses_case_collisions,
    trees.refuses_hidden_mode_changes,
    trees.refuses_changes_hidden_by_fsmonitor,
    trees.refuses_lossy_path_matches,
)


def run(binary, cases):
    binary = Path(binary).resolve()
    for test in cases:
        with checkout() as (src, dst):
            test(binary, src, dst)
            print("ok", test.__name__)


if __name__ == "__main__":
    run(sys.argv[1], tests)
