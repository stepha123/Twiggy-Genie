
import asyncio
import json

from google.genai import types
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from agent.genie_agent import (
    client,
    GEMINI_MODEL,
    MCP_URL,
    SYSTEM_INSTRUCTION,
    extract_tool_text,
    parse_json_response,
    correct_vegetarian_wording,
    extract_price_limit,
    extract_city,
)


# ==================================================
# WEBSITE CHAT SESSION STORAGE
# ==================================================

chat_sessions = {}
chat_locks = {}


def get_chat_state(user_id, chat_id):
    key = (str(user_id), str(chat_id))

    if key not in chat_sessions:
        chat_sessions[key] = {
            "conversation": [],
            "pending_confirmation_id": None,
            "pending_confirmation_total": None,
            "pending_budget_confirmation": False,
            "budget_confirmed": False,
        }

    if key not in chat_locks:
        chat_locks[key] = asyncio.Lock()

    return key, chat_sessions[key], chat_locks[key]


def reset_order_state(state):
    state["pending_confirmation_id"] = None
    state["pending_confirmation_total"] = None
    state["pending_budget_confirmation"] = False
    state["budget_confirmed"] = False


def add_function_response(conversation, name, output):
    conversation.append(
        types.Content(
            role="user",
            parts=[
                types.Part.from_function_response(
                    name=name,
                    response={"result": output},
                )
            ],
        )
    )


def make_tool_declarations(mcp_tools):
    declarations = []

    for tool in mcp_tools.tools:
        declarations.append(
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description or tool.name,
                parameters_json_schema=tool.inputSchema,
            )
        )

    return [
        types.Tool(function_declarations=declarations)
    ]


# ==================================================
# MAIN WEBSITE CHAT FUNCTION
# ==================================================

