import os
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from datetime import datetime, timedelta
from math import radians, sin, cos, asin, sqrt, ceil
from uuid import uuid4
from fastapi.middleware.cors import CORSMiddleware

from .database import get_db
from .models import (
    User, Restaurant, Dish, Cart, CartItem,
    Order, OrderItem, OrderConfirmation
)
from .auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    oauth2_scheme,
)

from agent.web_chat import chat_with_genie


def calculate_delivery_eta(customer_lat, customer_lng, restaurant_lat,
                           restaurant_lng, prep_minutes):
    """Estimate delivery time using Haversine distance and travel assumptions."""
    if any(value is None for value in (
        customer_lat, customer_lng, restaurant_lat, restaurant_lng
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


# =====================================
# FASTAPI APPLICATION
# =====================================

app = FastAPI(
    title="Twiggy Genie Commerce API",
    description="Backend API for the Twiggy Genie food ordering application",
    version="1.0.0"
)
frontend_url = os.getenv("FRONTEND_URL", "")

allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

if frontend_url:
    allowed_origins.append(frontend_url.rstrip("/"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =====================================
# REQUEST MODELS
# =====================================

class SignupRequest(BaseModel):
    email: str
    password: str
    city: str
    diet: str = "veg"
    allergens: list[str] = Field(default_factory=list)
    address: str | None = None
    budget: float = 500
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

class EvalTokenRequest(BaseModel):
    diet: str
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: float = 500
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class UpdateCartRequest(BaseModel):
    quantity: int = Field(ge=1, le=20)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    budget_confirmed: bool = False
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    chat_id: str = Field(min_length=1, max_length=100)

# =====================================
# EVALUATION TOKEN ENDPOINT
# =====================================

@app.post("/api/eval/token")
def create_eval_token(
    data: EvalTokenRequest,
    db: Session = Depends(get_db)
):
    allowed_diets = ["veg", "jain", "eggetarian", "nonveg"]

    if data.diet not in allowed_diets:
        raise HTTPException(
            status_code=400,
            detail="Invalid diet preference"
        )

    if data.budget <= 0:
        raise HTTPException(
            status_code=400,
            detail="Budget must be greater than zero"
        )

    if not data.city.strip():
        raise HTTPException(
            status_code=400,
            detail="City is required"
        )

    new_user = User(
        email=None,
        password_hash=None,
        city=data.city.strip(),
        diet=data.diet,
        allergens=data.allergens,
        budget=data.budget,
        address=None,
        latitude=data.latitude,
        longitude=data.longitude
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    token = create_access_token({
        "sub": str(new_user.id)
    })

    return {
        "token": token
    }
# =====================================
# 1. USER SIGNUP
# =====================================

@app.post("/signup")
def signup(data: SignupRequest, db: Session = Depends(get_db)):

    existing_user = db.query(User).filter(
        User.email == data.email
    ).first()

    if existing_user:
        raise HTTPException(400, "Email already registered")

    if data.diet not in ["veg", "nonveg", "jain", "eggetarian"]:
        raise HTTPException(400, "Invalid diet preference")

    if data.budget <= 0:
        raise HTTPException(400, "Budget must be greater than zero")

    if len(data.password) < 8:
        raise HTTPException(
            400, "Password must contain at least 8 characters"
        )

    new_user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        city=data.city,
        diet=data.diet,
        allergens=data.allergens,
        address=data.address,
        budget=data.budget,
        latitude=data.latitude,
        longitude=data.longitude
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "message": "Registration successful",
        "user_id": new_user.id,
        "email": new_user.email
    }


# =====================================
# 2. USER LOGIN
# =====================================

@app.post("/login")
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):

    user = db.query(User).filter(
        User.email == form_data.username
    ).first()

    if not user or not verify_password(
        form_data.password,
        user.password_hash
    ):
        raise HTTPException(401, "Incorrect email or password")

    token = create_access_token(
        data={"sub": str(user.id)}
    )

    return {
        "message": "Login successful",
        "access_token": token,
        "token_type": "bearer"
    }


# =====================================
# 3. GET LOGGED-IN USER PROFILE
# =====================================

@app.get("/me")
def get_profile(
    current_user: User = Depends(get_current_user)
):

    return {
        "user_id": current_user.id,
        "email": current_user.email,
        "city": current_user.city,
        "diet": current_user.diet,
        "allergens": current_user.allergens,
        "budget": current_user.budget,
        "address": current_user.address
    }


# =====================================
# 4. HOME ENDPOINT
# =====================================

@app.get("/")
def home():

    return {
        "message": "Welcome to Twiggy Genie Commerce API!",
        "status": "Running"
    }


# =====================================
# 5. SEARCH RESTAURANTS WITH FILTERS
# =====================================

@app.get("/restaurants")
def get_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    max_price_band: int | None = None,
    db: Session = Depends(get_db)
):

    query = db.query(Restaurant)

    if city:
        query = query.filter(
            Restaurant.city.ilike(f"%{city}%")
        )

    if cuisine:
        query = query.filter(
            Restaurant.cuisine.ilike(f"%{cuisine}%")
        )

    if min_rating is not None:
        query = query.filter(
            Restaurant.rating >= min_rating
        )

    if max_price_band is not None:
        query = query.filter(
            Restaurant.price_band == str(max_price_band)
        )

    return query.all()


# =====================================
# 6. GET RESTAURANT BY ID
# =====================================

@app.get("/restaurants/{restaurant_id}")
def get_restaurant(
    restaurant_id: str,
    db: Session = Depends(get_db)
):

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(404, "Restaurant not found")

    return restaurant


# =====================================
# 7. GET RESTAURANT MENU
# =====================================

@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    db: Session = Depends(get_db)
):

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(404, "Restaurant not found")

    menu = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    ).all()

    return {
        "restaurant": restaurant.name,
        "total_dishes": len(menu),
        "menu": menu
    }


