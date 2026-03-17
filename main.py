from fastapi import FastAPI
import routes.root as root_route
import routes.bot as bot_route
from fastapi.middleware.cors import CORSMiddleware
import routes.auth as auth_routes
from database import init_db

init_db()


app = FastAPI(
    swagger_ui_parameters={"syntaxHighlight": True},
    openapi_version="3.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],  # allow all HTTP methods
    allow_headers=["*"],  # allow all headers
)

app.include_router(
    root_route.router,
    prefix="/api",
    tags=["root", "health check"]
)

app.include_router(
    bot_route.router,
    prefix="/api",
    tags=["bot response"]
)

app.include_router(
    auth_routes.router,
    prefix="/api/auth",
    tags=["authentication"]
)
