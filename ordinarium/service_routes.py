from .order_1662 import register_order_routes
from .recurrence import register_recurrence
from .planning_calendar import register_planning_calendar
from .seasonal import register_seasonal
from .planning_routes import register_planning_routes
from .date_review import register_date_review
from .planning_time import register_schedule_context
from .service_history import register_history_routes
from .service_custom_routes import register_service_custom_routes
from .service_overview_routes import register_service_overview_routes
from .service_persist_routes import register_service_persist_routes
from .service_share_routes import register_service_share_routes
from .service_template_routes import register_service_template_routes


def register_service_routes(bp):
    register_order_routes(bp)
    register_recurrence(bp)
    register_planning_calendar(bp)
    register_seasonal(bp)
    register_date_review(bp)
    register_schedule_context(bp)
    register_planning_routes(bp)
    register_history_routes(bp)
    register_service_overview_routes(bp)
    register_service_template_routes(bp)
    register_service_share_routes(bp)
    register_service_custom_routes(bp)
    register_service_persist_routes(bp)
