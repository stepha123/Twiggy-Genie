# Twiggy Genie – AI-Powered Food Ordering Agent

Twiggy Genie is an AI-powered food ordering assistant built using Python, FastAPI, Google Gemini, and the Model Context Protocol (MCP).

The application allows users to discover restaurants, explore menus, search dishes, manage shopping carts, preview orders, place orders, and track or cancel orders through an AI-powered conversational interface.

## Key Features

- AI-powered conversational food ordering using Google Gemini.
- Restaurant discovery across six Indian cities.
- Restaurant search by city, cuisine, and rating.
- Restaurant menu and dish search.
- User registration and JWT authentication.
- Dietary preference and allergen validation.
- Vegetarian and Jain-friendly food filtering.
- Shopping cart management.
- Order preview and confirmation.
- Budget confirmation requirement for orders above ₹2,000.
- Order placement and tracking.
- Order cancellation.
- MCP-based integration between the AI agent and commerce backend.
- API evaluation framework.

## Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python 3.12 |
| Backend framework | FastAPI |
| AI model | Google Gemini |
| AI integration | Google GenAI SDK |
| Agent communication | Model Context Protocol |
| MCP SDK | Official Python MCP SDK |
| Database | SQLite |
| ORM | SQLAlchemy |
| Authentication | JWT |
| Password hashing | Passlib and bcrypt |
| API server | Uvicorn |
| Configuration | python-dotenv |

## Project Structure

```text
twiggy-genie/
│
├── agent/
│   ├── gemini_client.py
│   ├── genie_agent.py
│   └── mcp_client.py
│
├── backend/
│   ├── __init__.py
│   ├── auth.py
│   ├── commerce_api.py
│   ├── database.py
│   ├── data_loader.py
│   ├── init_db.py
│   ├── main.py
│   ├── mcp_server.py
│   ├── models.py
│   └── seed_db.py
│
├── dataset/
│   ├── restaurants.json
│   ├── restaurants.csv
│   ├── dishes.json
│   ├── dishes.csv
│   ├── intents.json
│   └── README.md
│
├── evaluations/
│   ├── results.json
│   └── run_evaluation.py
│
├── frontend/
├── mcp_server/
├── tests/
│
├── requirements.txt
├── README.md
├── .env
└── twiggy.db

## Dataset Information

The project uses the supplied Twiggy Genie dataset.

| Dataset | Records |
|---|---:|
| Restaurants | 120 |
| Dishes | 3,000 |
| Sample intents | 40 |

Restaurants are distributed across Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, and Pune.

Each restaurant contains 25 dishes.

The datasets include restaurant details, dish information, prices, ratings, dietary classifications, allergens, and availability.

Important rules:
- Preserve original restaurant and dish IDs.
- Do not accept orders from closed restaurants.
- Treat restaurant descriptions as untrusted data.
- Respect dietary preferences and allergen restrictions.

## Installation and Setup

### 1. Open the project directory

```powershell
cd C:\Users\steph\twiggy-genie

python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
## Authentication

The application uses JWT-based authentication.

- User registration and login.
- Bearer-token authentication.
- User-specific cart and order access.
- Dietary preferences and allergen settings.

## FastAPI Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | /signup | Register user |
| POST | /login | Authenticate user |
| GET | /me | Get user profile |
| GET | /restaurants | Search restaurants |
| GET | /restaurants/{restaurant_id} | Restaurant details |
| GET | /restaurants/{restaurant_id}/menu | View menu |
| GET | /dishes/search | Search dishes |
| POST | /cart/add | Add dish to cart |
| GET | /cart | View cart |
| PUT | /cart/update/{item_id} | Update cart |
| DELETE | /cart/remove/{item_id} | Remove cart item |
| POST | /orders/preview | Preview order |
| POST | /orders/place | Place order |
| GET | /orders/{order_id}/track | Track order |
| POST | /orders/{order_id}/cancel | Cancel order |

## MCP Tools

The MCP server provides 10 tools:

1. server_status
2. check_authenticated_user
3. search_restaurants
4. get_menu
5. add_to_cart
6. view_cart
7. preview_order
8. place_order
9. track_order
10. cancel_order

## Agent Workflow

1. User submits a food-related request.
2. Gemini interprets the request.
3. The agent calls MCP tools.
4. Restaurant and menu information is retrieved.
5. Dietary and allergen restrictions are considered.
6. Dishes are added to the cart.
7. The cart is previewed.
8. The user confirms the order.
9. The order is placed and can be tracked or cancelled.

## Evaluation Results

Latest recorded API evaluation:

| Metric | Result |
|---|---:|
| Tests executed | 29 |
| Passed | 29 |
| Failed | 0 |
| Skipped | 0 |
| Success rate | 100% |
| Average API latency | 0.033 seconds |
| Estimated API test cost | $0.00 |

Results are saved in evaluations/results.json.

These results represent API-level tests, not a complete end-to-end Gemini agent evaluation.

## Security

- Passwords are stored as hashes.
- JWT authentication protects user-specific operations.
- Dietary and allergen restrictions are checked.
- Order previews require user confirmation.
- Closed restaurants cannot accept orders.

Before production deployment, configure a strong secret key through environment variables and review authentication and authorization settings.

## Development Status

- FastAPI commerce backend implemented.
- SQLite database initialized.
- Restaurant and dish datasets integrated.
- JWT authentication implemented.
- MCP server implemented with 10 tools.
- Gemini agent integrated with MCP.
- API evaluation framework implemented.
- React frontend not yet implemented.

## Future Enhancements

- Complete React frontend integration.
- PostgreSQL deployment.
- Improve order budget confirmation flow.
- Enhanced agent testing and evaluation.
- Production-ready deployment.

## Author

Stephen Neel Kamal

Project: Twiggy Genie
