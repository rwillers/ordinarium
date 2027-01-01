import uuid

from .db import get_database_gateway


def get_or_create_service_share(service_id, user_id):
    gateway = get_database_gateway()
    owner = gateway.fetch_one(
        "select user_id from services where id=? limit 1",
        (service_id,),
    )
    if not owner or owner["user_id"] != user_id:
        return None

    def current():
        return gateway.fetch_one(
            """select share_uuid,coalesce(expires_at<=CURRENT_TIMESTAMP,0) as expired from service_links where service_id=?
            and default_live=1 and revoked_at is null union all
            select share_uuid,0 from service_shares where service_id=? limit 1""",
            (service_id, service_id),
        )

    def describe(existing):
        if existing["expired"]:
            return {"expired": True}
        return {"share_uuid": existing["share_uuid"], "created": False}

    existing = current()
    if existing:
        return describe(existing)

    share_id = gateway.allocate_id("service_shares")
    share_uuid = str(uuid.uuid4())
    created = gateway.execute(
        """insert into service_shares(id,service_id,share_uuid)
        select ?,s.id,? from services s where s.id=? and s.user_id=?
        and not exists(select 1 from service_links where service_id=s.id
          and default_live=1 and revoked_at is null)
        on conflict(service_id) do nothing""",
        (share_id, share_uuid, service_id, user_id),
    )
    if created.changes:
        return {"share_uuid": share_uuid, "created": True}
    existing = current()
    return describe(existing) if existing else None


def get_service_id_by_share_uuid(share_uuid):
    if not share_uuid:
        return None
    row = get_database_gateway().fetch_one(
        "select service_id from service_shares where share_uuid=? limit 1",
        (share_uuid,),
    )
    return row["service_id"] if row else None
