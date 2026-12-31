from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.models import Customer
from app.services.demo_data import build_demo_data


def main() -> None:
    with Session(get_engine()) as session, session.begin():
        # Repetir el comando no debe duplicar datos
        if session.scalar(select(func.count()).select_from(Customer)):
            print("Ya había datos, no se cargó nada")
            return
        for group in build_demo_data():
            session.add_all(group)
            session.flush()
    print("Datos de demostración cargados")


if __name__ == "__main__":
    main()
