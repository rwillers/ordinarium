# Ordinarium: a liturgy planning workspace

Ordinarium is a liturgy planning workspace that incorporates the structure and rubrics of the Anglican Church in North America (ACNA) *Book of Common Prayer* (2019), enabling clergy and liturgists to assemble, order, and manage liturgical orders of service. It supports the selection of propers, readings, prayers, and ceremonial elements; their arrangement into a coherent liturgy; and export or sharing for use in planning, presentation, or printed materials. Though focused initially on Anglican eucharistic services, Ordinarium is designed to accommodate additional rites and traditions as the platform develops.

## Table of contents
- Overview
- Features
- Liturgical text conventions
- Database structure
- Tech stack
- Development
- Roadmap

## Features
- Compose a full liturgical order by selecting propers, readings, and prayers from the ACNA 2019 BCP.
- Enforce rubrical sequencing while allowing flexible overrides for local practice.
- Export or share services for worship planning and, in the future, presentation software or printable leaflets.
- Planned: role-based access (e.g., clergy, musicians, readers), history/audit trail, and support for additional rites.

## Liturgical text conventions

All service texts are represented in Markdown.

- Service titles use H1 (e.g., "The Order for the Administration of the Lord’s Supper or Holy Communion, Commonly Called the Holy Eucharist").
- Service subtitles use H2 (e.g., "Renewed Ancient Text").
- Service sections use H3 (e.g., "The Acclamation").
- Rubrics use italic face.
- Celebrant text uses regular face.
- People text uses bold face (**Text**).
- Scripture references use H6.
- When there is optionality on the rendition of a piece of text (e.g., the Kyrie), an unordered list is used, including use of double-space line breaks to preserve formatting.
- Preformatted text uses double-space line breaks to preserve formatting (e.g., "We believe in one God,\[\_\]\[\_\]⮐").
- Preformatted paragraphs (e.g., the Creeds) use code formatting (four spaces, resulting in \<pre\>\<code\> blocks).
- Variables that are intended to be filled in with propers or other seasonal language are indicated using double curly quotation marks (e.g., "{{variable_name}}").
- App UI titles and headers use sentence case (e.g., "Calendar lookup").

## Database structure

Note that the SQLite database materializes former JSON virtual columns into real columns, while still storing JSON payloads in specific fields (for example `services.text_order`, `services.text_disabled`, `services.lesson_overrides`, and `texts.subcycles`). Properdata (holidays, fragments, subcycles) is embedded in `ordinarium/schema.sql` and applied to existing databases via `scripts/migrate_db.py`.
When updating JSON text fields via SQL migrations, prefer building multiline strings with `char(10)` concatenation instead of embedding `\n` escapes; SQLite may preserve literal `\n` sequences, which then render as backslashes in output.

## Tech stack
- Python 3.11+
- Flask (Jinja templates, blueprints)
- SQLite
- HTML/CSS/JS front end
- Gunicorn for production serving

## Development (local)
1) Install Python 3.13 (for example, `brew install python@3.13`), then create and activate the virtual environment: `python3.13 -m venv venv` and `source venv/bin/activate`.
2) Install dependencies: `pip install -r requirements.txt`.
3) Initialize the database: `flask --app ordinarium init-db`.
4) If upgrading an existing database, run `python scripts/migrate_db.py`.
5) Run the app: `flask --app ordinarium run`.
6) Alternate run (debug enabled): `ORDINARIUM_DEBUG=1 python app.py`.

