"""Service checkpoints. Mutations and their preimages share one gateway batch."""

import json

from flask import flash, g, jsonify, redirect, render_template, request, url_for

from .auth_session import login_required
from .plan_context import build_plan_context
from .service_defaults import DEFAULT_RITE, OFFERTORY_DEFAULT_PREFIX
from .db import get_database_gateway
from .error_pages import render_error
from .infrastructure import DatabaseStatement as SQL

FIELDS = (
    "title",
    "rite",
    "season",
    "service_date",
    "observance_handle",
    "text_order",
    "text_disabled",
    "lesson_overrides",
    "proper_overrides",
    "offertory_sentence_id",
    "service_option_values",
    "revision",
)
CUSTOM = ("id", "title", "text", "created_at", "stable_token")
LINKS = ("ordinarium_token", "pco_item_id", "last_content_hash", "last_position")


def _pairs(columns):
    return ", ".join(f"'{key}', {key}" for key in columns)


SNAPSHOT = f"""json_object({_pairs(FIELDS)},
    'custom', (select json_group_array(json_object({_pairs(CUSTOM)}))
               from service_custom_elements where service_id=s.id and user_id=s.user_id),
    'plan', (select pco_plan_id from service_pco_links where service_id=s.id),
    'links', (select json_group_array(json_object({_pairs(LINKS)}))
              from service_pco_item_links where service_id=s.id))"""
INSERT = "insert into service_history(user_id,service_id,kind,label,snapshot) "


class ServiceConflict(Exception):
    pass


def checkpoint(owner, service_id, revision, label, kind="undo", clear_redo=True):
    # A stale revision makes the scalar subquery NULL. The NOT NULL constraint
    # rolls back the whole batch, including any pending custom-element edits.
    statements = [
        SQL(
            INSERT
            + f"values (?,?,?,?, (select {SNAPSHOT} from services s where id=? and user_id=? and revision=?))",
            (owner, service_id, kind, label, service_id, owner, revision),
        )
    ]
    if clear_redo:
        statements.append(
            SQL(
                "delete from service_history where user_id=? and service_id=? and kind='redo'",
                (owner, service_id),
            )
        )
    return statements


def run_guarded(db, statements, revisions, owner):
    try:
        db.batch(statements)
    except Exception as error:
        for service_id, expected in revisions.items():
            row = db.fetch_one(
                "select revision from services where id=? and user_id=?",
                (service_id, owner),
            )
            if not row or row["revision"] != expected:
                raise ServiceConflict from error
        raise


def save_edit(db, service_id, payload, update, extra=()):
    owner = payload["user_id"]
    revision = payload["revision"]
    supplied = request.headers.get("X-Service-Revision")
    if supplied is not None and supplied != str(revision):
        raise ServiceConflict
    statements = checkpoint(owner, service_id, revision, "Before edit")
    run_guarded(db, [*statements, *extra, update], {service_id: revision}, owner)
    g.saved_revision = revision + 1


def archive_services(db, owner, ids):
    if not ids:
        return
    for index in range(0, len(ids), 90):
        chunk = ids[index : index + 90]
        condition = "user_id=? and id in (" + ",".join("?" for _ in chunk) + ")"
        params = (owner, *chunk)
        db.batch(
            [
                SQL(
                    INSERT
                    + f"select user_id,id,'deleted',coalesce(nullif(title,''),'Untitled service'),{SNAPSHOT} from services s where "
                    + condition,
                    params,
                ),
                SQL("delete from services where " + condition, params),
            ]
        )


def deleted_services(db, owner):
    expired = (
        "kind='deleted' and created_at <= datetime('now','-30 days') and user_id=?"
    )
    if db.fetch_one(
        "select 1 from service_history where " + expired + " limit 1", (owner,)
    ):
        db.execute(
            "delete from service_history where user_id=? and service_id in (select service_id from service_history where "
            + expired
            + ")",
            (owner, owner),
        )
    return db.fetch_all(
        """select id,label,created_at,json_extract(snapshot,'$.service_date') as service_date
        from service_history where user_id=? and kind='deleted' order by id desc""",
        (owner,),
    )


def history_context(db, owner, service_id):
    rows = db.fetch_all(
        """select id,kind,label,created_at from service_history
        where service_id=? and user_id=? and kind in ('named','undo','redo') order by id desc""",
        (service_id, owner),
    )
    return {
        "versions": [r for r in rows if r["kind"] == "named"],
        "has_undo": any(r["kind"] == "undo" for r in rows),
        "has_redo": any(r["kind"] == "redo" for r in rows),
    }


def _restore_children(owner, service_id, entry, skip_links=False):
    statements = []
    for table, key, columns in (
        ("service_custom_elements", "custom", CUSTOM),
        ("service_pco_item_links", "links", LINKS),
    ):
        if key == "links" and skip_links:
            continue
        statements.append(SQL(f"delete from {table} where service_id=?", (service_id,)))
        prefix = "service_id,user_id" if key == "custom" else "service_id"
        values = "h.service_id,h.user_id" if key == "custom" else "h.service_id"
        extracts = ",".join(f"json_extract(j.value,'$.{col}')" for col in columns)
        statements.append(
            SQL(
                f"""insert into {table}({prefix},{','.join(columns)})
            select {values},{extracts} from service_history h,json_each(h.snapshot,'$.{key}') j
            where h.user_id=? and h.service_id=? and h.id=?""",
                (owner, service_id, entry),
            )
        )
    return statements


