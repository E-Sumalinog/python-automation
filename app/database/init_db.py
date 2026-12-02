
from app.database.connection import Base, engine
from app.database.models import Incident


def initialize_database():

    Base.metadata.create_all(bind=engine)

    print("Database initialized successfully.")
    print(f"Database location: {engine.url.database}")


if __name__ == "__main__":
    initialize_database()
