import pytest
import asyncio
from datetime import datetime, timedelta, timezone
from uuid import UUID
from contextlib import contextmanager, asynccontextmanager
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

def test_mcp_has_exact_nine_tool_definitions():
    from backend.mcp_server.server import mcp
    names={tool.name for tool in mcp._tool_manager.list_tools()}
    assert names=={"search_restaurants","get_menu","add_to_cart","remove_from_cart","view_cart","preview_order","place_order","track_order","cancel_order"}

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
    for function_name in ("menu_api","add_api","remove_api","cart_api","preview_api","place_api","track_api","cancel_api"):
        monkeypatch.setattr(server,function_name,lambda *args,**kwargs:{"caller":kwargs.get("user",{}).get("id","user-a"),"operation":function_name})

    async def protocol_roundtrip():
        transport=httpx.ASGITransport(app=server.app)
        async with server.app.router.lifespan_context(server.app):
            async with httpx.AsyncClient(transport=transport,base_url="http://localhost",headers={"Authorization":"Bearer test-token"}) as http:
                async with streamable_http_client("http://localhost/mcp",http_client=http) as (read,write,_):
                    async with ClientSession(read,write) as session:
                        await session.initialize()
                        tools=(await session.list_tools()).tools
                        assert len(tools)==9
                        place_tool=next(t for t in tools if t.name=="place_order")
                        assert set(place_tool.inputSchema["properties"])=={"confirmation_id"}
                        result=await session.call_tool("search_restaurants",{})
                        assert not result.isError
                        assert "user-a" in result.content[0].text
                        cases=[("get_menu",{"restaurant_id":"R001"}),("add_to_cart",{"dish_id":"D0001","quantity":1}),("remove_from_cart",{"dish_id":"D0001"}),("view_cart",{}),("preview_order",{}),("place_order",{"confirmation_id":"00000000-0000-0000-0000-000000000001"}),("track_order",{"order_id":"00000000-0000-0000-0000-000000000001"}),("cancel_order",{"order_id":"00000000-0000-0000-0000-000000000001"})]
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

@pytest.mark.parametrize("address",[None,"","   ","\t \n"])
def test_preview_rejects_missing_or_blank_delivery_address_before_db(monkeypatch,address):
    from backend.app import main
    monkeypatch.setattr(main,"db",lambda:pytest.fail("preview must reject before inserting a confirmation"))
    with pytest.raises(Exception) as exc:
        main.preview_order(user={"id":"user-a","address":address})
    assert exc.value.status_code==422
    assert "delivery address" in exc.value.detail.lower()

def test_preview_accepts_saved_address_and_creates_confirmation(monkeypatch):
    import backend.app.main as main
    confirmation_id=UUID("00000000-0000-0000-0000-000000000456")
    cart={"id":"cart-a","updated_at":datetime.now(timezone.utc),"restaurant_id":"R001"}
    class Cursor:
        row=None
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def execute(self,sql,args=()):
            if "SELECT EXISTS(SELECT 1 FROM group_orders" in sql: self.row={"exists":False}
            elif "INSERT INTO order_confirmations" in sql: self.row={"id":confirmation_id}
            else: raise AssertionError("Unexpected preview SQL: "+sql)
        def fetchone(self): return self.row
    class Connection:
        def cursor(self): return Cursor()
    @contextmanager
    def fake_db(): yield Connection()
    monkeypatch.setattr(main,"db",fake_db)
    monkeypatch.setattr(main,"current_cart",lambda *args:cart)
    monkeypatch.setattr(main,"validate_cart",lambda *args,**kwargs:([{"dish_id":"D1"}],Decimal("250.00")))
    monkeypatch.setattr(main,"cart_result",lambda *args:{"items":[{"dish_id":"D1"}],"total":250})
    monkeypatch.setattr(main,"eta_minutes",lambda *args:20)
    result=main.preview_order(user={"id":"user-a","address":"  10 Test Road  "})
    assert result["confirmation_id"]==str(confirmation_id)
    assert result["items"]==[{"dish_id":"D1"}]