# =====================================
# 8. SEARCH DISHES
# =====================================

@app.get("/dishes/search")
def search_dishes(
    keyword: str,
    db: Session = Depends(get_db)
):

    results = db.query(Dish).filter(
        Dish.name.ilike(f"%{keyword}%")
    ).all()

    return {
        "keyword": keyword,
        "total_results": len(results),
        "dishes": results
    }


# =====================================
# 9. GET OR CREATE ACTIVE CART
# =====================================

def get_or_create_cart(user_id: int, db: Session):

    cart = db.query(Cart).filter(
        Cart.user_id == user_id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart:
        cart = Cart(
            user_id=user_id,
            status="ACTIVE"
        )

        db.add(cart)
        db.commit()
        db.refresh(cart)

    return cart


# =====================================
# 10. CHECK DISH SAFETY
# =====================================

def normalize_allergen(allergen: str) -> str:

    value = allergen.lower().strip().replace("-", "_")

    aliases = {
        "peanuts": "peanut",
        "peanut": "peanut",
        "tree nuts": "tree_nut",
        "tree nut": "tree_nut",
        "treenuts": "tree_nut",
        "almonds": "almond",
        "walnuts": "walnut",
        "cashews": "cashew"
    }

    return aliases.get(value, value)


def check_dish_safety(user: User, dish: Dish):

    diet = (user.diet or "").lower().strip()
    veg_type = (dish.veg_type or "").lower().strip()

    # Check diet restrictions

    if diet == "veg":
        if veg_type not in ["veg", "vegetarian"]:
            return False, "This dish does not match your vegetarian diet."

    elif diet == "jain":
        if not dish.jain_friendly:
            return False, "This dish is not marked as Jain-friendly."

    elif diet == "eggetarian":
        if veg_type not in ["veg", "vegetarian", "egg", "eggetarian"]:
            return False, "This dish does not match your eggetarian diet."

    # Normalize user allergens

    user_allergens = {
        normalize_allergen(allergen)
        for allergen in (user.allergens or [])
    }

    # Normalize dish allergens

    dish_allergens = {
        normalize_allergen(allergen)
        for allergen in (dish.allergens or [])
    }

    # Compare normalized allergen values

    matching_allergens = user_allergens.intersection(
        dish_allergens
    )

    if matching_allergens:
        return False, (
            "This dish contains your restricted allergen(s): "
            + ", ".join(sorted(matching_allergens))
        )

    return True, "Dish is safe for this user."


# =====================================
# 11. ADD DISH TO CART
# =====================================

@app.post("/cart/add")
def add_to_cart(
    request: AddToCartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    dish = db.query(Dish).filter(
        Dish.id == request.dish_id
    ).first()

    if not dish:
        raise HTTPException(404, "Dish not found")

    # Check diet and allergen restrictions

    is_safe, message = check_dish_safety(
        current_user, dish
    )

    if not is_safe:
        raise HTTPException(400, detail=message)

    restaurant = db.query(Restaurant).filter(
        Restaurant.id == dish.restaurant_id
    ).first()

    if not restaurant or not restaurant.is_open:
        raise HTTPException(
            400, "Restaurant is currently closed."
        )

    cart = get_or_create_cart(current_user.id, db)

    if cart.items:
        existing_dish = db.query(Dish).filter(
            Dish.id == cart.items[0].dish_id
        ).first()

        if existing_dish.restaurant_id != dish.restaurant_id:
            raise HTTPException(
                400,
                "Your cart already contains dishes from another restaurant. Clear it first."
            )

    cart_item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish.id
    ).first()

    if cart_item:
        cart_item.quantity += request.quantity
    else:
        cart_item = CartItem(
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=request.quantity
        )
        db.add(cart_item)

    db.commit()
    db.refresh(cart_item)

    return {
        "message": "Dish added to cart successfully",
        "dish": dish.name,
        "quantity": cart_item.quantity,
        "restaurant": restaurant.name
    }


# =====================================
# 12. VIEW CART
# =====================================

@app.get("/cart")
def view_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    cart = get_or_create_cart(current_user.id, db)

    cart_items = []
    total_amount = 0

    for item in cart.items:

        dish = db.query(Dish).filter(
            Dish.id == item.dish_id
        ).first()

        if dish:
            item_total = dish.price * item.quantity
            total_amount += item_total

            cart_items.append({
                "item_id": item.id,
                "dish_id": dish.id,
                "dish_name": dish.name,
                "price": dish.price,
                "quantity": item.quantity,
                "item_total": item_total
            })

    return {
        "cart_id": cart.id,
        "items": cart_items,
        "total_amount": round(total_amount, 2)
    }


# =====================================
# 13. UPDATE CART ITEM QUANTITY
# =====================================

@app.put("/cart/update/{item_id}")
def update_cart_item(
    item_id: int,
    request: UpdateCartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    cart = get_or_create_cart(current_user.id, db)

    cart_item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.cart_id == cart.id
    ).first()

    if not cart_item:
        raise HTTPException(404, "Cart item not found")

    cart_item.quantity = request.quantity

    db.commit()
    db.refresh(cart_item)

    return {
        "message": "Cart quantity updated successfully",
        "item_id": cart_item.id,
        "quantity": cart_item.quantity
    }


# =====================================
# 14. REMOVE CART ITEM
# =====================================

@app.delete("/cart/remove/{item_id}")
def remove_cart_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    cart = get_or_create_cart(current_user.id, db)

    cart_item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.cart_id == cart.id
    ).first()

    if not cart_item:
        raise HTTPException(404, "Cart item not found")

    db.delete(cart_item)
    db.commit()

    return {
        "message": "Dish removed from cart successfully"
    }


