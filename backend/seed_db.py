
from .database import SessionLocal
from .models import Restaurant, Dish
from .data_loader import restaurants, dishes


def seed_database():
    db = SessionLocal()

    try:
        # Insert restaurants
        for item in restaurants:
            restaurant = Restaurant(
                id=item["id"],
                name=item["name"],
                city=item["city"],
                cuisine=item.get("cuisine"),
                description=item.get("description"),
                lat=item.get("lat"),
                lng=item.get("lng"),
                rating=item.get("rating"),
                open_hours=item.get("open_hours"),
                is_open=item.get("is_open", True),
                price_band=item.get("price_band")
            )

            db.merge(restaurant)

        db.commit()
        print("Restaurants loaded successfully!")

        # Insert dishes
        for item in dishes:
            dish = Dish(
                id=item["id"],
                restaurant_id=item["restaurant_id"],
                name=item["name"],
                veg_type=item.get("veg_type"),
                jain_friendly=item.get("jain_friendly", False),
                spice_level=item.get("spice_level"),
                allergens=item.get("allergens", []),
                price=item["price"],
                prep_minutes=item.get("prep_minutes"),
                rating=item.get("rating")
            )

            db.merge(dish)

        db.commit()
        print("Dishes loaded successfully!")

        print("Total restaurants:", db.query(Restaurant).count())
        print("Total dishes:", db.query(Dish).count())

    except Exception as error:
        db.rollback()
        print("Database seeding failed:", error)

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