Cloudflare staging deployments and production promotions follow the
[production promotion runbook](cloudflare/PHASE9_DEPLOYMENT_PATHS.md#production-promotion-runbook).

## UI patterns: shared table

The app uses a shared table pattern for tabular data. New table-like views should default to this pattern unless there is a specific reason to diverge.

**Shared table markup**
- Wrap each shared table in `<div class="shared-table-wrap">...</div>` to keep horizontal scrolling inside the table on small screens.
- Group a section heading and its bulk action form in `.table-toolbar` to align the controls with the heading. The selection count appears beside the heading or alongside the actions when there is no toolbar.
- Use the `shared-table` class on a `table` element.
- `th[data-sort-key]` with a `.shared-table-sort` button enables click-to-sort and chevrons.
- Action menus use the shared dropdown macro (`_dropdown_menu.html`) with the `icon` variant inside a `.shared-table-actions` cell.
- Optional columns:
  - Selection: `th.shared-table-select` and `td.shared-table-select` with row checkboxes.
  - Action: `th.shared-table-actions` (often blank) with dropdown menu.
  - Handle: `td.shared-table-actions` with `.shared-table-handle` if you need reordering.
  - Details: free-form content (often combined “Title and text”).
- Optional footer:
  - Add `data-pagination="true"` to enable the shared footer with record counts and paging controls.
  - Configure page size with `data-page-size="25"` and choices via `data-page-size-options="10,25,50,100"`.
  - The footer is hidden when all rows fit the smallest page size. Previous and Next appear only when there are multiple pages.

**Behavior**
- Sorting and optional client-side pagination are handled by `ordinarium/static/scripts/shared_table.js` for any `.shared-table` on the page.
- Sorting returns to the first page. Checked rows stay selected across pages and count toward bulk actions.
- Dropdown toggles, positioning, focus trapping, and ESC-to-close are handled by `ordinarium/static/scripts/dropdown_menu.js`.

## UI patterns: shared dropdown menus

- Use the shared Jinja macro in `ordinarium/templates/_dropdown_menu.html`.
- Use the `icon` variant for row/action menus that include icons.
- Use the `regular` variant for text-led menus (for example, the header "Menu" dropdown and service-page "Actions" dropdown).
- The app-wide dropdown controller is `ordinarium/static/scripts/dropdown_menu.js`.

### Turnstile (Cloudflare)
Turnstile is disabled by default in local/dev. It is enabled when both keys are set and
`TURNSTILE_ENABLED` is true (defaults to false in dev, true otherwise).

Optional env vars:
- `TURNSTILE_ENABLED=true|false`
- `TURNSTILE_SITE_KEY=...`
- `TURNSTILE_SECRET_KEY=...`

## Service templates and copying

On **Services**, choose **Save as template** under **Service templates**, select a saved service and name the template. A template keeps a snapshot of the rite, order, visibility, liturgical options and custom elements. Changes to the original service do not change the template. Open the template’s menu and select **Make default for this rite** to preselect it for that rite on your account.

Choose **Add services** next to a saved template. Select **Multiple services** to generate a list of dates from the same template. Each date gets its own observance and seasonal material. To reuse date-specific selections, choose **Copy from existing service** and explicitly select lesson overrides, proper overrides or the offertory sentence.

To apply a saved template to existing services, select upcoming services of the same rite, choose **Apply template**, then review and confirm.

To copy from another service, open **Copy elements to...** in the source service. Choose the fields and destinations, then **Review changes**. Copies preserve the destination’s Planning Center publication records. Review any resulting plan changes when publishing. Check the listed removals before applying changes.

If a copy or template update stops midway, the results show which services were updated and which still need attention. Review the remaining services to see a fresh preview before applying again. Check any unconfirmed services individually. Use **Undo** in each updated service to reverse its changes.

## Recovering a service

Use **Undo** or **Redo** in the service editor. The last 50 edits are available across sessions, including changes made by copying or applying a template. A new edit clears redo. **Versions** saves a named snapshot that can be restored later. Restoring a version changes the local service and can be undone. It does not reverse changes in Planning Center.

Deleted services appear in **Services → Recently deleted** for 30 days. Opening Services clears expired snapshots for that account. Restoring a service does not reactivate shared links or reconnect a Planning Center plan.

Use **Retry save** after a connection failure. If another tab saved first, copy any unsaved text before choosing **Reload latest**.

## Roadmap
- Refer to [TODO](TODO.md)

## Publishing to Planning Center

Open **Actions → Planning Center** in the service editor. Create a plan or link an existing one, then choose **Review and publish**. Planning Center items added separately stay in the plan. Check the proposed order, title and text comparisons, additions and removals. Edits made in Planning Center require confirmation before they are overwritten.

For multiple dates, select upcoming services and choose **Planning Center → Review changes**. Choose a destination for each service, check the previews, and select **Publish**. Publication is one-way. Local recovery never undoes changes in Planning Center.

For one linked service, **Advanced options → Disconnect** leaves the plan intact. **Replace entire plan contents** deletes all items in the reviewed plan, including songs and their attached production details. See the [publication rules and disposable plan checklist](docs/planning-center-sync.md).
