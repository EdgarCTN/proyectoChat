from app.repositories.rate_limits import RateLimitRepository, Rule


class RateLimitExceededError(Exception):
    def __init__(self, retry_after: int) -> None:
        super().__init__(retry_after)
        self.retry_after = retry_after


class RateLimiter:
    def __init__(self, repository: RateLimitRepository) -> None:
        self.repository = repository

    def check(self, key: str, *rules: Rule) -> None:
        retry_after = self.repository.hit(key, list(rules))
        if retry_after is not None:
            raise RateLimitExceededError(retry_after)
