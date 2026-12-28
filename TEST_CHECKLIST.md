# LIAT verification checklist

## Automated regression coverage

Run `python manage.py test` in the project directory with the normal settings.
The existing 50 tests plus 10 new tests cover workflow and dashboard validation. Test
names below match `core/test_workflow_validation.py` exactly.

- test_refinement_preserves_original_and_allows_qualified_assignment
- test_forward_unassigned_and_destination_only_controls
- test_forward_rejects_unmanaged_group_and_missing_reason
- test_refine_requires_authorised_coordinator_reason_and_different_type
- test_refinement_transaction_rolls_back
- test_inactive_equipment_post_rejected
- test_inactive_eligibility_components_block_assignment
- test_release_in_progress_and_completed
- test_initial_reason_optional_reassignment_reason_mandatory
- test_dashboard_metrics_sort_and_clickable_title

## Required practical verification (record real observations)

| Verification | Status |
|---|---|
| Fresh installation by another person on another physical computer | Pending |
| Three unfamiliar participants complete usability tasks | Pending |
| Complete maintenance workflow on different physical devices | Pending |
| New hosted revision, HTTPS, cookies and expiry verified | Pending |
| Small-scale load test | Optional, not yet performed |

Use fictional data and never include passwords in evidence. For usability,
record participant anonymous ID, device, task, start/end time, success,
difficulty, and feedback. Tasks: submit a fault; coordinator review/refine or
forward/assign; technician identify most urgent task and start/complete;
coordinator close and inspect history. No invented outcomes.

For independent installation, provide only README.txt and repository link;
record OS, Python/Django versions, commit, setup and test outcome, and obstacles.
For cross-device workflow, record each physical device and user role, request
ID, status transitions, observed times and screenshots. Keep credentials private.

## Browser demonstration scenarios

| ID | Scenario | Expected result | Current final-verification status |
|---|---|---|---|
| B01 | Student fault reporting | New request Submitted; original unit/room recorded | To verify |
| B02 | Requester privacy | Another requester cannot see/open the request | To verify |
| B03 | Shared intake | Unassigned request initially visible to authorised coordinators | To verify |
| B04 | Qualified assignment | Valid group/technician choice; first assignment reason optional, invalid choice refused | To verify |
| B05 | Coordinator scope | Out-of-group coordinator cannot manage assigned work | To verify |
| B06 | Technician privacy | Only currently assigned technician can work on a request | To verify |
| B07 | Completion guard | Empty resolution note rejected | To verify |
| B08 | Reassignment | Assigned status and assignment history correctly recorded | To verify |
| B09 | Return for correction | Same technician: In Progress; different: Assigned | To verify |
| B10 | Workflow closure | Coordinator closes completed work; closed request cannot be changed | To verify |
| B11 | Equipment move | Request's original unit/room remains unchanged | To verify |
| B12 | Reports | Status, completed, overdue and group workload counts correct | To verify |
| B13 | Dashboard filters | Role-relevant filters and sorting are usable | To verify |
| B14 | Deadline management | Coordinator sets/updates/clears with reason; history saved | To verify |
| B15 | Administrator role | Admin cannot perform coordinator actions; master-data edits work | To verify |
| B16 | Request Django Admin | MaintenanceRequest is view-only, including superusers | To verify |
| B17 | Classification refinement | Original type retained, actor/reason/new type recorded | To verify |
| B18 | Unassigned forwarding | Destination coordinator can assign; prior coordinator loses access | To verify |
| B19 | No qualified technician | Informational warning and review remains possible | To verify |
| B20 | Active task order and metrics | Overdue first, then priority/deadline; finished last; rejected included | To verify |

For negative tests, confirm HTTP 403 or a validation error and verify no
unauthorised database change. Capture screenshots if used in the thesis.

## Final submission checks

- [ ] Fresh-clone installation completed using tracked migrations.
- [ ] `README.txt` instructions and local demo accounts checked.
- [ ] `python manage.py test` completed and results recorded accurately.
- [ ] UI, Django Admin and request history reviewed in browser.
- [ ] Final thesis states only features truly present in this version.
- [ ] Process/state/sequence diagrams are distinct and match the code.
- [ ] No `.venv`, local `.sqlite3`, real credentials or `.env` files in Git.
- [ ] Updated public GitHub repository is accessible to the supervisor.
- [ ] Final commit and ZIP, if sent, contain source, migrations, tests,
      requirements and `README.txt`.

## Release verification evidence

All 60 automated Django tests passed using the normal password hashing and
settings in the isolated Linux verification environment (65.264 seconds).
Fresh migrations,
including 0003, succeeded; seed_demo created 15 fictional requests and the
system check reported no issues. These results refer to the tested source
copy, not the as-yet-unupdated public application.

Earlier verification of commit 1f03de5 included 50 passing tests on Windows and a database restoration check. Repeat physical-device and hosted verification for the current release.

Known limitations: fictional academy demonstration; no production-scale or penetration testing, PostgreSQL deployment, or report export has been verified.
