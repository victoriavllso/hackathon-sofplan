from fastapi import FastAPI

app = FastAPI(title="Monitor de Repasses")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
