import os
from sqlalchemy.orm import Session
from .database import SessionLocal
from .models import (
    User,
    Restaurant,
    Dish,
    Cart,
    CartItem,
    Order,
    OrderItem,
    OrderConfirmation
)
from datetime import datetime, timedelta
from uuid import uuid4
from math import radians, sin, cos, asin, sqrt, ceil

from mcp.server.fastmcp import FastMCP
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token

from jose import jwt, JWTError
from .auth import SECRET_KEY, ALGORITHM


# =====================================


def calculate_delivery_eta(
    customer_lat,
    customer_lng,
    restaurant_lat,
    restaurant_lng,
    prep_minutes
):
    """Estimate delivery time using Haversine distance."""

    if any(value is None for value in (
        customer_lat, customer_lng,
        restaurant_lat, restaurant_lng
    )):
        return None

    earth_radius_km = 6371.0

    lat1 = radians(customer_lat)
    lat2 = radians(restaurant_lat)
    delta_lat = radians(restaurant_lat - customer_lat)
    delta_lng = radians(restaurant_lng - customer_lng)

    haversine = (
        sin(delta_lat / 2) ** 2
        + cos(lat1) * cos(lat2) * sin(delta_lng / 2) ** 2
    )

    distance_km = 2 * earth_radius_km * asin(sqrt(haversine))
    road_distance_km = distance_km * 1.3
    travel_minutes = ceil((road_distance_km / 20.0) * 60)

    preparation_minutes = max(0, prep_minutes or 0)
    total_minutes = preparation_minutes + travel_minutes

    return {
        "distance_km": round(distance_km, 2),
        "estimated_road_distance_km": round(road_distance_km, 2),
        "preparation_minutes": preparation_minutes,
        "travel_minutes": travel_minutes,
        "total_eta_minutes": total_minutes,
        "method": "Estimated using 1.3 road-distance factor and 20 km/h average speed"
    }


# ALLERGEN NORMALIZATION
# =====================================

def normalize_allergen(allergen: str) -> str:
    """
    Normalize allergen names so common variations
    are treated as the same allergen.
    """

    value = str(allergen).strip().lower().replace("-", "_")

    aliases = {
        "peanuts": "peanut",
        "peanut": "peanut",
        "tree nuts": "tree_nut",
        "tree nut": "tree_nut",
        "tree_nuts": "tree_nut",
        "tree_nut": "tree_nut"
    }

    return aliases.get(value, value)


def get_normalized_allergens(allergens) -> set:
    """Return a normalized set of allergen names."""

    return {
        normalize_allergen(allergen)
        for allergen in (allergens or [])
    }


# =====================================
# JWT TOKEN VERIFICATION
# =====================================

class TwiggyTokenVerifier(TokenVerifier):

    async def verify_token(self, token: str) -> AccessToken | None:

        try:
            payload = jwt.decode(
                token,
                SECRET_KEY,
                algorithms=[ALGORITHM]
            )

            user_id = payload.get("sub")

            if not user_id:
                return None

            return AccessToken(
                token=token,
                client_id=str(user_id),
                scopes=[],
                expires_at=None
            )

        except (JWTError, ValueError, TypeError):
            return None

# =====================================
# MCP SERVER
# =====================================

MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("PORT", "8001"))

AUTH_ISSUER_URL = os.getenv(
    "JWT_ISSUER",
    "http://127.0.0.1:8000"
)

MCP_PUBLIC_URL = os.getenv(
    "MCP_PUBLIC_URL",
    f"http://127.0.0.1:{MCP_PORT}/mcp"
)

mcp = FastMCP(
    "Twiggy Genie MCP Server",
    host=MCP_HOST,
    port=MCP_PORT,
    token_verifier=TwiggyTokenVerifier(),
    auth=AuthSettings(
        issuer_url=AUTH_ISSUER_URL,
        resource_server_url=MCP_PUBLIC_URL,
        required_scopes=[],
        validate_token_resource=False
    )
)

# =====================================
# TOOL 1: SERVER STATUS
# =====================================

@mcp.tool()
def server_status() -> dict:
    """Check whether Twiggy Genie MCP server is running."""

    return {
        "server": "Twiggy Genie",
        "status": "Running"
    }


# =====================================
# TOOL 2: AUTHENTICATED USER
# =====================================

@mcp.tool()
def check_authenticated_user() -> dict:
    """Check the authenticated Twiggy user."""

    access_token = get_access_token()

    if access_token is None:
        return {
            "success": False,
            "message": "Authentication required"
        }

    return {
        "success": True,
        "user_id": access_token.client_id
    }


