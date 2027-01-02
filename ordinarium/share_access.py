"""One authorization gate for every live or fixed URL."""

import time

from flask import request, session, redirect, render_template, url_for

from .db import get_database_gateway
from .password_security import verify_password


def active_share(share_uuid):
    return get_database_gateway().fetch_one(
        """select l.*,s.user_id,s.updated_at from
        (select id,service_id,edition_id,generation,password_hash,advancing_audience from service_links
         where share_uuid=? and revoked_at is null and (expires_at is null or expires_at>CURRENT_TIMESTAMP)
         union all select null,service_id,null,0,null,null from service_shares where share_uuid=?) l
         join services s on s.id=l.service_id
         where not exists(select 1 from workspace_resources w where w.resource_id=s.user_id)
         or exists(select 1 from service_approvals a where a.service_id=l.service_id
             and a.edition_id=l.edition_id and a.approved_at is not null)""",
        (share_uuid, share_uuid),
    )


def challenge(row, share_uuid):
    if not row["password_hash"]:
        return None
    now = int(time.time())
    grants = {
        link: grant
        for link, grant in session.get("unlocked_links", {}).items()
        if grant[1] > now
    }
    key = row["id"]
    generation = row["generation"]
    if grants.get(key, [None])[0] == generation:
        return None
    error = None
    status = 200
    if request.method == "POST":
        db = get_database_gateway()
        # Reserve before Argon2, including when the Worker disables Flask-Limiter.
        permit = db.execute(
            """update service_links set
            attempts=case when attempt_window<=unixepoch() then 1 else attempts+1 end,
            attempt_window=case when attempt_window<=unixepoch() then unixepoch()+60 else attempt_window end
            where id=? and generation=? and revoked_at is null
            and (attempt_window<=unixepoch() or attempts<10)""",
            (key, generation),
        )
        password = request.form.get("password", "")
        if not permit.changes:
            error = "Too many attempts. Wait one minute before trying again."
            status = 429
        elif (
            0 < len(password) <= 128
            and verify_password(row["password_hash"], password).valid
        ):
            db.execute(
                """update service_links set attempts=max(0,attempts-1)
                where id=? and generation=? and attempt_window>unixepoch()""",
                (key, generation),
            )
            # Keep the signed session bounded and never put the password into it.
            grants[key] = [generation, now + 1800]
            session["unlocked_links"] = dict(
                sorted(grants.items(), key=lambda entry: entry[1][1])[-8:]
            )
            return redirect(url_for("main.shared_text", share_uuid=share_uuid), 303)
        else:
            error = "That password didn’t match. Try again or ask the person who shared the link."
            status = 403
    return render_template("unlock_service.html", error=error), status