def test_failed_and_successful_placement_keep_then_clear_pending(monkeypatch):
    from backend.app import agent
    pending={"confirmation_id":"00000000-0000-0000-0000-000000000123","total":2400,"second":True,"stage":"second","approved":True,"user_profile":{"id":"user-a","diet":"veg","allergens":[],"default_budget":5000}}
    convo=agent.Conversation(pending=pending)
    monkeypatch.setattr(agent,"_mcp_call",lambda *args:{"error":True,"message":"confirmation expired"})
    failed=asyncio.run(agent._confirm_pending(convo,"token","confirm"))
    assert failed["tool_calls"]==1 and convo.pending is pending
    async def placed(*args): return {"order_id":"order-a","status":"PLACED"}
    monkeypatch.setattr(agent,"_mcp_call",placed)
    succeeded=asyncio.run(agent._confirm_pending(convo,"token","confirm"))
    assert succeeded["order_result"]["order_id"]=="order-a" and convo.pending is None

def test_intent_scopes_keep_selection_read_and_checkout_separate():
    from backend.app.agent import _tool_allowed
    assert _tool_allowed("discover","search_restaurants",False)
    assert _tool_allowed("discover","get_menu",False)
    assert not _tool_allowed("discover","add_to_cart",False)
    assert not _tool_allowed("discover","preview_order",False)
    assert _tool_allowed("cart_read","view_cart",False)
    assert not _tool_allowed("cart_read","add_to_cart",False)
    assert _tool_allowed("cart_change","add_to_cart",False)
    assert not _tool_allowed("cart_change","preview_order",False)
    assert _tool_allowed("checkout","preview_order",False)
    assert not _tool_allowed("cart_read","place_order",True)
    assert not _tool_allowed("checkout","preview_order",True)

def install_fake_agent_runtime(monkeypatch,responses,mcp_call):
    from types import SimpleNamespace
    from google.genai import types
    from backend.app import agent
    class Context:
        def __init__(self,value): self.value=value
        async def __aenter__(self): return self.value
        async def __aexit__(self,*args): pass
    class FakeHttp: pass
    class FakeSession:
        def __init__(self,*args): pass
        async def __aenter__(self): return self
        async def __aexit__(self,*args): pass
        async def initialize(self): pass
        async def list_tools(self):
            tools=[SimpleNamespace(name=name,description=name,inputSchema={"type":"object","properties":{}}) for name in ("search_restaurants","get_menu","add_to_cart","remove_from_cart","view_cart","preview_order","place_order","track_order","cancel_order")]
            return SimpleNamespace(tools=tools)
    @asynccontextmanager
    async def fake_stream(*args,**kwargs): yield (None,None,None)
    class FakeModels:
        def __init__(self): self.configs=[]
        async def generate_content(self,**kwargs):
            self.configs.append(kwargs["config"])
            return responses.pop(0)
    models=FakeModels()
    class FakeClient:
        def __init__(self): self.aio=SimpleNamespace(models=models)
    monkeypatch.setenv("GEMINI_API_KEY","test-key")
    monkeypatch.setattr(agent.httpx,"AsyncClient",lambda **kwargs:Context(FakeHttp()))
    monkeypatch.setattr(agent,"streamable_http_client",fake_stream)
    monkeypatch.setattr(agent,"ClientSession",FakeSession)
    monkeypatch.setattr(agent.genai,"Client",lambda **kwargs:FakeClient())
    monkeypatch.setattr(agent,"_mcp_call",mcp_call)
    async def classify(*args): return "cart_change"
    monkeypatch.setattr(agent,"_classify_intent",classify)
    return agent,models

