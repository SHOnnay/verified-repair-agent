from app.services import greet


def test_greet() -> None:
    assert greet("A") == "Hello, A!"
