
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import router


app = FastAPI(
    title="NL2SQL API",
    description=(
        "Natural Language to SQL API powered by Gemini, "
        "SQLGlot, and PostgreSQL."
    ),
    version="1.0.0"
)


# Allow local React development servers.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)


app.include_router(router)


@app.get("/")
def root():
    return {
        "message": "Welcome to the NL2SQL API",
        "docs": "/docs",
        "health": "/health"
    }
