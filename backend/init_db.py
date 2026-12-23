from .database import engine, Base
from . import models


def initialize_database():
    Base.metadata.create_all(bind=engine)

    print("Twiggy Genie database created successfully!")
    print("Tables created:")

    for table in Base.metadata.sorted_tables:
        print("-", table.name)


if __name__ == "__main__":
    initialize_database()