# =====================================
# TOOL 3: SEARCH RESTAURANTS
# =====================================

@mcp.tool()
def search_restaurants(
    city: str = "",
    cuisine: str = "",
    min_rating: float = 0,
    veg_only: bool = False,
    vegetarian_options: bool = False
) -> list[dict]:
    """
    Search restaurants using the authenticated user's saved city
    when no city is explicitly provided.

    veg_only=True:
        Only restaurants with entirely vegetarian menus.

    vegetarian_options=True:
        Restaurants that offer at least one vegetarian dish.
    """

    access_token = get_access_token()

    if access_token is None:
        return []

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == int(access_token.client_id)
        ).first()

        if not user:
            return []

        search_city = (
            city.strip()
            if city and city.strip()
            else user.city
        )

        query = db.query(Restaurant).filter(
            Restaurant.city.ilike(f"%{search_city}%"),
            Restaurant.is_open == True
        )

        if cuisine:
            query = query.filter(
                Restaurant.cuisine.ilike(f"%{cuisine}%")
            )

        if min_rating > 0:
            query = query.filter(
                Restaurant.rating >= min_rating
            )

        restaurants = query.all()
        results = []

        for restaurant in restaurants:

            if veg_only:

                restricted_dishes = db.query(Dish).filter(
                    Dish.restaurant_id == restaurant.id,
                    Dish.veg_type.in_(["nonveg", "egg"])
                ).first()

                if restricted_dishes:
                    continue

            if vegetarian_options:

                veg_dish = db.query(Dish).filter(
                    Dish.restaurant_id == restaurant.id,
                    Dish.veg_type == "veg"
                ).first()

                if not veg_dish:
                    continue

            results.append({
                "restaurant_id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "rating": restaurant.rating,
                "is_open": restaurant.is_open
            })

        return results

    finally:
        db.close()


# =====================================
# TOOL 4: GET RESTAURANT MENU
# =====================================

@mcp.tool()
def get_menu(restaurant_id: str) -> dict:
    """Get restaurant details and its complete menu."""

    db = SessionLocal()

    try:
        restaurant = db.query(Restaurant).filter(
            Restaurant.id == restaurant_id
        ).first()

        if not restaurant:
            return {
                "success": False,
                "message": "Restaurant not found"
            }

        dishes = db.query(Dish).filter(
            Dish.restaurant_id == restaurant_id
        ).all()

        menu = []

        for dish in dishes:
            menu.append({
                "dish_id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating
            })

        return {
            "success": True,
            "restaurant": restaurant.name,
            "total_dishes": len(menu),
            "menu": menu
        }

    finally:
        db.close()


# =====================================
# TOOL 5: ADD TO CART
# =====================================

