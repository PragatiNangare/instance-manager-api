from fastapi import FastAPI

from app.routers import auth, instances

app = FastAPI(
    title="Instance Manager API",
    description="A small cloud-style REST API for managing virtual server instances.",
    version="1.0.0",
)

app.include_router(auth.router)
app.include_router(instances.router)


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}