def history_response(db, owner, service_id, revision):
    context = build_plan_context(
        service_id, DEFAULT_RITE, owner, OFFERTORY_DEFAULT_PREFIX
    )
    history = history_context(db, owner, service_id)
    # A second editor may have saved between the batch and the readback.
    current = db.fetch_one(
        "select revision from services where id=? and user_id=?", (service_id, owner)
    )
    if not current or current["revision"] != revision:
        raise ServiceConflict
    g.saved_revision = revision
    return jsonify(
        ok=True,
        rows=render_template("_service_rows.html", **context),
        observance=render_template("_service_observance.html", **context),
        hints=render_template("_service_hints.html", **context),
        service=context["service"],
        lesson_alternate_options=context["lesson_alternate_options"],
        can_share=context["can_share"],
        has_undo=history["has_undo"],
        has_redo=history["has_redo"],
    )


def register_history_routes(bp):
    @bp.errorhandler(ServiceConflict)
    def conflict(_error):
        message = "This service changed elsewhere. Reload the latest version before editing again."
        if request.headers.get("X-Service-Revision") is not None:
            return jsonify(ok=False, error=message), 409
        return render_error(message, 409)

    @bp.after_request
    def saved_revision(response):
        if hasattr(g, "saved_revision"):
            response.headers["X-Service-Revision"] = str(g.saved_revision)
        return response

    @bp.post("/service/<int:service_id>/history")
    @login_required
    def service_history(service_id):
        db = get_database_gateway()
        owner = g.user["id"]
        revision = request.form.get("revision", type=int)
        current = db.fetch_one(
            "select revision from services where user_id=? and id=?",
            (owner, service_id),
        )
        if not current:
            return render_error("Service not found.", 404)
        if revision != current["revision"]:
            raise ServiceConflict
        action = request.form.get("action")
        if action == "name":
            label = request.form.get("label", "").strip()
            if not label or len(label) > 80:
                return render_error("Enter a version name of up to 80 characters.", 400)
            statements = checkpoint(owner, service_id, revision, label, "named", False)
            message = "Version saved."
        elif action in ("undo", "redo", "restore"):
            kind = "named" if action == "restore" else action
            row = db.fetch_one(
                """select id,snapshot from service_history where user_id=? and service_id=? and kind=?
                and (kind!='named' or id=?) order by id desc limit 1""",
                (owner, service_id, kind, request.form.get("version_id", type=int)),
            )
            if not row:
                return render_error("No matching version available.", 404)
            snapshot = json.loads(row["snapshot"])
            statements = checkpoint(
                owner,
                service_id,
                revision,
                "Before " + action,
                "redo" if action == "undo" else "undo",
                action == "restore",
            )
            columns = [key for key in FIELDS if key != "revision"]
            assignments = ",".join(f"{key}=?" for key in columns)
            statements.append(
                SQL(
                    f"update services set {assignments}, revision=revision+1, updated_at=CURRENT_TIMESTAMP where id=? and user_id=?",
                    (*(snapshot[key] for key in columns), service_id, owner),
                )
            )
            plan = db.fetch_one(
                "select pco_plan_id from service_pco_links where service_id=?",
                (service_id,),
            )
            statements.extend(
                _restore_children(
                    owner,
                    service_id,
                    row["id"],
                    skip_links=(plan["pco_plan_id"] if plan else None)
                    != snapshot["plan"],
                )
            )
            if action != "restore":
                statements.append(
                    SQL(
                        "delete from service_history where id=? and user_id=?",
                        (row["id"], owner),
                    )
                )
            message = {
                "undo": "Change undone.",
                "redo": "Change redone.",
                "restore": "Version restored.",
            }[action]
        else:
            return render_error("Unknown history action.", 400)
        run_guarded(db, statements, {service_id: revision}, owner)
        if (
            action in ("undo", "redo")
            and request.accept_mimetypes.best == "application/json"
        ):
            return history_response(db, owner, service_id, revision + 1)
        flash(message, "success")
        return redirect(url_for("main.service", service_id=service_id))

    @bp.post("/services/deleted/<int:entry>/restore")
    @login_required
    def recover_service(entry):
        db = get_database_gateway()
        owner = g.user["id"]
        row = db.fetch_one(
            """select service_id from service_history where user_id=? and id=? and kind='deleted'
            and created_at>datetime('now','-30 days')""",
            (owner, entry),
        )
        if not row:
            return render_error("Deleted service not found.", 404)
        service_id = row["service_id"]
        columns = ",".join(FIELDS)
        values = ",".join(f"json_extract(snapshot,'$.{key}')" for key in FIELDS)
        db.batch(
            [
                SQL(
                    f"insert into services(id,user_id,{columns}) select service_id,user_id,{values} from service_history where id=? and user_id=? and kind='deleted'",
                    (entry, owner),
                ),
                *_restore_children(owner, service_id, entry, skip_links=True),
                SQL(
                    "update services set revision=revision+1 where id=? and user_id=?",
                    (service_id, owner),
                ),
                SQL(
                    "delete from service_history where id=? and user_id=?",
                    (entry, owner),
                ),
            ]
        )
        flash(
            "Service restored. Sharing and Planning Center links remain disconnected.",
            "success",
        )
        return redirect(url_for("main.service", service_id=service_id))
