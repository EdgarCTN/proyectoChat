from datetime import timedelta

from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session

from app.models.rate_limit import RateLimitEvent

# Cada regla es (máximo de solicitudes, duración de la ventana en segundos)
Rule = tuple[int, int]


class RateLimitRepository:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def hit(self, key: str, rules: list[Rule]) -> int | None:
        """Anota la solicitud, o devuelve cuántos segundos esperar si ya no cabe."""
        with Session(self.engine) as session, session.begin():
            # El candado evita que dos solicitudes simultáneas pasen con el mismo cupo
            session.execute(select(func.pg_advisory_xact_lock(func.hashtext(key))))
            now = session.scalar(select(func.clock_timestamp()))
            longest = max(window for _, window in rules)
            session.execute(
                delete(RateLimitEvent).where(
                    RateLimitEvent.key == key,
                    RateLimitEvent.created_at <= now - timedelta(seconds=longest),
                )
            )
            wait = 0
            for limit, window in rules:
                count, oldest = session.execute(
                    select(func.count(), func.min(RateLimitEvent.created_at)).where(
                        RateLimitEvent.key == key,
                        RateLimitEvent.created_at > now - timedelta(seconds=window),
                    )
                ).one()
                if count >= limit:
                    remaining = (oldest + timedelta(seconds=window) - now).total_seconds()
                    wait = max(wait, int(remaining) + 1)
            if wait:
                return wait
            session.add(RateLimitEvent(key=key, created_at=now))
        return None