# =====================================
# 15. PREVIEW ORDER
# =====================================

@app.post("/orders/preview")
def preview_order(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    cart = get_or_create_cart(current_user.id, db)

    if not cart.items:
        raise HTTPException(400, "Your cart is empty.")

    total_amount = 0
    order_items = []
    restaurant_etas = {}

    for item in cart.items:

        dish = db.query(Dish).filter(
            Dish.id == item.dish_id
        ).first()

        if not dish:
            raise HTTPException(
                404, "A dish in your cart was not found."
            )

        is_safe, message = check_dish_safety(
            current_user, dish
        )

        if not is_safe:
            raise HTTPException(400, detail=message)

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if not restaurant or not restaurant.is_open:
            raise HTTPException(
                400, detail=f"{dish.name}'s restaurant is closed."
            )

        item_total = dish.price * item.quantity
        total_amount += item_total

        eta = calculate_delivery_eta(
            current_user.latitude,
            current_user.longitude,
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

        order_items.append({
            "dish_id": dish.id,
            "dish_name": dish.name,
            "quantity": item.quantity,
            "price": dish.price,
            "item_total": round(item_total, 2),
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

    confirmation_id = str(uuid4())
    expires_at = datetime.utcnow() + timedelta(minutes=10)

    confirmation = OrderConfirmation(
        confirmation_id=confirmation_id,
        user_id=current_user.id,
        total_amount=total_amount,
        cart_snapshot=[
            {
                "dish_id": item["dish_id"],
                "quantity": item["quantity"],
                "price": item["price"]
            }
            for item in order_items
        ],
        expires_at=expires_at,
        is_used=False
    )

    db.add(confirmation)
    db.commit()

    return {
        "message": "Order preview generated successfully",
        "confirmation_id": confirmation_id,
        "items": order_items,
        "total_amount": round(total_amount, 2),
        "currency": "INR",
        "delivery_eta": overall_eta,
        "restaurant_eta_breakdown": list(restaurant_etas.values()),
        "eta_available": overall_eta is not None,
        "requires_budget_confirmation": total_amount > 2000,
        "expires_at": expires_at.isoformat(),
        "next_step": "Review the order and explicitly confirm before placing it."
    }


# =====================================
# 16. PLACE ORDER
# =====================================

@app.post("/orders/place")
def place_order(
    request: PlaceOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.confirmation_id == request.confirmation_id,
        OrderConfirmation.user_id == current_user.id
    ).first()

    if not confirmation:
        raise HTTPException(400, "Invalid confirmation ID.")

    if confirmation.is_used:
        raise HTTPException(
            400, "This confirmation has already been used."
        )

    if confirmation.expires_at < datetime.utcnow():
        raise HTTPException(
            400,
            "Order confirmation has expired. Preview your order again."
        )

    if confirmation.total_amount > 2000 and not request.budget_confirmed:
        raise HTTPException(
            400,
            "Your order exceeds ₹2,000. Please confirm the budget before placing it."
        )

    cart = db.query(Cart).filter(
        Cart.user_id == current_user.id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart or not cart.items:
        raise HTTPException(400, "Your cart is empty.")

    total_amount = 0
    validated_items = []

    for item in cart.items:

        dish = db.query(Dish).filter(
            Dish.id == item.dish_id
        ).first()

        if not dish:
            raise HTTPException(
                404, "A dish in your cart was not found."
            )

        is_safe, message = check_dish_safety(
            current_user, dish
        )

        if not is_safe:
            raise HTTPException(400, detail=message)

        restaurant = db.query(Restaurant).filter(
            Restaurant.id == dish.restaurant_id
        ).first()

        if not restaurant or not restaurant.is_open:
            raise HTTPException(
                400, detail=f"{dish.name}'s restaurant is closed."
            )

        item_total = dish.price * item.quantity
        total_amount += item_total

        validated_items.append({
            "dish_id": dish.id,
            "quantity": item.quantity,
            "price": dish.price
        })

    current_snapshot = sorted(
        validated_items,
        key=lambda x: x["dish_id"]
    )

    preview_snapshot = sorted(
        confirmation.cart_snapshot or [],
        key=lambda x: x["dish_id"]
    )

    if current_snapshot != preview_snapshot:
        raise HTTPException(
            400,
            "Your cart has changed. Please preview your order again."
        )

    if abs(total_amount - confirmation.total_amount) > 0.01:
        raise HTTPException(
            400,
            "Order total has changed. Please preview your order again."
        )

    order = Order(
        user_id=current_user.id,
        status="PLACED",
        total_amount=round(total_amount, 2)
    )

    db.add(order)
    db.flush()

    for item in validated_items:
        order_item = OrderItem(
            order_id=order.id,
            dish_id=item["dish_id"],
            quantity=item["quantity"],
            price=item["price"]
        )
        db.add(order_item)

    confirmation.is_used = True
    cart.status = "ORDERED"

    db.commit()
    db.refresh(order)

    return {
        "message": "Order placed successfully!",
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount
    }


# =====================================
# 17. ORDER TRACKING
# =====================================

ORDER_STATUSES = [
    "PLACED",
    "ACCEPTED",
    "PREPARING",
    "OUT_FOR_DELIVERY",
    "DELIVERED"
]


@app.get("/orders/{order_id}/track")
def track_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    return {
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount
    }


@app.post("/orders/{order_id}/cancel")
def cancel_order_api(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    if order.status in ["DELIVERED", "CANCELLED"]:
        raise HTTPException(
            400,
            f"Cannot cancel an order with status {order.status}"
        )

    order.status = "CANCELLED"

    db.commit()
    db.refresh(order)

    return {
        "success": True,
        "message": "Order cancelled successfully",
        "order_id": order.id,
        "status": order.status
    }

@app.post("/orders/{order_id}/simulate-next")
def simulate_next_status(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found")

    if order.status == "CANCELLED":
        raise HTTPException(
            400, "Cannot advance a cancelled order."
        )
    current_index = ORDER_STATUSES.index(order.status)

    if current_index == len(ORDER_STATUSES) - 1:
        return {
            "message": "Order is already delivered",
            "order_id": order.id,
            "status": order.status
        }

    order.status = ORDER_STATUSES[current_index + 1]

    db.commit()
    db.refresh(order)

    return {
        "message": "Order status updated successfully",
        "order_id": order.id,
        "status": order.status
    }


@app.post("/orders/simulate/{order_id}")
def simulate_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found.")

    if order.status == "CANCELLED":
        raise HTTPException(
            400, "Cannot simulate a cancelled order."
        )

    lifecycle = [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    ]

    if order.status not in lifecycle:
        raise HTTPException(400, "Invalid order status.")

    current_index = lifecycle.index(order.status)

    if current_index == len(lifecycle) - 1:
        return {
            "success": True,
            "order_id": order.id,
            "status": order.status,
            "message": "Order is already delivered."
        }

    order.status = lifecycle[current_index + 1]

    db.commit()
    db.refresh(order)

    return {
        "success": True,
        "order_id": order.id,
        "previous_status": lifecycle[current_index],
        "status": order.status,
        "message": f"Order status updated to {order.status}."
    }
# =====================================
# GENIE WEBSITE CHAT
# =====================================

@app.post("/chat")
async def genie_chat(
    data: ChatRequest,
    token: str = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user)
):
    result = await chat_with_genie(
        user_id=current_user.id,
        access_token=token,
        chat_id=data.chat_id,
        message=data.message
    )

    return result