from fastapi import FastAPI

from app.services import greet

app = FastAPI()


def run() -> None:
    print(greet("world"))


@app.get("/")
def root() -> dict[str, str]:
    return {"message": greet("visitor")}
