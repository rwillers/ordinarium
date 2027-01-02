from .offices import OFFICES, ENABLED_OFFICES
from .db import get_database_gateway
from .service_defaults import DEFAULT_RITE


def load_rite_options():
    rows = get_database_gateway().fetch_all(
        "select distinct filter_content from texts where type=? and filter_type=? order by filter_content",
        ("ordinarium", "rite"),
    )
    options = [
        row["filter_content"]
        for row in rows
        if row["filter_content"] and row["filter_content"] not in OFFICES
    ]
    options.extend(ENABLED_OFFICES)
    if DEFAULT_RITE not in options:
        options.insert(0, DEFAULT_RITE)
    return options
