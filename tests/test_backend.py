import pytest
import asyncio
from datetime import datetime, timedelta, timezone
from uuid import UUID
from contextlib import contextmanager
import httpx
from fastapi.testclient import TestClient

from backend.app.main import app, diet_ok, hash_password, check_password, ProfilePatch, ConfirmationApproval, Place, confirm_order, place_order, db

def user(diet="veg", allergens=None):
    return {"diet":diet,"allergens":allergens or []}

def dish(veg_type="veg", jain=False, allergens=None):
    return {"veg_type":veg_type,"jain_friendly":jain,"allergens":allergens or []}

def test_password_hash_is_salted_and_verified():
    first, second = hash_password("a-long-password"), hash_password("a-long-password")
    assert first != second
    assert check_password("a-long-password", first)
    assert not check_password("wrong-password", first)

@pytest.mark.parametrize(("diet","kind","jain","expected"), [
    ("veg","veg",False,True),("veg","egg",False,False),
    ("jain","veg",True,True),("jain","veg",False,False),
    ("eggetarian","egg",False,True),("eggetarian","nonveg",False,False),
    ("nonveg","nonveg",False,True),
])
def test_diet_guard(diet, kind, jain, expected):
    assert diet_ok(user(diet), dish(kind,jain)) is expected

def test_allergen_guard_is_case_normalized_by_profile_storage():
    assert not diet_ok(user("nonveg",["peanut"]),dish("nonveg",False,["peanut"]))
    assert diet_ok(user("nonveg",["peanut"]),dish("nonveg",False,["soy"]))

def test_health_and_eval_input_validation_without_database():
    client=TestClient(app)
    assert client.get("/health").json()=={"status":"ok"}
    response=client.post("/api/eval/token",json={"diet":"impossible","city":"Bengaluru"})
    assert response.status_code==422

def test_mcp_has_exact_eight_tool_definitions():
    from backend.mcp_server.server import mcp
    names={tool.name for tool in mcp._tool_manager.list_tools()}
    assert names=={"search_restaurants","get_menu","add_to_cart","view_cart","preview_order","place_order","track_order","cancel_order"}

