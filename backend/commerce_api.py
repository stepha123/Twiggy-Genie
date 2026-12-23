
from data_loader import restaurants, dishes


# 1. Search restaurants by city
def search_restaurants(city):
    results = []

    for restaurant in restaurants:
        if restaurant["city"].lower() == city.lower():
            results.append(restaurant)

    return results


# 2. Get restaurant details
def get_restaurant(restaurant_id):
    for restaurant in restaurants:
        if restaurant["id"] == restaurant_id:
            return restaurant

    return None


# 3. Get restaurant menu
def get_menu(restaurant_id):
    menu = []

    for dish in dishes:
        if dish["restaurant_id"] == restaurant_id:
            menu.append(dish)

    return menu


# 4. Search dishes
def search_dishes(keyword):
    results = []

    for dish in dishes:
        if keyword.lower() in dish["name"].lower():
            results.append(dish)

    return results


# 5. Check restaurant availability
def check_restaurant_availability(restaurant_id):
    restaurant = get_restaurant(restaurant_id)

    if restaurant is None:
        return "Restaurant not found"

    if restaurant["is_open"]:
        return "Restaurant is open"

    return "Restaurant is closed"


# 6. Display available functions
if __name__ == "__main__":

    print("\n--- Twiggy Genie Commerce API ---")

    print("\nRestaurants in Chennai:")
    for restaurant in search_restaurants("Chennai"):
        print(restaurant["id"], restaurant["name"])

    print("\nSearching for Dosa:")
    for dish in search_dishes("Dosa"):
        print(dish["id"], dish["name"], dish["price"])

    print("\nChecking restaurant availability:")
    print(check_restaurant_availability("R001"))