@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    """Add a dish to the authenticated user's cart."""

    access_token = get_access_token()

    if access_token is None:
        return {
            "success": False,
            "message": "Authentication required"
        }

    if quantity < 1 or quantity > 20:
        return {
            "success": False,
            "message": "Quantity must be between 1 and 20"
        }

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == int(access_token.client_id)
        ).first()

        if not user:
            return {
                "success": False,
                "message": "User not found"
            }

        dish = db.query(Dish).filter(
            Dish.id == dish_id
        ).first()

        if not dish:
            return {
                "success": False,
                "message": "Dish not found"
            }

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if not restaurant or not restaurant.is_open:
            return {
                "success": False,
                "message": "Restaurant is closed or unavailable"
            }

        # Dietary restriction checks
        diet = (user.diet or "veg").lower()
        veg_type = (dish.veg_type or "").lower()

        if diet == "veg" and veg_type not in ["veg", "vegetarian"]:
            return {
                "success": False,
                "message": "This dish violates your vegetarian preference"
            }

        if diet == "jain" and not dish.jain_friendly:
            return {
                "success": False,
                "message": "This dish is not Jain-friendly"
            }

        # Normalized allergen checks
        user_allergens = get_normalized_allergens(user.allergens)
        dish_allergens = get_normalized_allergens(dish.allergens)

        matched_allergens = user_allergens.intersection(dish_allergens)

        if matched_allergens:
            return {
                "success": False,
                "message": "Dish contains your restricted allergen(s)",
                "matched_allergens": sorted(matched_allergens)
            }

        # Get or create active cart
        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "ACTIVE"
        ).first()

        if not cart:
            cart = Cart(user_id=user.id, status="ACTIVE")
            db.add(cart)
            db.flush()

        # Check whether dish already exists
        cart_item = db.query(CartItem).filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish.id
        ).first()

        if cart_item:
            new_quantity = cart_item.quantity + quantity

            if new_quantity > 20:
                return {
                    "success": False,
                    "message": "Maximum quantity per dish is 20"
                }

            cart_item.quantity = new_quantity

        else:
            cart_item = CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity
            )
            db.add(cart_item)

        db.commit()

        return {
            "success": True,
            "message": "Dish added to cart successfully",
            "cart_id": cart.id,
            "dish": dish.name,
            "quantity": cart_item.quantity,
            "unit_price": dish.price,
            "subtotal": round(dish.price * cart_item.quantity, 2)
        }

    except (ValueError, TypeError):
        db.rollback()
        return {
            "success": False,
            "message": "Invalid authenticated user"
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# =====================================
# TOOL 6: VIEW CART
# =====================================

@mcp.tool()
def view_cart() -> dict:
    """View the authenticated user's active shopping cart."""

    access_token = get_access_token()

    if access_token is None:
        return {
            "success": False,
            "message": "Authentication required"
        }

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == int(access_token.client_id)
        ).first()

        if not user:
            return {
                "success": False,
                "message": "User not found"
            }

        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "ACTIVE"
        ).first()

        if not cart:
            return {
                "success": True,
                "message": "Your cart is empty",
                "items": [],
                "total_amount": 0
            }

        items = []
        total_amount = 0

        for cart_item in cart.items:

            dish = db.query(Dish).filter(
                Dish.id == cart_item.dish_id
            ).first()

            if not dish:
                continue

            restaurant = db.query(Restaurant).filter(
                Restaurant.id == dish.restaurant_id
            ).first()

            subtotal = dish.price * cart_item.quantity
            total_amount += subtotal

            items.append({
                "dish_id": dish.id,
                "dish_name": dish.name,
                "restaurant": restaurant.name if restaurant else None,
                "quantity": cart_item.quantity,
                "unit_price": dish.price,
                "subtotal": round(subtotal, 2)
            })

        return {
            "success": True,
            "cart_id": cart.id,
            "items": items,
            "total_items": sum(item["quantity"] for item in items),
            "total_amount": round(total_amount, 2)
        }

    except (ValueError, TypeError):
        return {
            "success": False,
            "message": "Invalid authenticated user"
        }

    finally:
        db.close()


# =====================================
# TOOL 7: PREVIEW ORDER
# =====================================