async def chat_with_genie(user_id, access_token, chat_id, message):

    message = message.strip()

    if not message:
        return {
            "success": False,
            "reply": "Please enter a message.",
            "tool_calls": [],
            "order_preview": None,
        }

    if len(message) > 4000:
        return {
            "success": False,
            "reply": "Please keep your message under 4,000 characters.",
            "tool_calls": [],
            "order_preview": None,
        }

    key, state, lock = get_chat_state(user_id, chat_id)

    async with lock:

        conversation = state["conversation"]
        message_lower = message.lower()

        tool_calls = []
        order_preview = None

        headers = {
            "Authorization": f"Bearer {access_token}"
        }

        try:

            async with streamablehttp_client(
                MCP_URL,
                headers=headers,
            ) as (read_stream, write_stream, get_session_id):

                async with ClientSession(
                    read_stream,
                    write_stream,
                ) as session:

                    await session.initialize()

                    mcp_tools = await session.list_tools()
                    gemini_tools = make_tool_declarations(mcp_tools)

                    # --------------------------------------
                    # BUDGET APPROVAL
                    # --------------------------------------

                    if state["pending_budget_confirmation"]:

                        if message_lower in [
                            "yes",
                            "yes, continue",
                            "confirm",
                            "continue",
                        ]:

                            result = await session.call_tool(
                                "preview_order",
                                arguments={
                                    "budget_confirmed": True
                                },
                            )

                            output = extract_tool_text(result)
                            data = parse_json_response(output)

                            tool_calls.append({
                                "name": "preview_order",
                                "status": "completed",
                            })

                            conversation.append(
                                types.Content(
                                    role="user",
                                    parts=[
                                        types.Part.from_text(text=message)
                                    ],
                                )
                            )

                            add_function_response(
                                conversation,
                                "preview_order",
                                output,
                            )

                            if (
                                isinstance(data, dict)
                                and data.get("success")
                                and data.get("confirmation_id")
                            ):

                                state["pending_confirmation_id"] = (
                                    data["confirmation_id"]
                                )

                                state["pending_confirmation_total"] = (
                                    data.get("total_amount")
                                )

                                state["pending_budget_confirmation"] = False
                                state["budget_confirmed"] = True

                                order_preview = data

                                return {
                                    "success": True,
                                    "reply": (
                                        "Your budget approval is recorded. "
                                        "Please review the final order preview. "
                                        "Reply YES to place the order or NO "
                                        "to cancel."
                                    ),
                                    "tool_calls": tool_calls,
                                    "order_preview": order_preview,
                                }

                            reset_order_state(state)

                            return {
                                "success": False,
                                "reply": (
                                    "I couldn't generate the final order "
                                    "preview. Please try again."
                                ),
                                "tool_calls": tool_calls,
                                "order_preview": None,
                            }

                        if message_lower in [
                            "no",
                            "cancel",
                            "no thanks",
                        ]:

                            reset_order_state(state)
                            conversation.clear()

                            return {
                                "success": True,
                                "reply": (
                                    "Budget approval declined. "
                                    "No order has been placed."
                                ),
                                "tool_calls": [],
                                "order_preview": None,
                            }

                        return {
                            "success": True,
                            "reply": (
                                "Please reply YES to approve the budget "
                                "above ₹2,000, or NO to cancel."
                            ),
                            "tool_calls": [],
                            "order_preview": None,
                        }

                    # --------------------------------------
                    # FINAL ORDER CONFIRMATION
                    # --------------------------------------

                    if state["pending_confirmation_id"]:

                        if message_lower in [
                            "yes",
                            "yes, place the order",
                            "confirm",
                        ]:

                            result = await session.call_tool(
                                "place_order",
                                arguments={
                                    "confirmation_id": (
                                        state["pending_confirmation_id"]
                                    ),
                                    "budget_confirmed": (
                                        state["budget_confirmed"]
                                    ),
                                },
                            )

                            output = extract_tool_text(result)

                            tool_calls.append({
                                "name": "place_order",
                                "status": "completed",
                            })

                            data = parse_json_response(output)

                            reset_order_state(state)
                            conversation.clear()

                            return {
                                "success": True,
                                "reply": output,
                                "tool_calls": tool_calls,
                                "order_preview": None,
                                "order_result": data,
                            }

                        if message_lower in [
                            "no",
                            "cancel",
                            "no thanks",
                        ]:

                            reset_order_state(state)
                            conversation.clear()

                            return {
                                "success": True,
                                "reply": (
                                    "Order placement cancelled. "
                                    "No order has been placed."
                                ),
                                "tool_calls": [],
                                "order_preview": None,
                            }

                        return {
                            "success": True,
                            "reply": (
                                "Your order preview is ready. "
                                "Reply YES to place the order or NO to cancel."
                            ),
                            "tool_calls": [],
                            "order_preview": None,
                        }

                    # --------------------------------------
                    # NORMAL GEMINI CONVERSATION
                    # --------------------------------------

                    pure_veg_request = any(
                        keyword in message_lower
                        for keyword in [
                            "pure veg",
                            "pure vegetarian",
                            "100% vegetarian",
                            "strictly vegetarian",
                            "vegetarian-only restaurant",
                            "vegetarian only restaurant",
                        ]
                    )

                    veg_options_request = (
                        not pure_veg_request
                        and any(
                            keyword in message_lower
                            for keyword in [
                                "vegetarian restaurant",
                                "vegetarian restaurants",
                                "veg restaurant",
                                "veg restaurants",
                                "vegetarian food",
                                "veg food",
                                "vegetarian dishes",
                                "veg dishes",
                                "vegetarian options",
                                "veg options",
                                "food for vegetarians",
                                "offer vegetarian dishes",
                                "offering vegetarian dishes",
                                "vegetarian meals",
                                "veg meals",
                            ]
                        )
                    )

                    price_limit = extract_price_limit(message_lower)
                    requested_city = extract_city(message)

                    conversation.append(
                        types.Content(
                            role="user",
                            parts=[
                                types.Part.from_text(text=message)
                            ],
                        )
                    )

                    stop_tool_loop = False
                    final_text = None

                    for _ in range(10):

                        response = client.models.generate_content(
                            model=GEMINI_MODEL,
                            contents=conversation,
                            config=types.GenerateContentConfig(
                                system_instruction=SYSTEM_INSTRUCTION,
                                tools=gemini_tools,
                                temperature=0.2,
                            ),
                        )

                        if not response.candidates:
                            final_text = (
                                "I couldn't generate a response. "
                                "Please try again."
                            )
                            break

                        model_content = response.candidates[0].content
                        conversation.append(model_content)

                        function_calls = response.function_calls

                        if not function_calls:

                            final_text = (
                                response.text
                                or "I couldn't generate a response."
                            )

                            final_text = correct_vegetarian_wording(
                                final_text,
                                veg_options_request,
                                pure_veg_request,
                            )

                            break

                        for function_call in function_calls:

                            tool_name = function_call.name
                            arguments = dict(function_call.args or {})

                            # ----------------------------------
                            # RESTAURANT SEARCH GUARDRAILS
                            # ----------------------------------

                            if tool_name == "search_restaurants":

                                if requested_city:
                                    arguments["city"] = requested_city

                                if veg_options_request:
                                    arguments["vegetarian_options"] = True
                                    arguments["veg_only"] = False

                                elif pure_veg_request:
                                    arguments["veg_only"] = True
                                    arguments["vegetarian_options"] = False

                            # ----------------------------------
                            # BLOCK DIRECT ORDER PLACEMENT
                            # ----------------------------------

                            if tool_name == "place_order":

                                output = json.dumps({
                                    "success": False,
                                    "error": (
                                        "Direct order placement is blocked. "
                                        "Preview the cart and obtain explicit "
                                        "user confirmation first."
                                    ),
                                })

                                add_function_response(
                                    conversation,
                                    tool_name,
                                    output,
                                )

                                continue

                            # ----------------------------------
                            # CALL MCP TOOL
                            # ----------------------------------

                            result = await session.call_tool(
                                tool_name,
                                arguments=arguments,
                            )

                            output = extract_tool_text(result)

                            tool_calls.append({
                                "name": tool_name,
                                "status": (
                                    "failed"
                                    if getattr(result, "isError", False)
                                    else "completed"
                                ),
                            })

                            # ----------------------------------
                            # MENU FILTERS
                            # ----------------------------------

                            if tool_name == "get_menu":

                                menu_data = parse_json_response(output)

                                if (
                                    isinstance(menu_data, dict)
                                    and menu_data.get("success")
                                    and isinstance(menu_data.get("menu"), list)
                                ):

                                    filtered_menu = []

                                    for dish in menu_data["menu"]:

                                        if (
                                            pure_veg_request
                                            or veg_options_request
                                        ):

                                            veg_type = str(
                                                dish.get("veg_type", "")
                                            ).lower()

                                            if veg_type not in [
                                                "veg",
                                                "vegetarian",
                                            ]:
                                                continue

                                        if price_limit is not None:

                                            try:
                                                dish_price = float(
                                                    dish.get("price", 0)
                                                )
                                            except (TypeError, ValueError):
                                                continue

                                            if dish_price > price_limit:
                                                continue

                                        filtered_menu.append(dish)

                                    menu_data["menu"] = filtered_menu
                                    menu_data["total_dishes"] = len(
                                        filtered_menu
                                    )

                                    output = json.dumps(
                                        menu_data,
                                        ensure_ascii=False,
                                    )

                            # ----------------------------------
                            # ORDER PREVIEW
                            # ----------------------------------

                            if tool_name == "preview_order":

                                data = parse_json_response(output)

                                if isinstance(data, dict):

                                    if data.get(
                                        "requires_budget_confirmation"
                                    ):

                                        state["pending_budget_confirmation"] = True

                                        state["pending_confirmation_id"] = None

                                        state["pending_confirmation_total"] = (
                                            data.get("total_amount")
                                        )

                                        state["budget_confirmed"] = False

                                        order_preview = data

                                        final_text = (
                                            "Your order exceeds ₹2,000. "
                                            "Please review the preview and "
                                            "reply YES to approve the budget "
                                            "or NO to cancel."
                                        )

                                        stop_tool_loop = True

                                    elif (
                                        data.get("success")
                                        and data.get("confirmation_id")
                                    ):

                                        state["pending_confirmation_id"] = (
                                            data["confirmation_id"]
                                        )

                                        state["pending_confirmation_total"] = (
                                            data.get("total_amount")
                                        )

                                        order_preview = data

                                        final_text = (
                                            "Your order preview is ready. "
                                            "Please review it and reply YES "
                                            "to place the order or NO to cancel."
                                        )

                                        stop_tool_loop = True

                            # ----------------------------------
                            # RETURN TOOL RESULT TO GEMINI
                            # ----------------------------------

                            add_function_response(
                                conversation,
                                tool_name,
                                output,
                            )

                            if stop_tool_loop:
                                break

                        if stop_tool_loop:
                            break

                    return {
                        "success": True,
                        "reply": final_text or (
                            "I couldn't complete that request. "
                            "Please try again."
                        ),
                        "tool_calls": tool_calls,
                        "order_preview": order_preview,
                    }

        except Exception as error:

            print("Website Genie error:", repr(error))

            return {
                "success": False,
                "reply": (
                    "I'm having trouble connecting to Genie right now. "
                    "Please try again."
                ),
                "tool_calls": tool_calls,
                "order_preview": None,
            }
