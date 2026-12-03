from fastapi import FastAPI

app = FastAPI(title="TokenWise")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
