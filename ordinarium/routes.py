from flask import Blueprint

from .team_approval import register_approval
from .team_ministry import register_ministry
from .team_participants import register_participants
from .team_music import register_music
from .team_services import register_team_services
from .team_discussion import register_discussion
from .service_review import register_review
from .workspace import register_workspace
from .publication_routes import register_publication
from .link_management import register_links
from .esv_preview import register_esv
from .offline import register_offline
from .account_routes import register_account_routes
from .admin_routes import register_admin_routes
from .auth_session import register_user_context
from .house_use_routes import register_house_use_routes
from .integrations_routes import register_integration_routes
from .login_routes import register_login_routes
from .page_routes import register_page_routes
from .password_reset_routes import register_password_reset_routes
from .service_comparison import register_service_comparison
from .service_pco_routes import register_service_pco_routes
from .service_routes import register_service_routes
from .settings_routes import register_settings_routes
from .text_library import register_text_library
from .text_routes import register_text_routes
from .user_store import create_password_reset_token

bp = Blueprint("main", __name__)

register_user_context(bp)
register_workspace(bp)
register_esv(bp)
register_offline(bp)
register_review(bp)
register_publication(bp)
register_links(bp)
register_login_routes(bp)
register_password_reset_routes(bp)
register_account_routes(bp)
register_settings_routes(bp)
register_house_use_routes(bp)
register_admin_routes(bp)
register_service_routes(bp)
register_service_pco_routes(bp)
register_integration_routes(bp)
register_text_routes(bp)
register_page_routes(bp)
register_text_library(bp)
register_service_comparison(bp)


register_team_services(bp)

register_discussion(bp)
register_approval(bp)
register_ministry(bp)
register_participants(bp)
register_music(bp)

__all__ = ["bp", "create_password_reset_token"]
