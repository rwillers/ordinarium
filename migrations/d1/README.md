# D1 migrations

These migrations initialize the fresh Cloudflare D1 persistence layer. Apply
them in filename order with Wrangler.

- `0001_baseline.sql` is a generated schema snapshot.
- `0002_reference_data.sql` contains generated application reference data. It
  intentionally excludes users and services.
- `0003_id_sequences.sql` adds collision-free numeric ID allocation.
- `0004_operational_state.sql` is the reviewed successor to the useful
  resilience state from the archived Python Worker experiment.
- `0005_legacy_id_sequence_sync.sql` prevents legacy SQLite-style ID writers
  from leaving sequences stale during the Phase 5 transition.
- `0006_user_text_overrides.sql` adds account-scoped house-use replacements for
  canonical liturgical texts.
- `0007_password_reset_cleanup_index.sql` bounds expired delivery-material
  cleanup to actionable password-reset states and expiry.
- `0008_service_templates.sql` stores named service configurations and a default per account and rite.
- `0009_service_history.sql` adds service revisions and account-scoped recovery snapshots.
- `0010_auth_rate_windows.sql` adds short-lived counters for each account.

- `0011_planning_defaults.sql` adds planning preferences and parish defaults.
- `0012_scripture_activation.sql` records the first validated ESV preview without text or credentials.

Regenerate the first two files from a freshly initialized main SQLite database:

```sh
./venv/bin/python scripts/cloudflare/generate_d1_baseline.py
```

The generator deliberately excludes `schema_migrations`, `id_sequences`,
`user_text_overrides`, `service_templates`, `service_history`, and `auth_rate_windows`. These are maintained as explicit cross-backend
migrations so existing and newly initialized D1 databases follow the same
reviewed forward-migration path.

Validate from an empty local D1 before applying remotely:

```sh
cd cloudflare
npx wrangler d1 migrations apply APP_DB --local --persist-to /tmp/ordinarium-d1
npx wrangler d1 migrations apply APP_DB --remote
```

Do not create or migrate `ordinarium-app-production` until staging validation is
complete.

Production data transfer and reconciliation are documented in
[`cloudflare/PHASE11_PRODUCTION_CUTOVER.md`](../../cloudflare/PHASE11_PRODUCTION_CUTOVER.md).