@mcp.tool()
def preview_order(budget_confirmed: bool = False) -> dict:
    """
    Preview the cart and create a temporary confirmation ID.
    """

    access_token = get_access_token()

    if access_token is None:
        return {"error": "Authentication required"}

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == int(access_token.client_id)
        ).first()

        if not user:
            return {"error": "User not found"}

        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "ACTIVE"
        ).first()

        if not cart or not cart.items:
            return {"error": "Your cart is empty"}

        total_amount = 0
        cart_snapshot = []
        items = []
        restaurant_etas = {}

        for cart_item in cart.items:

            dish = db.query(Dish).filter(
                Dish.id == cart_item.dish_id
            ).first()

            if not dish:
                return {
                    "error": f"Dish {cart_item.dish_id} not found"
                }

            restaurant = db.query(Restaurant).filter(
                Restaurant.id == dish.restaurant_id
            ).first()

            if not restaurant or not restaurant.is_open:
                return {
                    "error": f"Restaurant for {dish.name} is closed"
                }

            eta = calculate_delivery_eta(
                user.latitude,
                user.longitude,
                restaurant.lat,
                restaurant.lng,
                dish.prep_minutes
            )

            if eta is not None:
                restaurant_id = restaurant.id

                if (
                    restaurant_id not in restaurant_etas
                    or eta["total_eta_minutes"]
                    > restaurant_etas[restaurant_id]["total_eta_minutes"]
                ):
                    restaurant_etas[restaurant_id] = {
                        **eta,
                        "restaurant_id": restaurant.id,
                        "restaurant_name": restaurant.name
                    }

            # Dietary validation
            diet = (user.diet or "veg").lower()
            veg_type = (dish.veg_type or "").lower()

            if diet in ["veg", "vegetarian"]:
                if veg_type not in ["veg", "vegetarian"]:
                    return {
                        "error": f"{dish.name} violates your vegetarian preference"
                    }

            if diet == "jain" and not dish.jain_friendly:
                return {
                    "error": f"{dish.name} is not Jain-friendly"
                }

            # Normalized allergen validation
            user_allergens = get_normalized_allergens(user.allergens)
            dish_allergens = get_normalized_allergens(dish.allergens)

            conflicts = user_allergens.intersection(dish_allergens)

            if conflicts:
                return {
                    "success": False,
                    "error": f"{dish.name} contains your allergen: {', '.join(sorted(conflicts))}",
                    "matched_allergens": sorted(conflicts)
                }

            subtotal = dish.price * cart_item.quantity
            total_amount += subtotal

            cart_snapshot.append({
                "dish_id": dish.id,
                "quantity": cart_item.quantity,
                "price": dish.price
            })

            items.append({
                "dish": dish.name,
                "restaurant": restaurant.name,
                "quantity": cart_item.quantity,
                "unit_price": dish.price,
                "subtotal": subtotal,
                "estimated_eta_minutes": (
                    eta["total_eta_minutes"] if eta else None
                )
            })

        overall_eta = (
            max(
                restaurant_etas.values(),
                key=lambda value: value["total_eta_minutes"]
            )
            if restaurant_etas else None
        )

        # Budget confirmation
        if total_amount > 2000 and not budget_confirmed:
            return {
                "requires_budget_confirmation": True,
                "message": "Your order exceeds ₹2,000. Do you want to continue?",
                "total_amount": round(total_amount, 2),
                "items": items,
                "delivery_eta": overall_eta,
                "restaurant_eta_breakdown": list(restaurant_etas.values()),
                "eta_available": overall_eta is not None
            }

        confirmation_id = str(uuid4())
        expires_at = datetime.utcnow() + timedelta(minutes=5)

        confirmation = OrderConfirmation(
            confirmation_id=confirmation_id,
            user_id=user.id,
            total_amount=total_amount,
            cart_snapshot=cart_snapshot,
            expires_at=expires_at,
            is_used=False
        )

        db.add(confirmation)
        db.commit()

        return {
            "success": True,
            "confirmation_id": confirmation_id,
            "expires_at": expires_at.isoformat(),
            "total_amount": round(total_amount, 2),
            "items": items,
            "delivery_eta": overall_eta,
            "restaurant_eta_breakdown": list(restaurant_etas.values()),
            "eta_available": overall_eta is not None,
            "message": "Order preview created. Confirm before placing your order."
        }

    finally:
        db.close()


# =====================================
# TOOL 8: PLACE ORDER
# =====================================

