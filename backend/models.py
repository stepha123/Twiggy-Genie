
from sqlalchemy import (
    Column, String, Integer, Float, Boolean,
    ForeignKey, DateTime
)
from sqlalchemy.orm import relationship
from sqlalchemy.types import JSON
from datetime import datetime

from .database import Base


# USER TABLE
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, nullable=True)
    password_hash = Column(String, nullable=True)
    address = Column(String, nullable=True)
    diet = Column(String, default="veg")
    allergens = Column(JSON, default=list)
    city = Column(String, nullable=False)
    budget = Column(Float, default=500)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    carts = relationship("Cart", back_populates="user")
    orders = relationship("Order", back_populates="user")


# RESTAURANT TABLE
class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    city = Column(String, nullable=False)
    cuisine = Column(String)
    description = Column(String)
    lat = Column(Float)
    lng = Column(Float)
    rating = Column(Float)
    open_hours = Column(JSON)
    is_open = Column(Boolean, default=True)
    price_band = Column(String)

    dishes = relationship("Dish", back_populates="restaurant")


# DISH TABLE
class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String, primary_key=True)
    restaurant_id = Column(
        String, ForeignKey("restaurants.id"), nullable=False
    )
    name = Column(String, nullable=False)
    veg_type = Column(String)
    jain_friendly = Column(Boolean, default=False)
    spice_level = Column(String)
    allergens = Column(JSON, default=list)
    price = Column(Float, nullable=False)
    prep_minutes = Column(Integer)
    rating = Column(Float)

    restaurant = relationship("Restaurant", back_populates="dishes")


# CART TABLE
class Cart(Base):
    __tablename__ = "carts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(String, default="ACTIVE")

    user = relationship("User", back_populates="carts")
    items = relationship(
        "CartItem", back_populates="cart", cascade="all, delete-orphan"
    )


class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(Integer, primary_key=True)
    cart_id = Column(Integer, ForeignKey("carts.id"), nullable=False)
    dish_id = Column(String, ForeignKey("dishes.id"), nullable=False)
    quantity = Column(Integer, default=1)

    cart = relationship("Cart", back_populates="items")


# ORDER TABLE
class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(String, default="PLACED")
    total_amount = Column(Float, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="orders")
    items = relationship(
        "OrderItem", back_populates="order", cascade="all, delete-orphan"
    )



class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True)
    order_id = Column(
        Integer, ForeignKey("orders.id"), nullable=False
    )
    dish_id = Column(
        String, ForeignKey("dishes.id"), nullable=False
    )
    quantity = Column(Integer, default=1)
    price = Column(Float, nullable=False)

    order = relationship("Order", back_populates="items")
# =====================================
# ORDER CONFIRMATION TABLE
# =====================================
class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id = Column(Integer, primary_key=True, index=True)
    confirmation_id = Column(String, unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    total_amount = Column(Float, nullable=False)

    # Store the exact cart contents at preview time
    cart_snapshot = Column(JSON, nullable=False)

    expires_at = Column(DateTime, nullable=False)
    is_used = Column(Boolean, default=False)