def test_mcp_streamable_endpoint_requires_bearer_token():
    response=TestClient(app).post("/mcp",json={"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"test","version":"1"}}})
    assert response.status_code==401

def test_vite_origin_cors_preflight_allows_bearer_header():
    response=TestClient(app).options("/api/profile",headers={"Origin":"http://localhost:5173","Access-Control-Request-Method":"GET","Access-Control-Request-Headers":"authorization"})
    assert response.status_code==200
    assert response.headers["access-control-allow-origin"]=="http://localhost:5173"
    assert "authorization" in response.headers["access-control-allow-headers"].lower()

def test_mcp_real_client_discovery_invocation_and_user_context(monkeypatch):
    from backend.mcp_server import server
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    identity={"id":"user-a","city":"Bengaluru","diet":"veg","allergens":[],"default_budget":500}
    class Cursor:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def execute(self,*args): pass
        def fetchone(self): return identity
        def fetchall(self): return []
    class Connection:
        def cursor(self): return Cursor()
    @contextmanager
    def fake_db(): yield Connection()
    monkeypatch.setattr(server,"db",fake_db)
    monkeypatch.setattr(server,"search_api",lambda **kwargs:[{"caller":kwargs["user"]["id"],"city":kwargs["city"]}])
    for function_name in ("menu_api","add_api","cart_api","preview_api","place_api","track_api","cancel_api"):
        monkeypatch.setattr(server,function_name,lambda *args,**kwargs:{"caller":kwargs.get("user",{}).get("id","user-a"),"operation":function_name})

    async def protocol_roundtrip():
        transport=httpx.ASGITransport(app=server.app)
        async with server.app.router.lifespan_context(server.app):
            async with httpx.AsyncClient(transport=transport,base_url="http://localhost",headers={"Authorization":"Bearer test-token"}) as http:
                async with streamable_http_client("http://localhost/mcp",http_client=http) as (read,write,_):
                    async with ClientSession(read,write) as session:
                        await session.initialize()
                        tools=(await session.list_tools()).tools
                        assert len(tools)==8
                        place_tool=next(t for t in tools if t.name=="place_order")
                        assert set(place_tool.inputSchema["properties"])=={"confirmation_id"}
                        result=await session.call_tool("search_restaurants",{})
                        assert not result.isError
                        assert "user-a" in result.content[0].text
                        cases=[("get_menu",{"restaurant_id":"R001"}),("add_to_cart",{"dish_id":"D0001","quantity":1}),("view_cart",{}),("preview_order",{}),("place_order",{"confirmation_id":"00000000-0000-0000-0000-000000000001"}),("track_order",{"order_id":"00000000-0000-0000-0000-000000000001"}),("cancel_order",{"order_id":"00000000-0000-0000-0000-000000000001"})]
                        for name,args in cases:
                            invocation=await session.call_tool(name,args)
                            assert not invocation.isError, name
                            assert "user-a" in invocation.content[0].text, name
    asyncio.run(protocol_roundtrip())

def test_database_context_commits_rolls_back_and_closes(monkeypatch):
    from backend.app import main
    class Connection:
        committed=False; rolled_back=False; closed=False
        def commit(self): self.committed=True
        def rollback(self): self.rolled_back=True
        def close(self): self.closed=True
    conn=Connection(); monkeypatch.setattr(main,"get_connection",lambda:conn)
    with main.db(): pass
    assert conn.committed and conn.closed and not conn.rolled_back
    conn=Connection(); monkeypatch.setattr(main,"get_connection",lambda:conn)
    with pytest.raises(RuntimeError):
        with main.db(): raise RuntimeError("operation failed")
    assert conn.rolled_back and conn.closed and not conn.committed

def test_profile_patch_accepts_partial_fields_and_rejects_extra():
    patch=ProfilePatch.model_validate({"budget":300})
    assert patch.model_dump(exclude_unset=True)=={"budget":300}
    with pytest.raises(Exception): ProfilePatch.model_validate({"city":"Pune","is_admin":True})

def test_high_total_needs_two_distinct_confirmations(monkeypatch):
    from backend.app import agent
    calls=[]
    async def fake_mcp(token,name,args): calls.append((name,args)); return {"order_id":"ok"}
    monkeypatch.setattr(agent,"_mcp_call",fake_mcp)
    approvals=[]
    monkeypatch.setattr(agent,"confirm_order",lambda body,**kwargs:approvals.append(body.second_confirmation))
    async def run():
        convo=agent.Conversation(pending={"confirmation_id":"00000000-0000-0000-0000-000000000123","total":2400,"second":True,"stage":"first","user_profile":{"id":"user-a","diet":"veg","allergens":[],"default_budget":5000}})
        first=await agent._confirm_pending(convo,"token","confirm")
        assert "once more" in first["reply"] and not calls
        second=await agent._confirm_pending(convo,"token","yes")
        assert approvals==[False,True]
        assert calls==[("place_order",{"confirmation_id":"00000000-0000-0000-0000-000000000123"})]
        assert second["order_result"]=={"order_id":"ok"}
    asyncio.run(run())

def test_high_total_cancel_never_calls_place(monkeypatch):
    from backend.app import agent
    monkeypatch.setattr(agent,"_mcp_call",lambda *a:pytest.fail("must not place"))
    async def run():
        convo=agent.Conversation(pending={"confirmation_id":"00000000-0000-0000-0000-000000000123","total":2400,"second":True,"stage":"first","user_profile":{"id":"user-a","diet":"veg","allergens":[],"default_budget":5000}})
        result=await agent._confirm_pending(convo,"token","cancel")
        assert result["tool_calls"]==0 and convo.pending is None
    asyncio.run(run())


class ConfirmationCursor:
    def __init__(self, state): self.state=state; self.row=None; self.rowcount=1
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def execute(self,sql,args=()):
        if "FROM order_confirmations WHERE id=" in sql: self.row=self.state["confirmation"] if str(args[0])==str(self.state["confirmation"]["id"]) and args[1]==self.state["user"]["id"] else None
        elif "FROM carts WHERE id=" in sql: self.row=self.state["cart"] if args[0]==self.state["cart"]["id"] and args[1]==self.state["user"]["id"] else None
        elif "SET confirmed_at=now()" in sql: self.state["confirmation"]["confirmed_at"]=datetime.now(timezone.utc); self.row=None
        elif "SET second_confirmed_at=now()" in sql: self.state["confirmation"]["second_confirmed_at"]=datetime.now(timezone.utc); self.row=None
        elif "SELECT address,delivery_lat,delivery_lng FROM users" in sql: self.row={"address":"10 Test Road","delivery_lat":None,"delivery_lng":None}
        elif "INSERT INTO orders(" in sql: self.row={"id":"order-1","status":"PLACED","total_amount":self.state["confirmation"]["total_amount"],"created_at":datetime.now(timezone.utc)}
        elif "SET used_at=now()" in sql: self.state["confirmation"]["used_at"]=datetime.now(timezone.utc); self.row=None
        elif "SET status='checked_out'" in sql: self.state["cart"]["status"]="checked_out"; self.row=None
        elif "UPDATE group_orders SET status='ordered'" in sql: self.row=None
        else: raise AssertionError("Unexpected SQL: "+sql)
    def fetchone(self): return self.row
    def executemany(self,sql,args): self.state["order_items"]=list(args)

class ConfirmationConnection:
    def __init__(self,state): self.state=state
    def cursor(self): return ConfirmationCursor(self.state)
    def commit(self): pass
    def rollback(self): pass
    def close(self): pass

def setup_confirmation_db(monkeypatch, *, expired=False, changed=False, confirmed=False):
    from contextlib import contextmanager
    import backend.app.main as main
    stamp=datetime.now(timezone.utc)
    state={"user":{"id":"user-a","diet":"veg","allergens":[],"default_budget":5000,"address":"10 Test Road"},
        "cart":{"id":"cart-a","user_id":"user-a","status":"active","updated_at":stamp + (timedelta(seconds=1) if changed else timedelta(0)),"restaurant_id":"R001"},
        "confirmation":{"id":UUID("00000000-0000-0000-0000-000000000123"),"user_id":"user-a","cart_id":"cart-a","cart_updated_at":stamp,"total_amount":Decimal("1200.00"),"expires_at":stamp-timedelta(seconds=1) if expired else stamp+timedelta(minutes=10),"used_at":None,"confirmed_at":stamp if confirmed else None,"second_confirmed_at":None},"order_items":[]}
    @contextmanager
    def fake_db(): yield ConfirmationConnection(state)
    monkeypatch.setattr(main,"db",fake_db)
    monkeypatch.setattr(main,"validate_cart",lambda cur,user,cart,budget=None:([{"dish_id":"D1","name":"Test Dish","quantity":1,"unit_price":Decimal("1200.00")}],Decimal("1200.00")))
    monkeypatch.setattr(main,"eta_minutes",lambda *args:25)
    return state

from decimal import Decimal

def test_order_requires_explicit_confirmation(monkeypatch):
    state=setup_confirmation_db(monkeypatch)
    with pytest.raises(Exception) as exc: place_order(Place(confirmation_id=state["confirmation"]["id"]),user=state["user"])
    assert exc.value.status_code==409 and "Explicit confirmation" in exc.value.detail

def test_expired_confirmation_is_rejected(monkeypatch):
    state=setup_confirmation_db(monkeypatch,expired=True,confirmed=True)
    with pytest.raises(Exception) as exc: place_order(Place(confirmation_id=state["confirmation"]["id"]),user=state["user"])
    assert exc.value.status_code==410

def test_changed_cart_invalidates_confirmation(monkeypatch):
    state=setup_confirmation_db(monkeypatch,changed=True,confirmed=True)
    with pytest.raises(Exception) as exc: place_order(Place(confirmation_id=state["confirmation"]["id"]),user=state["user"])
    assert exc.value.status_code==409 and "Cart changed" in exc.value.detail

def test_explicit_confirmation_then_complete_order(monkeypatch):
    state=setup_confirmation_db(monkeypatch)
    approval=confirm_order(ConfirmationApproval(confirmation_id=state["confirmation"]["id"]),user=state["user"])
    assert approval["confirmation_recorded"] and not approval["requires_second_confirmation"]
    result=place_order(Place(confirmation_id=state["confirmation"]["id"]),user=state["user"])
    assert result["order_id"]=="order-1" and result["status"]=="PLACED"
    assert state["confirmation"]["used_at"] is not None and state["cart"]["status"]=="checked_out"

def test_hinglish_explicit_confirmation_words():
    from backend.app.agent import _explicit_answer
    assert _explicit_answer("haan ji") is True
    assert _explicit_answer("order kar do") is True
    assert _explicit_answer("nahi") is False
    assert _explicit_answer("mat karo") is False
    assert _explicit_answer("haan, maybe") is None

def test_unrecognized_confirmation_model_failure_fails_closed(monkeypatch):
    from backend.app import agent
    async def fail(*args): raise RuntimeError("model unavailable")
    monkeypatch.setattr(agent,"_understand_answer",fail)
    pending={"confirmation_id":"00000000-0000-0000-0000-000000000123","total":2400,"second":True,"stage":"first","user_profile":{"id":"user-a","diet":"veg","allergens":[],"default_budget":5000}}
    convo=agent.Conversation(pending=pending)
    result=asyncio.run(agent._confirm_pending(convo,"token","sounds good, go ahead"))
    assert "couldn’t safely interpret" in result["reply"]
    assert convo.pending is pending
    assert result["tool_calls"]==0

def test_history_trim_keeps_function_call_turns_complete():
    from google.genai import types
    from backend.app.agent import _trim_history
    history=[]
    for index in range(5):
        history.extend([
            types.Content(role="user",parts=[types.Part(text=f"turn-{index}")]),
            types.Content(role="model",parts=[types.Part(function_call=types.FunctionCall(name="view_cart",args={}))]),
            types.Content(role="user",parts=[types.Part(function_response=types.FunctionResponse(name="view_cart",response={"result":{}}))]),
            types.Content(role="model",parts=[types.Part(text="done")]),
        ])
    trimmed=_trim_history(history)
    assert len(trimmed)==16
    assert trimmed[0].parts[0].text=="turn-1"
    assert trimmed[1].parts[0].function_call.name=="view_cart"
    assert trimmed[2].parts[0].function_response.name=="view_cart"

def test_chat_request_rejects_unknown_language_mode():
    from backend.app.main import ChatRequest
    with pytest.raises(Exception): ChatRequest(message="hi",language="hinglish-ish")
