# Planning Center sync decision

Keep the per-user Planning Center Services API connection for now. Ordinarium already tracks item IDs, reconciles interrupted creates and processes queued jobs using the planner’s OAuth connection. The [new MCP write tools](https://www.planningcenter.com/changelog/global/new-mcp-write-tools-for-services) support several useful operations. This assessment used the published tool contracts and mocked plans. No live plan was edited.

| Operation | Fit for Ordinarium |
| --- | --- |
| Create from template | The MCP tool creates 1–12 plans from a template or previous plan and derives timing from the service type’s recent schedule. Ordinarium accepts an explicit date and time for each plan and permits creation without a template. Check irregular services and missing times before switching. |
| Create, update or delete items | All three operations are available. A migration would need to preserve per-user authorization, item mapping, operation markers, retry handling and the review step. Deleting items also removes their notes, assignments and attachments. |
| Reorder items | The MCP tool accepts the entire order with each ID exactly once. This is the strongest candidate for a follow-up. Test mixed linked and unlinked items on a disposable plan, including concurrent additions, and verify that notes and attachments survive. |

## Review limits

Reviews expire after 15 minutes. Each active batch row is checked again before execution. Remote changes during a sync and partial provider failures remain possible. Check the plan before retrying a failed operation. An order change can still require deleting and recreating linked items. The preview flags this and requires confirmation. A new plan may also inherit items from a selected Planning Center template. Local undo cannot restore remote data.
