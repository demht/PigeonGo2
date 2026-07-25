from .start import router as start_router
from .main import router as main_router
from .games import router as games_router
from .admin import router as admin_router

routers = [start_router, main_router, games_router, admin_router]

__all__ = ["routers"]