def test_three_tool_limit_returns_every_function_response_then_synthesizes(monkeypatch):
    from types import SimpleNamespace
    from google.genai import types
    from uuid import uuid4
    calls=[]
    call_parts=[types.Part(function_call=types.FunctionCall(name=name,args=args)) for name,args in [
        ("search_restaurants",{}),("get_menu",{"restaurant_id":"R1"}),
        ("view_cart",{}),("add_to_cart",{"dish_id":"D1","quantity":1}),
    ]]
    responses=[
        SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model",parts=call_parts))],usage_metadata=None),
        SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model",parts=[types.Part(text="Here are the results; the cart was not changed.")]))],usage_metadata=None),
    ]
    async def mcp(token,name,args): calls.append(name); return {"result":name}
    agent,models=install_fake_agent_runtime(monkeypatch,responses,mcp)
    user={"id":"agent-cap-user","city":"Pune","address":"10 Road","diet":"veg","allergens":[],"default_budget":1000}
    result=asyncio.run(agent.run_turn(user,"token","add the item after checking it",str(uuid4())))
    assert calls==["search_restaurants","get_menu","view_cart"]
    assert result["reply"]=="Here are the results; the cart was not changed."
    assert result["tool_calls"]==3
    assert len(models.configs)==2 and models.configs[-1].tools==[]
    assert '"has_delivery_address": true' in models.configs[0].system_instruction
    assert "10 Road" not in models.configs[0].system_instruction
    response_content=next(content for content in agent._conversations[(user["id"],result["conversation_id"])].history if any(getattr(part,"function_response",None) for part in content.parts))
    assert [part.function_response.name for part in response_content.parts]==["search_restaurants","get_menu","view_cart","add_to_cart"]

