# Publishing to Planning Center

Ordinarium publishes the liturgy. Planning Center manages songs, media, scheduling, assignments, notes, and other production details. Publishing never writes Planning Center content back to the local service. **Published** records a successful publication and does not monitor subsequent remote edits.

## Ownership and review

- Linking an existing plan leaves its contents intact. Matching titles do not establish ownership. Review the first publication for possible duplicate titles, especially on plans built by hand.
- Standard publication updates only the title and HTML details of managed items. A mapping connects a service element to its Planning Center item ID. A per-element operation marker can recover a successful create if recording its ID failed. Ambiguous markers stop publication. Legacy mappings to songs, headers or media never authorize changing or deleting those items in standard publication.
- Compare the live title and details to the last published fingerprint and the proposed text. A remote edit requires explicit approval before overwrite. A missing managed item is flagged for recreation. Removed or disabled managed elements are listed for deletion. Removing an item can destroy notes, assignments, timing, slides and attachments.
- Local undo, redo, versions, copying and templates preserve the current publication records. Older snapshots may contain obsolete mappings. Restoring them ignores those fields. Disconnecting clears the local link without changing the plan.
- **Replace entire plan contents** is available only for one linked service under **Advanced options**. It deliberately deletes every reviewed plan item, including independently added items, before recreating the liturgy. Local undo cannot reverse this.

## Retrying plan creation

The service editor and both batch workers remember plan creation, service time, and template import separately. If setup stops, check Planning Center first. If the correct plan exists, verify its service time and template and choose **Link existing plan**. An uncertain template import requires checking the remote plan because repeating it can duplicate assignments or notes.

Retrying with the same settings before linking resumes unfinished setup. Once linked, use **Review and publish** to finish publishing. Disconnecting and selecting **Create plan** starts a new plan, even with identical settings. If the connection changes after review, open a fresh review.

## API decision

The [Planning Center MCP write tools](https://www.planningcenter.com/changelog/global/new-mcp-write-tools-for-services) support item creation, editing, deletion and reorder. The [Services API](https://api.planningcenteronline.com/services/v2/documentation) also exposes the plan's `item_reorder` action. Keep the existing per-user OAuth connection, explicit service dates and times, and durable queue. A plan template supplies teams, positions and notes with item copying disabled.

For order changes, place the desired liturgy in the managed positions, preserving the relative order of other items. Send every ID exactly once to `item_reorder` and check the result. A stale list or failed reorder stops publication. There is no delete-and-recreate fallback.

Reviews expire after 15 minutes. Confirmation rechecks the service, mappings and plan. Each queued row rechecks its own review before writing. Publishing and changes to the plan connection share a per-service lock. Planning Center calls cannot form a single transaction. If an error occurs after partial publication, inspect the plan and review again before retrying.

## Disposable plan check

1. Use a dedicated test service and a disposable plan. Add a song, header, assignment and note in Planning Center. Record their IDs.
2. Link and publish. Confirm a second review shows no duplicate additions. Edit a managed text and reorder two managed items in Ordinarium. Publish again and verify that existing IDs and production details survive.
3. Edit a managed title or text in Planning Center. Check the comparison, cancel, and verify that neither side changed. Change the plan after opening a review and verify that confirming the stale review sends no writes.
4. Disable a managed item and confirm that only it is listed for removal. Undo locally and review again. Test full replacement only on a plan whose entire contents can be discarded.
