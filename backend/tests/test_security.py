from app.core.security import create_refresh_token, hash_refresh_token


def test_refresh_tokens_are_hashed_and_unique():
    first = create_refresh_token()
    second = create_refresh_token()

    assert first != second
    assert len(first) >= 32
    assert len(hash_refresh_token(first)) == 64
    assert hash_refresh_token(first) != hash_refresh_token(second)