def test_unsaved_delivery_address_is_reported_without_sending_address(monkeypatch):
    from types import SimpleNamespace
    from google.genai import types
    from uuid import uuid4
    responses=[SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model",parts=[types.Part(text="Add an address in Profile before checkout.")]))],usage_metadata=None)]
    async def mcp(*args): pytest.fail("general address help must not call commerce tools")
    agent,models=install_fake_agent_runtime(monkeypatch,responses,mcp)
    async def other(*args): return "other"
    monkeypatch.setattr(agent,"_classify_intent",other)
    user={"id":"no-address-user","city":"Pune","address":" \t ","diet":"veg","allergens":[],"default_budget":1000}
    asyncio.run(agent.run_turn(user,"token","How do I set my address?",str(uuid4())))
    system=models.configs[0].system_instruction
    assert '"has_delivery_address": false' in system
    assert "Pune" in system and '"address"' not in system

def test_selection_only_intent_blocks_add_even_if_model_requests_it(monkeypatch):
    from types import SimpleNamespace
    from google.genai import types
    from uuid import uuid4
    executed=[]
    responses=[
        SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model",parts=[types.Part(function_call=types.FunctionCall(name="add_to_cart",args={"dish_id":"D1","quantity":1}))]))],usage_metadata=None),
        SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model",parts=[types.Part(text="The cheapest option is Dish One. I have not added it.")]))],usage_metadata=None),
    ]
    async def mcp(*args): executed.append(args); return {"items":[]}
    agent,_=install_fake_agent_runtime(monkeypatch,responses,mcp)
    async def discover(*args): return "discover"
    monkeypatch.setattr(agent,"_classify_intent",discover)
    user={"id":"intent-user","city":"Pune","address":"10 Road","diet":"veg","allergens":[],"default_budget":1000}
    result=asyncio.run(agent.run_turn(user,"token","choose the cheapest one",str(uuid4())))
    assert not executed
    assert "have not added" in result["reply"]

@pytest.mark.parametrize("tool_name,args",[("add_to_cart",{"dish_id":"D1","quantity":1}),("remove_from_cart",{"dish_id":"D1"})])
def test_explicit_cart_change_runs_and_invalidates_pending_preview(monkeypatch,tool_name,args):
    from types import SimpleNamespace
    from google.genai import types
    from uuid import uuid4
    executed=[]
    responses=[
        SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model",parts=[types.Part(function_call=types.FunctionCall(name=tool_name,args=args))]))],usage_metadata=None),
        SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model",parts=[types.Part(text="Added the dish to your cart. The old preview is no longer active.")]))],usage_metadata=None),
    ]
    async def mcp(token,name,args): executed.append(name); return {"items":[{"dish_id":"D1"}]}
    agent,_=install_fake_agent_runtime(monkeypatch,responses,mcp)
    user={"id":"pending-edit-user","city":"Pune","address":"10 Road","diet":"veg","allergens":[],"default_budget":1000}
    cid=str(uuid4())
    pending={"confirmation_id":"00000000-0000-0000-0000-000000000123","total":400,"second":False,"stage":"first","user_profile":{"id":user["id"],"diet":"veg","allergens":[],"default_budget":1000}}
    agent._conversations[(user["id"],cid)]=agent.Conversation(pending=pending)
    result=asyncio.run(agent.run_turn(user,"token","add that dish to my cart",cid))
    assert executed==[tool_name]
    assert agent._conversations[(user["id"],cid)].pending is None
    assert "Added" in result["reply"]

def test_pending_checkout_allows_informational_cart_request(monkeypatch):
    from types import SimpleNamespace
    from google.genai import types
    from uuid import uuid4
    executed=[]
    responses=[
        SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model",parts=[types.Part(function_call=types.FunctionCall(name="view_cart",args={}))]))],usage_metadata=None),
        SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model",parts=[types.Part(text="Your cart has one dish.")]))],usage_metadata=None),
    ]
    async def mcp(token,name,args): executed.append(name); return {"items":[{"dish_id":"D1"}]}
    agent,_=install_fake_agent_runtime(monkeypatch,responses,mcp)
    async def cart_read(*args): return "cart_read"
    monkeypatch.setattr(agent,"_classify_intent",cart_read)
    user={"id":"pending-info-user","city":"Pune","address":"10 Road","diet":"veg","allergens":[],"default_budget":1000}
    cid=str(uuid4())
    pending={"confirmation_id":"00000000-0000-0000-0000-000000000123","total":400,"second":False,"stage":"first","user_profile":{"id":user["id"],"diet":"veg","allergens":[],"default_budget":1000}}
    agent._conversations[(user["id"],cid)]=agent.Conversation(pending=pending)
    result=asyncio.run(agent.run_turn(user,"token","show my cart",cid))
    assert executed==["view_cart"]
    assert agent._conversations[(user["id"],cid)].pending is pending
    assert result["reply"]=="Your cart has one dish."

def test_explicit_checkout_intent_creates_pending_preview(monkeypatch):
    from types import SimpleNamespace
    from google.genai import types
    from uuid import uuid4
    executed=[]
    responses=[SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model",parts=[types.Part(function_call=types.FunctionCall(name="preview_order",args={}))]))],usage_metadata=None)]
    async def mcp(token,name,args):
        executed.append(name)
        return {"confirmation_id":"00000000-0000-0000-0000-000000000123","total":400,"items":[{"dish_id":"D1"}],"eta_minutes":20,"requires_second_confirmation":False}
    agent,_=install_fake_agent_runtime(monkeypatch,responses,mcp)
    async def checkout(*args): return "checkout"
    monkeypatch.setattr(agent,"_classify_intent",checkout)
    user={"id":"checkout-intent-user","city":"Pune","address":"10 Road","diet":"veg","allergens":[],"default_budget":1000}
    cid=str(uuid4())
    result=asyncio.run(agent.run_turn(user,"token","proceed to checkout",cid))
    assert executed==["preview_order"]
    assert agent._conversations[(user["id"],cid)].pending["confirmation_id"]=="00000000-0000-0000-0000-000000000123"
    assert "No order has been placed" in result["reply"]

def test_informational_pending_turn_preserves_checkout(monkeypatch):
    from backend.app import agent
    pending={"confirmation_id":"00000000-0000-0000-0000-000000000123","total":500,"second":False,"stage":"first","user_profile":{"id":"user-a","diet":"veg","allergens":[],"default_budget":5000}}
    convo=agent.Conversation(pending=pending)
    async def read_only(*args): return "cart_read"
    monkeypatch.setattr(agent,"_classify_intent",read_only)
    intent=asyncio.run(agent._intent_for_turn("show my cart",True,"key"))
    assert intent=="cart_read" and convo.pending is pending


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
    monkeypatch.setattr(agent,"_classify_intent",fail)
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