@mcp.tool()
def place_order(
    confirmation_id: str,
    budget_confirmed: bool = False
) -> dict:
    """Place an order using a valid preview confirmation ID."""

    access_token = get_access_token()

    if access_token is None:
        return {
            "success": False,
            "message": "Authentication required"
        }

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == int(access_token.client_id)
        ).first()

        if not user:
            return {
                "success": False,
                "message": "User not found"
            }

        confirmation = db.query(OrderConfirmation).filter(
            OrderConfirmation.confirmation_id == confirmation_id,
            OrderConfirmation.user_id == user.id
        ).first()

        if not confirmation:
            return {
                "success": False,
                "message": "Invalid confirmation ID"
            }

        if confirmation.is_used:
            return {
                "success": False,
                "message": "Confirmation already used"
            }

        if confirmation.expires_at < datetime.utcnow():
            return {
                "success": False,
                "message": "Confirmation expired. Preview your order again."
            }

        if confirmation.total_amount > 2000 and not budget_confirmed:
            return {
                "success": False,
                "requires_budget_confirmation": True,
                "message": "Please confirm the order exceeds ₹2,000."
            }

        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "ACTIVE"
        ).first()

        if not cart or not cart.items:
            return {
                "success": False,
                "message": "Your cart is empty"
            }

        total_amount = 0
        validated_items = []

        for item in cart.items:

            dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            if not dish:
                return {
                    "success": False,
                    "message": "Dish not found"
                }

            restaurant = db.query(Restaurant).filter(
                Restaurant.id == dish.restaurant_id
            ).first()

            if not restaurant or not restaurant.is_open:
                return {
                    "success": False,
                    "message": f"{dish.name}'s restaurant is closed"
                }

            # Dietary validation
            diet = (user.diet or "veg").lower()
            veg_type = (dish.veg_type or "").lower()

            if diet in ["veg", "vegetarian"] and veg_type not in [
                "veg", "vegetarian"
            ]:
                return {
                    "success": False,
                    "message": f"{dish.name} violates your diet preference"
                }

            if diet == "jain" and not dish.jain_friendly:
                return {
                    "success": False,
                    "message": f"{dish.name} is not Jain-friendly"
                }

            # Normalized allergen validation
            user_allergens = get_normalized_allergens(user.allergens)
            dish_allergens = get_normalized_allergens(dish.allergens)

            conflicts = user_allergens.intersection(dish_allergens)

            if conflicts:
                return {
                    "success": False,
                    "message": f"{dish.name} contains a restricted allergen: {', '.join(sorted(conflicts))}",
                    "matched_allergens": sorted(conflicts)
                }

            total_amount += dish.price * item.quantity

            validated_items.append({
                "dish_id": dish.id,
                "quantity": item.quantity,
                "price": dish.price
            })

        # Compare current cart with the approved preview
        current_snapshot = sorted(
            validated_items,
            key=lambda x: x["dish_id"]
        )

        preview_snapshot = sorted(
            confirmation.cart_snapshot or [],
            key=lambda x: x["dish_id"]
        )

        if current_snapshot != preview_snapshot:
            return {
                "success": False,
                "message": "Cart changed. Preview your order again."
            }

        if abs(total_amount - confirmation.total_amount) > 0.01:
            return {
                "success": False,
                "message": "Order total changed. Preview again."
            }

        order = Order(
            user_id=user.id,
            status="PLACED",
            total_amount=round(total_amount, 2)
        )

        db.add(order)
        db.flush()

        for item in validated_items:
            db.add(OrderItem(
                order_id=order.id,
                dish_id=item["dish_id"],
                quantity=item["quantity"],
                price=item["price"]
            ))

        confirmation.is_used = True
        cart.status = "ORDERED"

        db.commit()
        db.refresh(order)

        return {
            "success": True,
            "message": "Order placed successfully!",
            "order_id": order.id,
            "status": order.status,
            "total_amount": order.total_amount
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# =====================================
# TOOL 9: TRACK ORDER
# =====================================

@mcp.tool()
def track_order(order_id: int | None = None) -> dict:
    """Track a specific order by ID, or the latest order if no ID is provided."""

    access_token = get_access_token()

    if access_token is None:
        return {
            "success": False,
            "message": "Authentication required"
        }

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == int(access_token.client_id)
        ).first()

        if not user:
            return {
                "success": False,
                "message": "User not found"
            }

        query = db.query(Order).filter(
            Order.user_id == user.id
        )

        if order_id is not None:
            order = query.filter(
                Order.id == order_id
            ).first()
        else:
            order = query.order_by(
                Order.created_at.desc(),
                Order.id.desc()
            ).first()

        if not order:
            return {
                "success": False,
                "message": "No matching order found"
            }

        items = []

        for item in order.items:

            dish = db.query(Dish).filter(
                Dish.id == item.dish_id
            ).first()

            items.append({
                "dish_name": dish.name if dish else "Unknown dish",
                "quantity": item.quantity,
                "unit_price": item.price,
                "subtotal": round(item.quantity * item.price, 2)
            })

        return {
            "success": True,
            "order_id": order.id,
            "status": order.status,
            "total_amount": order.total_amount,
            "created_at": order.created_at.isoformat(),
            "items": items
        }

    finally:
        db.close()


# =====================================
# TOOL 10: CANCEL ORDER
# =====================================

@mcp.tool()
def cancel_order(order_id: int) -> dict:
    """Cancel an order belonging to the authenticated user."""

    access_token = get_access_token()

    if access_token is None:
        return {
            "success": False,
            "message": "Authentication required"
        }

    db = SessionLocal()

    try:
        user = db.query(User).filter(
            User.id == int(access_token.client_id)
        ).first()

        if not user:
            return {
                "success": False,
                "message": "User not found"
            }

        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user.id
        ).first()

        if not order:
            return {
                "success": False,
                "message": "Order not found"
            }

        if order.status in ["DELIVERED", "CANCELLED"]:
            return {
                "success": False,
                "message": f"Cannot cancel an order with status {order.status}"
            }

        order.status = "CANCELLED"
        db.commit()

        return {
            "success": True,
            "message": "Order cancelled successfully",
            "order_id": order.id,
            "status": order.status
        }

    finally:
        db.close()


# =====================================
# START MCP SERVER
# =====================================

if __name__ == "__main__":
    mcp.run(transport="streamable-http")
