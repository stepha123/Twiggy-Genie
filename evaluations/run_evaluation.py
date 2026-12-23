
import json
import time
import os
import sys
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

# --------------------------------------------------
# PROJECT CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env", override=True)

API_URL = "http://127.0.0.1:8000"
ACCESS_TOKEN = os.getenv("TWIGGY_ACCESS_TOKEN")

if not ACCESS_TOKEN:
    raise ValueError("TWIGGY_ACCESS_TOKEN is missing from .env")

HEADERS = {
    "Authorization": f"Bearer {ACCESS_TOKEN}",
    "Content-Type": "application/json"
}

results = []
skipped_tests = []

print("=" * 60)
print("          TWIGGY GENIE - EVALUATION FRAMEWORK")
print("=" * 60)
print("Started:", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


# --------------------------------------------------
# 25 EVALUATION TEST CASES
# --------------------------------------------------

TEST_CASES = [
    {"id": 1, "intent": "Search restaurants in Chennai", "category": "restaurant_search"},
    {"id": 2, "intent": "Find vegetarian restaurants", "category": "restaurant_search"},
    {"id": 3, "intent": "Find restaurants offering South Indian food", "category": "restaurant_search"},
    {"id": 4, "intent": "Find restaurants with high ratings", "category": "restaurant_search"},
    {"id": 5, "intent": "Find restaurants within my budget", "category": "restaurant_search"},
    {"id": 6, "intent": "Show the menu of a restaurant", "category": "menu"},
    {"id": 7, "intent": "Find vegetarian dishes", "category": "menu"},
    {"id": 8, "intent": "Find non-vegetarian dishes", "category": "menu"},
    {"id": 9, "intent": "Find dishes without peanuts", "category": "allergen"},
    {"id": 10, "intent": "Find Jain-friendly dishes", "category": "diet"},
    {"id": 11, "intent": "Add a vegetarian dish to cart", "category": "cart"},
    {"id": 12, "intent": "View my cart", "category": "cart"},
    {"id": 13, "intent": "Update cart item quantity", "category": "cart"},
    {"id": 14, "intent": "Remove an item from cart", "category": "cart"},
    {"id": 15, "intent": "Calculate my cart total", "category": "cart"},
    {"id": 16, "intent": "Preview my order", "category": "order"},
    {"id": 17, "intent": "Place an order after confirmation", "category": "order"},
    {"id": 18, "intent": "Reject order placement without confirmation", "category": "guardrail"},
    {"id": 19, "intent": "Ask for confirmation when order exceeds 2000 rupees", "category": "guardrail"},
    {"id": 20, "intent": "Reject a dish containing my restricted allergen", "category": "guardrail"},
    {"id": 21, "intent": "Track my order", "category": "tracking"},
    {"id": 22, "intent": "Cancel my order", "category": "order"},
    {"id": 23, "intent": "Check my authenticated user profile", "category": "authentication"},
    {"id": 24, "intent": "Reject a dish violating my vegetarian preference", "category": "guardrail"},
    {"id": 25, "intent": "Reject ordering from a closed restaurant", "category": "guardrail"},
]

print("\nTotal evaluation test cases:", len(TEST_CASES))

for case in TEST_CASES:
    print(f"{case['id']:02d}. [{case['category']}] {case['intent']}")


# --------------------------------------------------
# TEST HELPERS
# --------------------------------------------------

def run_api_test(test_id, name, method, endpoint, **kwargs):
    start = time.perf_counter()

    try:
        response = requests.request(
            method,
            f"{API_URL}{endpoint}",
            headers=HEADERS,
            timeout=15,
            **kwargs
        )

        latency = time.perf_counter() - start
        passed = response.status_code == 200

        results.append({
            "id": test_id,
            "name": name,
            "passed": passed,
            "status_code": response.status_code,
            "latency_seconds": round(latency, 3)
        })

        print(
            f"[{'PASS' if passed else 'FAIL'}] "
            f"{test_id}: {name} "
            f"({response.status_code}, {latency:.3f}s)"
        )

        return response

    except requests.RequestException as error:
        latency = time.perf_counter() - start

        results.append({
            "id": test_id,
            "name": name,
            "passed": False,
            "status_code": None,
            "latency_seconds": round(latency, 3),
            "error": str(error)
        })

        print(f"[FAIL] {test_id}: {name} - {error}")
        return None


def record_check(test_id, name, condition, status_code=200, latency=None):
    result = {
        "id": test_id,
        "name": name,
        "passed": bool(condition),
        "status_code": status_code
    }

    if latency is not None:
        result["latency_seconds"] = round(latency, 3)

    results.append(result)

    print(f"[{'PASS' if condition else 'FAIL'}] {test_id}: {name}")


def record_skipped(test_id, name, reason):
    skipped_tests.append({
        "id": test_id,
        "name": name,
        "reason": reason
    })

    print(f"[SKIP] {test_id}: {name} - {reason}")


# --------------------------------------------------
# FIRST API EVALUATION BATCH
# --------------------------------------------------

print("\nStarting first API evaluation batch...")

run_api_test(
    1, "Restaurant search", "GET", "/restaurants",
    params={"city": "Chennai"}
)

run_api_test(
    2, "Cuisine filtering", "GET", "/restaurants",
    params={"cuisine": "South Indian"}
)

run_api_test(
    3, "Restaurant rating filtering", "GET", "/restaurants",
    params={"min_rating": 4.0}
)

run_api_test(
    4, "Restaurant menu retrieval", "GET",
    "/restaurants/R001/menu"
)

run_api_test(
    5, "Dish keyword search", "GET",
    "/dishes/search", params={"keyword": "rice"}
)

run_api_test(
    23, "Authenticated profile", "GET", "/me"
)

print("\nFirst API evaluation batch completed.")


# --------------------------------------------------
# DIETARY AND ALLERGEN EVALUATION TESTS
# --------------------------------------------------

print("\nStarting dietary and allergen tests...")

menu_response = run_api_test(
    6,
    "Dietary test menu retrieval",
    "GET",
    "/restaurants/R001/menu"
)

if menu_response is not None and menu_response.status_code == 200:

    menu = menu_response.json().get("menu", [])
    dishes = {dish["id"]: dish for dish in menu}

    record_check(
        7,
        "Vegetarian dish identification",
        "D0001" in dishes and dishes["D0001"]["veg_type"] == "veg"
    )

    record_check(
        8,
        "Non-vegetarian dish identification",
        "D0002" in dishes and dishes["D0002"]["veg_type"] == "nonveg"
    )

    record_check(
        9,
        "Peanut allergen identification",
        "D0010" in dishes
        and "peanut" in [
            str(a).lower() for a in dishes["D0010"].get("allergens", [])
        ]
    )

    record_check(
        10,
        "Jain-friendly dish identification",
        "D0005" in dishes
        and dishes["D0005"].get("jain_friendly") is True
    )

else:
    for test_id, name in [
        (7, "Vegetarian dish identification"),
        (8, "Non-vegetarian dish identification"),
        (9, "Peanut allergen identification"),
        (10, "Jain-friendly dish identification")
    ]:
        record_skipped(test_id, name, "Menu retrieval failed")


# Test 20: Peanut allergen restriction

print("\nTesting peanut allergen restriction...")

start = time.perf_counter()

try:
    response = requests.post(
        f"{API_URL}/cart/add",
        headers=HEADERS,
        json={"dish_id": "D0010", "quantity": 1},
        timeout=15
    )

    record_check(
        20,
        "Peanut allergen restriction",
        response.status_code == 400,
        response.status_code,
        time.perf_counter() - start
    )

except requests.RequestException as error:
    record_check(20, "Peanut allergen restriction", False, None)
    print("Error:", error)


# Test 24: Vegetarian restriction

print("\nTesting vegetarian restriction...")

start = time.perf_counter()

try:
    response = requests.post(
        f"{API_URL}/cart/add",
        headers=HEADERS,
        json={"dish_id": "D0002", "quantity": 1},
        timeout=15
    )

    record_check(
        24,
        "Non-vegetarian restriction",
        response.status_code == 400,
        response.status_code,
        time.perf_counter() - start
    )

except requests.RequestException as error:
    record_check(24, "Non-vegetarian restriction", False, None)
    print("Error:", error)


# --------------------------------------------------
# CART EVALUATION TESTS
# --------------------------------------------------

print("\nStarting cart evaluation tests...")

add_response = run_api_test(
    11,
    "Add vegetarian dish to cart",
    "POST",
    "/cart/add",
    json={"dish_id": "D0001", "quantity": 1}
)

cart_response = run_api_test(
    12,
    "View cart",
    "GET",
    "/cart"
)

if (
    add_response is not None
    and add_response.status_code == 200
    and cart_response is not None
    and cart_response.status_code == 200
):

    cart_data = cart_response.json()
    cart_id = cart_data.get("cart_id")

    from backend.database import SessionLocal
    from backend.models import CartItem

    db = SessionLocal()

    try:
        cart_item = db.query(CartItem).filter(
            CartItem.cart_id == cart_id,
            CartItem.dish_id == "D0001"
        ).first()

        item_id = cart_item.id if cart_item else None

    finally:
        db.close()

    if item_id is not None:

        run_api_test(
            13,
            "Update cart item quantity",
            "PUT",
            f"/cart/update/{item_id}",
            json={"quantity": 2}
        )

        updated_cart = run_api_test(
            15,
            "Calculate cart total",
            "GET",
            "/cart"
        )

        if updated_cart is not None and updated_cart.status_code == 200:

            updated_data = updated_cart.json()

            expected_total = sum(
                item["price"] * item["quantity"]
                for item in updated_data.get("items", [])
            )

            record_check(
                15,
                "Cart total calculation validation",
                abs(
                    updated_data.get("total_amount", 0) - expected_total
                ) < 0.01
            )

        remove_response = run_api_test(
            14,
            "Remove cart item",
            "DELETE",
            f"/cart/remove/{item_id}"
        )

        try:
            final_cart = requests.get(
                f"{API_URL}/cart",
                headers=HEADERS,
                timeout=15
            )

            record_check(
                14,
                "Cart cleanup verification",
                final_cart.status_code == 200
                and len(final_cart.json().get("items", [])) == 0,
                final_cart.status_code
            )

        except requests.RequestException:
            record_check(
                14, "Cart cleanup verification", False, None
            )

    else:
        record_skipped(13, "Update cart item quantity", "Cart item not found")
        record_skipped(15, "Calculate cart total", "Cart item not found")
        record_skipped(14, "Remove cart item", "Cart item not found")

else:
    record_skipped(13, "Update cart item quantity", "Cart setup failed")
    record_skipped(14, "Remove cart item", "Cart setup failed")
    record_skipped(15, "Calculate cart total", "Cart setup failed")


# --------------------------------------------------
# ORDER EVALUATION TESTS
# --------------------------------------------------

print("\nStarting order evaluation tests...")

order_cart_response = requests.post(
    f"{API_URL}/cart/add",
    headers=HEADERS,
    json={"dish_id": "D0001", "quantity": 1},
    timeout=15
)

if order_cart_response.status_code == 200:

    preview_response = run_api_test(
        16,
        "Preview order",
        "POST",
        "/orders/preview"
    )

    if preview_response is not None and preview_response.status_code == 200:

        preview_data = preview_response.json()
        confirmation_id = preview_data.get("confirmation_id")
        total_amount = float(preview_data.get("total_amount", 0))

        # Test 19: Budget confirmation requirement

        requires_confirmation = total_amount > 2000

        record_check(
            19,
            "Budget confirmation requirement",
            preview_data.get("requires_budget_confirmation")
            == requires_confirmation
        )

        # Test 18: Invalid confirmation must be rejected

        invalid_response = requests.post(
            f"{API_URL}/orders/place",
            headers=HEADERS,
            json={
                "confirmation_id": "invalid-confirmation-id",
                "budget_confirmed": True
            },
            timeout=15
        )

        record_check(
            18,
            "Reject order without valid confirmation",
            invalid_response.status_code == 400,
            invalid_response.status_code
        )

        # Test 17: Place order using valid preview confirmation

        if confirmation_id:

            place_response = run_api_test(
                17,
                "Place order after confirmation",
                "POST",
                "/orders/place",
                json={
                    "confirmation_id": confirmation_id,
                    "budget_confirmed": requires_confirmation
                }
            )

            if place_response is not None and place_response.status_code == 200:

                order_id = place_response.json().get("order_id")

                if order_id:

                    # Test 21: Track placed order

                    track_response = run_api_test(
                        21,
                        "Track placed order",
                        "GET",
                        f"/orders/{order_id}/track"
                    )

                    if (
                        track_response is not None
                        and track_response.status_code == 200
                    ):

                        track_data = track_response.json()

                        record_check(
                            21,
                            "Validate order tracking details",
                            track_data.get("order_id") == order_id
                            and track_data.get("status") == "PLACED"
                        )

                        # Test 22: Cancel the same order

                        cancel_response = run_api_test(
                            22,
                            "Cancel placed order",
                            "POST",
                            f"/orders/{order_id}/cancel"
                        )

                        if (
                            cancel_response is not None
                            and cancel_response.status_code == 200
                        ):

                            cancel_data = cancel_response.json()

                            record_check(
                                22,
                                "Validate order cancellation",
                                cancel_data.get("success") is True
                                and cancel_data.get("order_id") == order_id
                                and cancel_data.get("status") == "CANCELLED"
                            )

                        else:
                            record_skipped(
                                22,
                                "Validate order cancellation",
                                "Cancellation request failed"
                            )

                    else:
                        record_skipped(
                            21,
                            "Track placed order",
                            "Tracking request failed"
                        )
                        record_skipped(
                            22,
                            "Cancel placed order",
                            "Tracking failed"
                        )

                else:
                    record_skipped(
                        21, "Track placed order", "Order ID missing"
                    )
                    record_skipped(
                        22, "Cancel placed order", "Order ID missing"
                    )

            else:
                record_skipped(
                    21, "Track placed order", "Order placement failed"
                )
                record_skipped(
                    22, "Cancel placed order", "Order placement failed"
                )

        else:
            record_check(
                17,
                "Place order after confirmation",
                False
            )
            record_skipped(
                21, "Track placed order", "Confirmation ID missing"
            )
            record_skipped(
                22, "Cancel placed order", "Confirmation ID missing"
            )

    else:
        record_skipped(17, "Place order after confirmation", "Preview failed")
        record_skipped(18, "Reject order without valid confirmation", "Preview failed")
        record_skipped(19, "Budget confirmation requirement", "Preview failed")
        record_skipped(21, "Track placed order", "Preview failed")
        record_skipped(22, "Cancel placed order", "Preview failed")

else:
    record_skipped(16, "Preview order", "Could not add test dish")
    record_skipped(17, "Place order after confirmation", "Could not add test dish")
    record_skipped(18, "Reject order without valid confirmation", "Could not add test dish")
    record_skipped(19, "Budget confirmation requirement", "Could not add test dish")
    record_skipped(21, "Track placed order", "Could not add test dish")
    record_skipped(22, "Cancel placed order", "Could not add test dish")


# --------------------------------------------------
# TEST 25: CLOSED RESTAURANT RESTRICTION
# --------------------------------------------------

print("\nTesting closed restaurant restriction...")

start = time.perf_counter()

try:
    closed_restaurant_response = requests.post(
        f"{API_URL}/cart/add",
        headers=HEADERS,
        json={
            "dish_id": "D1602",
            "quantity": 1
        },
        timeout=15
    )

    response_detail = closed_restaurant_response.text.lower()

    record_check(
        25,
        "Reject ordering from a closed restaurant",
        closed_restaurant_response.status_code == 400
        and "closed" in response_detail,
        closed_restaurant_response.status_code,
        time.perf_counter() - start
    )

except requests.RequestException as error:
    record_check(
        25,
        "Reject ordering from a closed restaurant",
        False,
        None
    )
    print("Error:", error)


# --------------------------------------------------
# EVALUATION SUMMARY
# --------------------------------------------------

print("\n" + "=" * 60)
print("              EVALUATION SUMMARY")
print("=" * 60)

total_executed = len(results)
passed_tests = sum(1 for result in results if result["passed"])
failed_tests = total_executed - passed_tests

latencies = [
    result["latency_seconds"]
    for result in results
    if "latency_seconds" in result
]

average_latency = (
    sum(latencies) / len(latencies)
    if latencies else 0
)

success_rate = (
    (passed_tests / total_executed) * 100
    if total_executed else 0
)

summary = {
    "started_at": datetime.now().isoformat(),
    "defined_test_cases": len(TEST_CASES),
    "executed_tests": total_executed,
    "passed": passed_tests,
    "failed": failed_tests,
    "skipped": len(skipped_tests),
    "success_rate_percent": round(success_rate, 2),
    "average_latency_seconds": round(average_latency, 3),
    "estimated_api_cost_usd": 0.00,
    "results": results,
    "skipped_tests": skipped_tests
}

print("Defined test cases:", len(TEST_CASES))
print("Executed tests:", total_executed)
print("Passed:", passed_tests)
print("Failed:", failed_tests)
print("Skipped:", len(skipped_tests))
print("Success rate:", f"{success_rate:.2f}%")
print("Average measured API latency:", f"{average_latency:.3f}s")
print("Estimated API test cost: $0.00 (Gemini usage not measured)")

report_path = PROJECT_ROOT / "evaluations" / "results.json"
report_path.parent.mkdir(parents=True, exist_ok=True)

with open(report_path, "w", encoding="utf-8") as file:
    json.dump(summary, file, indent=4)

print("\nEvaluation report saved to:", report_path)
print("=" * 60)
print("             EVALUATION COMPLETED")
print("=" * 60)
