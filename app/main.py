from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.routes import auth, config, friends, health, leaderboard, matches, rewards, users
from app.api import campaign
from app.config import get_settings
from app.db.base import metadata
from app.db.session import engine
from app.websocket.router import router as websocket_router

settings = get_settings()

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(config.router, prefix="/api/config", tags=["config"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(friends.router, prefix="/api/friends", tags=["friends"])
app.include_router(leaderboard.router, prefix="/api/leaderboard", tags=["leaderboard"])
app.include_router(matches.router, prefix="/api/matches", tags=["matches"])
app.include_router(rewards.router, prefix="/api/rewards", tags=["rewards"])
app.include_router(campaign.router)
app.include_router(websocket_router)


@app.on_event("startup")
async def create_dev_tables() -> None:
    async with engine.begin() as connection:
        if settings.environment == "development":
            await connection.execute(text("DROP TABLE IF EXISTS battle_pass_progress"))
            await connection.execute(text("DROP TABLE IF EXISTS battle_pass"))
        await connection.run_sync(metadata.create_all)
        if settings.sqlalchemy_database_url.startswith("sqlite"):
            columns = await connection.execute(text("PRAGMA table_info(rankings)"))
            existing = {row[1] for row in columns}
            if "xp" not in existing:
                await connection.execute(text("ALTER TABLE rankings ADD COLUMN xp INTEGER NOT NULL DEFAULT 0"))
            if "level" not in existing:
                await connection.execute(text("ALTER TABLE rankings ADD COLUMN level INTEGER NOT NULL DEFAULT 1"))
            if "tier_protection_matches" not in existing:
                await connection.execute(
                    text("ALTER TABLE rankings ADD COLUMN tier_protection_matches INTEGER NOT NULL DEFAULT 0")
                )
            user_columns = await connection.execute(text("PRAGMA table_info(users)"))
            existing_user_columns = {row[1] for row in user_columns}
            if "avatar_url" not in existing_user_columns:
                await connection.execute(text("ALTER TABLE users ADD COLUMN avatar_url VARCHAR"))
            if "needs_username_setup" not in existing_user_columns:
                await connection.execute(
                    text("ALTER TABLE users ADD COLUMN needs_username_setup BOOLEAN NOT NULL DEFAULT FALSE")
                )
        else:
            await connection.execute(text("ALTER TABLE rankings ADD COLUMN IF NOT EXISTS xp INTEGER NOT NULL DEFAULT 0"))
            await connection.execute(text("ALTER TABLE rankings ADD COLUMN IF NOT EXISTS level INTEGER NOT NULL DEFAULT 1"))
            await connection.execute(
                text("ALTER TABLE rankings ADD COLUMN IF NOT EXISTS tier_protection_matches INTEGER NOT NULL DEFAULT 0")
            )
            await connection.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar_url VARCHAR"))
            user_columns = await connection.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_name = 'users' AND column_name = 'needs_username_setup'"
                )
            )
            if not user_columns.first():
                await connection.execute(text("ALTER TABLE users ADD COLUMN needs_username_setup BOOLEAN NOT NULL DEFAULT FALSE"))
