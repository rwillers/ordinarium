# TODO

## Recommended roadmap

Help clergy and liturgists prepare, review, distribute, and celebrate a complete service each week. The phases suggest a development sequence. The five highest priorities are reusable service templates, integrated Scripture, reliable review and recovery, editing in context, and offline worship.

## Phase 1 — Make changes predictable and recoverable

### Copying and recovery

- [x] Let planners choose what to copy when creating a service or overwriting future services. Select order, enabled and disabled elements, liturgical options, and custom elements by default. Make lesson overrides, proper overrides, and the offertory sentence opt-in.
- [x] Preview changes before overwriting each destination. Explain which date-specific choices will be preserved or replaced and flag removed custom elements while preserving Planning Center publication records.
- [x] Verify copying between different Sundays with overrides on both services. Preserve destination overrides unless the planner selects them for replacement.
- [x] Add undo, redo, named versions, and restoration for individual planners. Save recovery points before bulk changes and allow recovery of recently deleted services.
- [x] Finish pending saves before navigation, export, sharing, or publishing. Show failures with a retry option and detect conflicting edits across tabs.
- [x] Make menus and dialogs usable by keyboard, with visible focus, accessible labels, and announced save and error states.

### Service actions and Planning Center

- [x] Evaluate whether to move the PCO sync approach to Planning Center’s newly launched MCP server, including its [Services write tools](https://www.planningcenter.com/changelog/global/new-mcp-write-tools-for-services).
- [x] Use consistent actions in the service editor’s Actions menu, Planning Center dialog, and the Services table’s row and bulk menus.
- [x] Offer **Create plan** and **Link existing plan** for unlinked services. Make **Review and publish** the primary action for linked services.
- [x] Publish one way. Preserve independently created items and update managed items in place. Limit whole-plan replacement to a single service under **Advanced options**.
- [x] Preview additions, changes, preserved items, and removals for each plan before publishing one or more services. Require explicit confirmation before replacing plan contents.

## Phase 2 — Speed up weekly preparation

See the [planning workflows and regression coverage](docs/phase2-verification.md) for the six implementation PRs.

- [x] Save named templates with rite, order, enabled elements, liturgical options, custom texts and positions. Choose an account default for each rite and apply a template to one or several dates.
- [x] Extend templates with parish-wide defaults, time, PCO service type and template, and export preferences.
- [x] Resolve the observance, readings, collects, and seasonal material for each new date. Let planners review exceptions before creating services.
- [x] Add seasonal presets for parish customs during Advent, Lent, Easter, and other seasons.
- [x] Show planned and unplanned Sundays, feasts, and holy days on the calendar. Generate recurring services for a month or season using different templates for different service times.
- [x] Search past services by prayer, reading, or custom text. Surface favorites and recently used selections in the editor.
- [x] Compare two services or compare a service with its template. Highlight changes in order, options, and text.

## Phase 3 — Complete and review the liturgy

[Verification, screenshots and source limits](docs/phase3-verification.md)

### Scripture and other texts

- [x] Support a preferred Bible translation per account and overrides per reading. Offer full text, abbreviated text, and references only, including alternate and optional passage portions.
- [x] Use the same selections in the rendered liturgy, live preview dialogs, shared services, PDF, and Word. Keep the Coverdale Psalter distinct from biblical Psalm translations.
- [x] Respect translation licensing and attribution requirements for display, export, sharing, and offline use. Retain the citation and flag unavailable text when retrieval fails.
- [x] Allow direct insertion of prayers from Occasional Prayers.

### Editing and review

- [x] Keep Plan for structure and metadata. Add **Edit liturgy** to open existing option dialogs from the rendered text, change prayers and alternate wording, and edit custom elements in context.
- [x] Explain liturgical options and relevant rubrics where planners make decisions.
- [x] Add **Review service** before sharing, exporting, or publishing. Check for missing texts, unresolved variables, empty custom elements, incompatible options, unintended omissions, and incomplete Scripture retrieval.
- [x] Flag readings that differ from the lectionary, overrides retained after date changes, and unpublished liturgy changes. Link each issue to the relevant control and allow planners to acknowledge intentional local practice.

## Phase 4 — Prepare for worship and distribution

[Phase 4 checks and remaining device tests](docs/phase4-verification.md)

### Celebrant mode

- [x] Provide a read-only, full-screen worship view with section navigation, remembered reading position, and optional screen wake lock.
- [x] Extend text-size controls with line spacing, margins, dark and warm backgrounds, and optional rubrics and celebrant instructions.
- [ ] Download a service for offline use, show the saved version and last update, and identify unavailable content. Verify that a tablet can reopen the service without a connection.

### Sharing and exports

- [x] Keep live links that follow edits and add published links tied to a chosen version. Show recipients when the version was last updated.
- [x] Allow link revocation, regeneration, optional expiration and passwords, and QR codes for congregational access.
- [x] Save PDF and Word preferences for parish branding, page size, typography, page breaks, headers, and footers.
- [x] Generate multiple editions from the same service.
  - **Celebrant** includes full text, readings, rubrics, and instructions.
  - **Congregational bulletin** includes responses, hymns, readings, and selected prayers.
  - **Order of service** gives an outline with references.
  - **Musician** highlights cues, transitions, headings, and relevant texts.
  - **Reader** includes appointed readings and their introductions and conclusions.

## Phase 5 — Support parish collaboration

[Phase 5 verification and combined acceptance checklist](docs/phase5-verification.md)

1. **Shared planning**
   - [x] Add team accounts and parish workspaces with owner, editor, and viewer permissions.
   - [x] Share services, templates, element libraries, and house-use texts within each workspace.
2. **Review and approval**
   - [x] Add element-level comments, notifications, and author attribution in version history.
   - [x] Track draft, in review, approved, and published states. Keep an approved version available while edits continue.
3. **Ministry coordination**
   - [x] Provide role-specific views and private element notes for clergy, readers, and musicians. Exclude internal notes from public links and printed materials.
   - [x] Connect participant assignments to PCO team information where available.
   - [x] Associate hymns, music selections, and cues with their positions in the liturgy.

## Phase 6 — Expand rites and integrations

### Additional liturgies in suggested order

- [x] [Morning Prayer and Evening Prayer](docs/phase6b-verification.md)
- [x] [Ash Wednesday and Holy Week services](docs/phase6c-verification.md)
- [x] [Compline](docs/phase6b-verification.md)
- [x] [Burial of the Dead](docs/phase6d-verification.md)
- [x] [Holy Matrimony](docs/phase6d-verification.md)
- [x] [Holy Baptism and Confirmation](docs/phase6d-verification.md)
- [ ] Additional prayer books, sacramentaries, missals, and traditions

### Presentation and export

- [ ] Add ProPresenter support and evaluate other export formats and integrations against parish workflows.

### Eucharistic ordering from “Additional Directions”

- [x] Add **[1662 Order](docs/phase6a-audit.md#1662-order-verification)** to the Anglican Standard Text reordering control on the service page. When updating the ordering logic, support repeated elements and adjust how the existing database elements are split. Preserve both occurrences of the Lord’s Prayer and follow the Communion footnote.

  - The Lord’s Prayer
  - The Collect for Purity
  - The Decalogue
  - The Collect of the Day
  - The Lessons
  - The Nicene Creed
  - The Sermon
  - The Offertory
  - The Prayers of the People
  - The Exhortation
  - The Confession and Absolution of Sin
  - The Comfortable Words
  - The Sursum Corda
  - The Sanctus
  - The Prayer of Humble Access
  - The Prayer of Consecration and the Ministration of Communion (ordered according to the footnote)
  - The Lord’s Prayer
  - The Post Communion Prayer
  - The Gloria in Excelsis
  - The Blessing

## Completed investigations

- [x] PCO integration enhancement: Investigate ability to use PCO templates when creating PCO services (for teams, non-order elements).
- [x] PCO integration enhancement: Investigate ability to delta update PCO services.
