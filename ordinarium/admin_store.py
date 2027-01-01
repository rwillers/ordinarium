from .db import get_database_gateway
from .infrastructure import DatabaseStatement as SQL


def list_active_users():
    return get_database_gateway().fetch_all(
        """
        select id, first_name, last_name, email, feature_flags,
               created_at, last_accessed_at
        from users
        where deleted_at is null
        order by id asc
        """
    )


def count_user_services(user_id):
    row = get_database_gateway().fetch_one(
        "select count(*) as total from services where user_id=?",
        (user_id,),
    )
    return row["total"] if row else 0


def update_user_administration(user_id, first_name, last_name, email, feature_flags):
    get_database_gateway().execute(
        """
        update users
        set first_name=?, last_name=?, email=?, feature_flags=?
        where id=?
        """,
        (first_name, last_name, email, feature_flags, user_id),
    )


def soft_delete_user(user_id, deleted_at):
    return soft_delete_users([user_id], deleted_at)


def soft_delete_users(user_ids, deleted_at):
    if not user_ids:
        return 0
    placeholders = ",".join(["?"] * len(user_ids))
    # Guard the write itself in case ownership changed since the list was rendered.
    result = get_database_gateway().batch(
        [
            SQL(
                f"""update users set deleted_at=? where id in ({placeholders})
        and deleted_at is null and not exists
        (select 1 from parishes where owner_id=users.id)""",
                (deleted_at, *user_ids),
            ),
            # A pending transfer to a deleted member must not block a new offer.
            SQL(
                f"""delete from workspace_members where user_id in
        (select id from users where id in ({placeholders}) and deleted_at is not null)""",
                tuple(user_ids),
            ),
        ]
    )
    return result[0].metadata.changes
