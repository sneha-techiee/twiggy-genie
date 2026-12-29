"""Twiggy Genie REST API. Dataset descriptions are returned as data only."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib, hmac, math, os, secrets
from typing import Literal
from uuid import UUID
import logging
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from psycopg.rows import dict_row
from dotenv import load_dotenv
from backend.app.db import get_connection
logger = logging.getLogger(__name__)
load_dotenv()
app = FastAPI(title="Twiggy Genie API", version="1.0.0")
frontend_origins=[origin.strip() for origin in os.getenv("FRONTEND_ORIGINS","http://localhost:5173,http://127.0.0.1:5173").split(",") if origin.strip()]
app.add_middleware(CORSMiddleware,allow_origins=frontend_origins,allow_credentials=False,allow_methods=["GET","POST","PATCH","DELETE","OPTIONS"],allow_headers=["Authorization","Content-Type"])
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]

@contextmanager
def db():
    conn = get_connection()
    try:
        conn.row_factory = dict_row
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally: conn.close()

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    value = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return "scrypt$" + salt.hex() + "$" + value.hex()

def check_password(password, encoded):
    try:
        _, salt, expected = encoded.split("$")
        actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError): return False

def token_hash(token): return hashlib.sha256(token.encode()).hexdigest()

def user_from_token(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required")
    token = authorization[7:].strip()
    if not token: raise HTTPException(401, "Invalid token")
    with db() as conn, conn.cursor() as cur:
        cur.execute("""SELECT u.* FROM user_sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=%s AND s.revoked_at IS NULL AND s.expires_at>now()""", (token_hash(token),))
        user = cur.fetchone()
        if not user: raise HTTPException(401, "Invalid or expired token")
        cur.execute("SELECT allergen FROM user_allergens WHERE user_id=%s ORDER BY allergen", (user["id"],))
        user["allergens"] = [r["allergen"] for r in cur.fetchall()]
        return user

class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    diet: Diet = "veg"
    allergens: list[str] = Field(default_factory=list, max_length=40)
    city: str = Field(min_length=1, max_length=100)
    budget: float = Field(default=500, ge=0, le=100000)
    name: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=254)
    address: str | None = Field(default=None, max_length=500)
    delivery_lat: float | None = Field(default=None, ge=-90, le=90)
    delivery_lng: float | None = Field(default=None, ge=-180, le=180)

class ProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    diet: Diet | None = None
    allergens: list[str] | None = Field(default=None, max_length=40)
    city: str | None = Field(default=None, min_length=1, max_length=100)
    budget: float | None = Field(default=None, ge=0, le=100000)
    name: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=254)
    address: str | None = Field(default=None, max_length=500)
    delivery_lat: float | None = Field(default=None, ge=-90, le=90)
    delivery_lng: float | None = Field(default=None, ge=-180, le=180)

class Signup(Profile):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=10, max_length=256)
    name: str = Field(min_length=1, max_length=120)

class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str
    password: str

class CartItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dish_id: str = Field(min_length=1, max_length=10)
    quantity: int = Field(ge=1, le=99)
    max_total: float | None = Field(default=None,ge=0,le=100000)

class Quantity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quantity: int = Field(ge=1, le=99)
    max_total: float | None = Field(default=None,ge=0,le=100000)

class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_total: float | None = Field(default=None,ge=0,le=100000)

class Place(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation_id: UUID

class ConfirmationApproval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation_id: UUID
    second_confirmation: bool = False

class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1,max_length=4000)
    conversation_id: UUID | None = None
    language: Literal["auto", "en", "hinglish"] = "auto"

class GroupCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)

class GroupJoin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    invite_token: str = Field(min_length=20, max_length=128)
    name: str = Field(min_length=1, max_length=80)

class GroupAddItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    member_token: str = Field(min_length=20, max_length=128)
    dish_id: str = Field(min_length=1, max_length=10)
    quantity: int = Field(ge=1, le=20)

def diet_ok(user, dish):
    if set(dish["allergens"]) & set(user["allergens"]): return False
    if user["diet"] == "jain": return dish["veg_type"] == "veg" and dish["jain_friendly"]
    if user["diet"] == "veg": return dish["veg_type"] == "veg"
    if user["diet"] == "eggetarian": return dish["veg_type"] in ("veg", "egg")
    return True

def effective_budget(user,requested=None):
    return min(user["default_budget"],requested) if requested is not None else user["default_budget"]

def require_dish(cur, user, dish_id):
    cur.execute("SELECT d.*,r.is_open,r.name AS restaurant_name,r.city FROM dishes d JOIN restaurants r ON r.id=d.restaurant_id WHERE d.id=%s", (dish_id,))
    dish = cur.fetchone()
    if not dish: raise HTTPException(404, "Dish not found")
    if not diet_ok(user, dish): raise HTTPException(422, "Dish violates the user's diet or allergen restrictions")
    return dish

def _group(cur, invite_token, *, lock=False, writes=False):
    suffix = " FOR UPDATE" if lock else ""
    cur.execute("SELECT g.*,u.name AS host_name,u.city,u.diet,u.default_budget FROM group_orders g JOIN users u ON u.id=g.owner_user_id WHERE g.invite_hash=%s"+suffix,(token_hash(invite_token),))
    group=cur.fetchone()
    if not group: raise HTTPException(404,"Group order not found")
    if group["expires_at"]<=datetime.now(timezone.utc): raise HTTPException(410,"Group order expired")
    if writes and group["status"]!="open": raise HTTPException(409,"Group order is closed")
    cur.execute("SELECT allergen FROM user_allergens WHERE user_id=%s ORDER BY allergen",(group["owner_user_id"],))
    group["allergens"]=[r["allergen"] for r in cur.fetchall()]
    return group

def _group_cart(cur, group):
    cur.execute("SELECT ci.dish_id,ci.restaurant_id,d.name,d.veg_type,d.allergens,d.jain_friendly,ci.quantity,ci.unit_price,(ci.quantity*ci.unit_price)::numeric(10,2) AS line_total FROM cart_items ci JOIN dishes d ON d.id=ci.dish_id WHERE ci.cart_id=%s ORDER BY d.name",(group["cart_id"],))
    items=cur.fetchall()
    cur.execute("SELECT m.name,gi.dish_id,d.name AS dish_name,gi.quantity FROM group_order_items gi JOIN group_order_members m ON m.id=gi.member_id JOIN dishes d ON d.id=gi.dish_id WHERE gi.group_id=%s ORDER BY gi.created_at",(group["id"],))
    contributions=cur.fetchall()
    total=sum((i["line_total"] for i in items),start=0)
    return {"status":group["status"],"host_name":group["host_name"],"restaurant_id":group["restaurant_id"],"items":items,"contributions":contributions,"total":total,"expires_at":group["expires_at"].isoformat()}

def current_cart(cur, user_id, create=True):
    # Serialize cart creation/update per account so concurrent first adds cannot
    # race the partial unique active-cart index into an avoidable 500 response.
    cur.execute("SELECT id FROM users WHERE id=%s FOR UPDATE", (user_id,))
    if not cur.fetchone(): raise HTTPException(401,"User no longer exists")
    cur.execute("SELECT * FROM carts WHERE user_id=%s AND status='active' FOR UPDATE", (user_id,))
    cart = cur.fetchone()
    if cart is None and create:
        cur.execute("INSERT INTO carts(user_id) VALUES(%s) RETURNING *", (user_id,)); cart=cur.fetchone()
    return cart

def cart_result(cur, cart):
    cur.execute("SELECT ci.dish_id,ci.restaurant_id,d.name,d.veg_type,d.allergens,d.jain_friendly,ci.quantity,ci.unit_price,(ci.quantity*ci.unit_price)::numeric(10,2) AS line_total FROM cart_items ci JOIN dishes d ON d.id=ci.dish_id WHERE ci.cart_id=%s ORDER BY d.name", (cart["id"],))
    items=cur.fetchall(); subtotal=sum((x["line_total"] for x in items), start=0)
    return {"cart_id":str(cart["id"]),"restaurant_id":cart["restaurant_id"],"items":items,"subtotal":subtotal,"total":subtotal}

def validate_cart(cur, user, cart, requested_budget=None):
    if not cart: raise HTTPException(409,"Cart is empty")
    cur.execute("SELECT r.is_open FROM restaurants r WHERE r.id=%s", (cart["restaurant_id"],)); restaurant=cur.fetchone()
    if not restaurant or not restaurant["is_open"]: raise HTTPException(409,"Restaurant is closed")
    cur.execute("SELECT ci.*,d.name,d.veg_type,d.allergens,d.jain_friendly,d.price,d.prep_minutes FROM cart_items ci JOIN dishes d ON d.id=ci.dish_id WHERE ci.cart_id=%s ORDER BY ci.dish_id FOR UPDATE OF ci", (cart["id"],))
    items=cur.fetchall()
    if not items: raise HTTPException(409,"Cart is empty")
    for item in items:
        if not diet_ok(user,item): raise HTTPException(422,"Cart violates diet or allergen restrictions")
        if item["unit_price"] != item["price"]: raise HTTPException(409,"Menu price changed; update the cart and preview again")
    total=sum((i["unit_price"]*i["quantity"] for i in items), start=0)
    if total > effective_budget(user,requested_budget): raise HTTPException(422,"Cart total exceeds the user's budget limit")
    return items, total

def eta_minutes(cur, restaurant_id, user):
    cur.execute("SELECT lat,lng FROM restaurants WHERE id=%s",(restaurant_id,)); r=cur.fetchone()
    cur.execute("SELECT max(d.prep_minutes) AS prep FROM cart_items ci JOIN dishes d ON d.id=ci.dish_id WHERE ci.restaurant_id=%s",(restaurant_id,)); prep=cur.fetchone()["prep"] or 0
    if not r or user.get("delivery_lat") is None: return None
    travel=0
    if user.get("delivery_lat") is not None:
        lat1,lat2=math.radians(r["lat"]),math.radians(user["delivery_lat"]); dl=lat2-lat1; dn=math.radians(user["delivery_lng"]-r["lng"])
        a=math.sin(dl/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin(dn/2)**2
        km=6371*2*math.asin(math.sqrt(a)); travel=math.ceil(km/20*60)
    return prep+travel

@app.get("/health")
def health(): return {"status":"ok"}

@app.post("/api/auth/signup", status_code=201)
def signup(body: Signup):
    with db() as conn, conn.cursor() as cur:
        try:
            cur.execute("INSERT INTO users(name,email,password_hash,city,address,diet,default_budget,delivery_lat,delivery_lng) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id", (body.name,body.email.lower(),hash_password(body.password),body.city,body.address,body.diet,body.budget,body.delivery_lat,body.delivery_lng))
            uid=cur.fetchone()["id"]
            cur.executemany("INSERT INTO user_allergens(user_id,allergen) VALUES(%s,%s) ON CONFLICT DO NOTHING", [(uid,a.strip().lower()) for a in body.allergens if a.strip()])
        except Exception as e:
            if getattr(e,"sqlstate",None)=="23505": raise HTTPException(409,"Email already registered")
            raise
    return {"user_id":str(uid),"email":body.email.lower()}

def issue_session(user_id):
    raw=secrets.token_urlsafe(32); expires=datetime.now(timezone.utc)+timedelta(days=7)
    with db() as conn, conn.cursor() as cur: cur.execute("INSERT INTO user_sessions(user_id,token_hash,expires_at) VALUES(%s,%s,%s)",(user_id,token_hash(raw),expires))
    return {"token":raw,"expires_at":expires.isoformat()}

@app.post("/api/auth/login")
def login(body: Login):
    with db() as conn, conn.cursor() as cur: cur.execute("SELECT id,password_hash FROM users WHERE email=%s",(body.email.lower(),)); u=cur.fetchone()
    if not u or not u["password_hash"] or not check_password(body.password,u["password_hash"]): raise HTTPException(401,"Invalid email or password")
    return issue_session(u["id"])

@app.post("/api/eval/token")
def eval_token(body: Profile):
    raw=secrets.token_urlsafe(32); expires=datetime.now(timezone.utc)+timedelta(days=7)
    with db() as conn, conn.cursor() as cur:
        cur.execute("INSERT INTO users(name,city,diet,default_budget,delivery_lat,delivery_lng) VALUES('Evaluation user',%s,%s,%s,%s,%s) RETURNING id",(body.city,body.diet,body.budget,body.delivery_lat,body.delivery_lng)); uid=cur.fetchone()["id"]
        cur.executemany("INSERT INTO user_allergens(user_id,allergen) VALUES(%s,%s)",[(uid,a.strip().lower()) for a in body.allergens if a.strip()])
        cur.execute("INSERT INTO user_sessions(user_id,token_hash,expires_at) VALUES(%s,%s,%s)",(uid,token_hash(raw),expires))
    return {"token":raw}

@app.post("/api/auth/logout")
def logout(user=Depends(user_from_token), authorization: str=Header()):
    with db() as conn, conn.cursor() as cur: cur.execute("UPDATE user_sessions SET revoked_at=now() WHERE token_hash=%s AND user_id=%s",(token_hash(authorization[7:].strip()),user["id"]))
    return {"revoked":True}

@app.get("/api/profile")
def profile(user=Depends(user_from_token)):
    return {k:user.get(k) for k in ("id","name","email","city","address","diet","default_budget","delivery_lat","delivery_lng","allergens")}

@app.patch("/api/profile")
def update_profile(body: ProfilePatch,user=Depends(user_from_token)):
    values=body.model_dump(exclude_unset=True)
    if not values: raise HTTPException(422,"Provide at least one profile field")
    if any(values.get(key) is None for key in ("city","diet","budget") if key in values):
        raise HTTPException(422,"City, diet, and budget cannot be null")
    if ("delivery_lat" in values) != ("delivery_lng" in values):
        raise HTTPException(422,"Provide delivery_lat and delivery_lng together")
    columns={"city":"city","address":"address","diet":"diet","budget":"default_budget","delivery_lat":"delivery_lat","delivery_lng":"delivery_lng","name":"name","email":"email"}
    with db() as conn, conn.cursor() as cur:
        fields=[k for k in values if k in columns]
        if fields:
            assignments=", ".join(f"{columns[k]}=%s" for k in fields)
            args=[values[k].lower() if k=="email" and values[k] else values[k] for k in fields]
            args.append(user["id"])
            try: cur.execute(f"UPDATE users SET {assignments} WHERE id=%s",args)
            except Exception as e:
                if getattr(e,"sqlstate",None)=="23505": raise HTTPException(409,"Email already registered")
                raise
        if "allergens" in values:
            cur.execute("DELETE FROM user_allergens WHERE user_id=%s",(user["id"],))
            cur.executemany("INSERT INTO user_allergens(user_id,allergen) VALUES(%s,%s)",[(user["id"],a.strip().lower()) for a in values["allergens"] if a.strip()])
    return {"updated":True}

@app.get("/api/restaurants")
def search_restaurants(city: str|None=None,cuisine: str|None=None,min_rating: float|None=Query(None,ge=0,le=5),price_band: int|None=Query(None,ge=1,le=4),open_now: bool|None=None,veg_only: bool=False,jain: bool=False,max_eta: int|None=Query(None,ge=1,le=1000),max_dish_price: float|None=Query(None,ge=0,le=100000),user=Depends(user_from_token)):
    city=city or user["city"]
    sql="""SELECT r.* FROM restaurants r WHERE lower(r.city)=lower(%s) AND (%s::text IS NULL OR r.cuisine ILIKE %s) AND (%s::numeric IS NULL OR r.rating >= %s) AND (%s::integer IS NULL OR r.price_band=%s) AND (%s::boolean IS NULL OR r.is_open=%s) AND (%s IS FALSE OR EXISTS(SELECT 1 FROM dishes d WHERE d.restaurant_id=r.id AND d.veg_type='veg' AND (cardinality(%s::text[])=0 OR NOT d.allergens && %s::text[]))) AND (%s IS FALSE OR EXISTS(SELECT 1 FROM dishes d WHERE d.restaurant_id=r.id AND d.veg_type='veg' AND d.jain_friendly AND (cardinality(%s::text[])=0 OR NOT d.allergens && %s::text[]))) ORDER BY r.rating DESC NULLS LAST,r.name"""
    args=(city,cuisine,f"%{cuisine}%" if cuisine else None,min_rating,min_rating,price_band,price_band,open_now,open_now,veg_only,user["allergens"],user["allergens"],jain,user["allergens"],user["allergens"])
    with db() as conn, conn.cursor() as cur:
        cur.execute(sql,args); rows=cur.fetchall()
        filtered=[]
        for r in rows:
            cur.execute("SELECT veg_type,jain_friendly,allergens,price,prep_minutes FROM dishes WHERE restaurant_id=%s",(r["id"],)); dishes=cur.fetchall()
            eligible=[d for d in dishes if diet_ok(user,d) and (not veg_only or d["veg_type"]=="veg") and (not jain or (d["veg_type"]=="veg" and d["jain_friendly"])) and d["price"]<=effective_budget(user,max_dish_price)]
            if not eligible: continue
            # ETA includes the slowest compatible dish's prep plus travel when coordinates are known.
            prep=max(d["prep_minutes"] for d in eligible)
            r["eta_minutes"]=None
            if user["delivery_lat"] is not None:
                la,lb=math.radians(r["lat"]),math.radians(user["delivery_lat"]); dlat=lb-la; dlng=math.radians(user["delivery_lng"]-r["lng"]); a=math.sin(dlat/2)**2+math.cos(la)*math.cos(lb)*math.sin(dlng/2)**2; travel=math.ceil(6371*2*math.asin(math.sqrt(a))/20*60)
                r["eta_minutes"]=(prep or 0)+travel
            if max_eta is None or (r["eta_minutes"] is not None and r["eta_minutes"]<=max_eta): filtered.append(r)
        rows=filtered
    return rows

@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str,user=Depends(user_from_token)):
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT id,name,city,cuisine,is_open FROM restaurants WHERE id=%s",(restaurant_id,)); restaurant=cur.fetchone()
        if not restaurant: raise HTTPException(404,"Restaurant not found")
        cur.execute("SELECT id,restaurant_id,name,veg_type,jain_friendly,spice_level,allergens,price,prep_minutes,rating FROM dishes WHERE restaurant_id=%s ORDER BY name",(restaurant_id,)); dishes=cur.fetchall()
    for d in dishes: d["available_for_user"]=diet_ok(user,d)
    return {"restaurant":restaurant,"dishes":dishes}

@app.post("/api/group-orders",status_code=201)
def create_group_order(body: GroupCreate,user=Depends(user_from_token)):
    invite=secrets.token_urlsafe(32)
    with db() as conn,conn.cursor() as cur:
        cart=current_cart(cur,user["id"])
        cur.execute("UPDATE group_orders SET status='closed' WHERE cart_id=%s AND status='open' AND expires_at<=now()",(cart["id"],))
        cur.execute("SELECT EXISTS(SELECT 1 FROM cart_items WHERE cart_id=%s)",(cart["id"],))
        if cur.fetchone()["exists"]: raise HTTPException(409,"Start a group order from an empty cart")
        cur.execute("INSERT INTO group_orders(owner_user_id,cart_id,invite_hash,expires_at) VALUES(%s,%s,%s,now()+interval '24 hours') RETURNING id,expires_at",(user["id"],cart["id"],token_hash(invite)))
        group=cur.fetchone()
        return {"group_id":str(group["id"]),"invite_token":invite,"expires_at":group["expires_at"].isoformat()}

@app.get("/api/group-orders/{invite_token}")
def get_group_order(invite_token:str):
    with db() as conn,conn.cursor() as cur:
        group=_group(cur,invite_token)
        return _group_cart(cur,group)

@app.post("/api/group-orders/join",status_code=201)
def join_group_order(body:GroupJoin):
    member_token=secrets.token_urlsafe(32)
    with db() as conn,conn.cursor() as cur:
        group=_group(cur,body.invite_token,lock=True,writes=True)
        cur.execute("INSERT INTO group_order_members(group_id,name,token_hash) VALUES(%s,%s,%s) RETURNING id",(group["id"],body.name.strip(),token_hash(member_token)))
        return {"member_token":member_token,"member_id":str(cur.fetchone()["id"]),"group":_group_cart(cur,group)}

@app.get("/api/group-orders/{invite_token}/restaurants")
def group_restaurants(invite_token:str,cuisine:str|None=None):
    with db() as conn,conn.cursor() as cur:
        group=_group(cur,invite_token)
        if group["restaurant_id"]:
            cur.execute("SELECT * FROM restaurants WHERE id=%s AND is_open=true",(group["restaurant_id"],))
            row=cur.fetchone(); return [row] if row else []
        cur.execute("SELECT r.* FROM restaurants r WHERE lower(r.city)=lower(%s) AND r.is_open=true AND (%s::text IS NULL OR r.cuisine ILIKE %s) ORDER BY r.rating DESC NULLS LAST,r.name",(group["city"],cuisine,f"%{cuisine}%" if cuisine else None))
        return cur.fetchall()

@app.get("/api/group-orders/{invite_token}/restaurants/{restaurant_id}/menu")
def group_menu(invite_token:str,restaurant_id:str):
    with db() as conn,conn.cursor() as cur:
        group=_group(cur,invite_token)
        if group["restaurant_id"] and group["restaurant_id"]!=restaurant_id: raise HTTPException(409,"Group order already selected another restaurant")
        cur.execute("SELECT id,name,city,cuisine,is_open FROM restaurants WHERE id=%s",(restaurant_id,)); restaurant=cur.fetchone()
        if not restaurant: raise HTTPException(404,"Restaurant not found")
        cur.execute("SELECT id,restaurant_id,name,veg_type,jain_friendly,spice_level,allergens,price,prep_minutes,rating FROM dishes WHERE restaurant_id=%s ORDER BY name",(restaurant_id,)); dishes=cur.fetchall()
        host={"diet":group["diet"],"allergens":group["allergens"]}
        for dish in dishes: dish["available_for_group"]=diet_ok(host,dish) and dish["price"]<=group["default_budget"]
        return {"restaurant":restaurant,"dishes":dishes}

@app.post("/api/group-orders/{invite_token}/items",status_code=201)
def group_add_item(invite_token:str,body:GroupAddItem):
    with db() as conn,conn.cursor() as cur:
        group=_group(cur,invite_token,lock=True,writes=True)
        cur.execute("SELECT id FROM group_order_members WHERE group_id=%s AND token_hash=%s",(group["id"],token_hash(body.member_token)))
        member=cur.fetchone()
        if not member: raise HTTPException(403,"Join this group before adding items")
        host={"id":group["owner_user_id"],"diet":group["diet"],"allergens":group["allergens"],"default_budget":group["default_budget"]}
        dish=require_dish(cur,host,body.dish_id)
        if not dish["is_open"]: raise HTTPException(409,"Restaurant is closed")
        if group["restaurant_id"] and group["restaurant_id"]!=dish["restaurant_id"]: raise HTTPException(409,"Group order can contain dishes from one restaurant only")
        if not group["restaurant_id"]:
            cur.execute("UPDATE group_orders SET restaurant_id=%s WHERE id=%s",(dish["restaurant_id"],group["id"]))
            cur.execute("UPDATE carts SET restaurant_id=%s WHERE id=%s",(dish["restaurant_id"],group["cart_id"]))
            group["restaurant_id"]=dish["restaurant_id"]
        cur.execute("INSERT INTO group_order_items(group_id,member_id,dish_id,quantity,unit_price) VALUES(%s,%s,%s,%s,%s)",(group["id"],member["id"],dish["id"],body.quantity,dish["price"]))
        cur.execute("INSERT INTO cart_items(cart_id,restaurant_id,dish_id,quantity,unit_price) VALUES(%s,%s,%s,%s,%s) ON CONFLICT(cart_id,dish_id) DO UPDATE SET quantity=cart_items.quantity+excluded.quantity,unit_price=excluded.unit_price",(group["cart_id"],dish["restaurant_id"],dish["id"],body.quantity,dish["price"]))
        cur.execute("UPDATE carts SET updated_at=now() WHERE id=%s",(group["cart_id"],))
        result=_group_cart(cur,group)
        if result["total"]>group["default_budget"]: raise HTTPException(422,"Group total exceeds the host's budget")
        return result

@app.post("/api/group-orders/{invite_token}/close")
def close_group_order(invite_token:str,user=Depends(user_from_token)):
    with db() as conn,conn.cursor() as cur:
        group=_group(cur,invite_token,lock=True)
        if str(group["owner_user_id"])!=str(user["id"]): raise HTTPException(403,"Only the host can close group ordering")
        if group["status"]!="open": raise HTTPException(409,"Group order is already closed")
        cur.execute("UPDATE group_orders SET status='closed' WHERE id=%s",(group["id"],)); group["status"]="closed"
        return _group_cart(cur,group)

@app.post("/api/cart/items",status_code=201)
def add_item(body: CartItem,user=Depends(user_from_token)):
    with db() as conn, conn.cursor() as cur:
        cart=current_cart(cur,user["id"]); dish=require_dish(cur,user,body.dish_id)
        if not dish["is_open"]: raise HTTPException(409,"Restaurant is closed")
        if cart["restaurant_id"] and cart["restaurant_id"]!=dish["restaurant_id"]: raise HTTPException(409,"Cart can contain dishes from one restaurant only")
        if not cart["restaurant_id"]:
            cur.execute("UPDATE carts SET restaurant_id=%s,updated_at=now() WHERE id=%s RETURNING *",(dish["restaurant_id"],cart["id"])); cart=cur.fetchone()
        cur.execute("""INSERT INTO cart_items(cart_id,restaurant_id,dish_id,quantity,unit_price) VALUES(%s,%s,%s,%s,%s) ON CONFLICT(cart_id,dish_id) DO UPDATE SET quantity=cart_items.quantity+excluded.quantity,unit_price=excluded.unit_price""",(cart["id"],dish["restaurant_id"],dish["id"],body.quantity,dish["price"]))
        cur.execute("UPDATE carts SET updated_at=now() WHERE id=%s RETURNING *",(cart["id"],)); cart=cur.fetchone()
        result=cart_result(cur,cart)
        if result["total"]>effective_budget(user,body.max_total): raise HTTPException(422,"Cart total exceeds the user's budget limit")
        return result

@app.get("/api/cart")
def view_cart(user=Depends(user_from_token)):
    with db() as conn, conn.cursor() as cur:
        cart=current_cart(cur,user["id"])
        return cart_result(cur,cart)

@app.patch("/api/cart/items/{dish_id}")
def update_item(dish_id: str,body: Quantity,user=Depends(user_from_token)):
    with db() as conn, conn.cursor() as cur:
        cart=current_cart(cur,user["id"],False)
        if not cart: raise HTTPException(404,"Active cart not found")
        cur.execute("SELECT EXISTS(SELECT 1 FROM group_orders WHERE cart_id=%s AND status='open' AND expires_at>now())",(cart["id"],))
        if cur.fetchone()["exists"]: raise HTTPException(409,"Close group ordering before changing this cart")
        dish=require_dish(cur,user,dish_id)
        cur.execute("UPDATE cart_items SET quantity=%s WHERE cart_id=%s AND dish_id=%s",(body.quantity,cart["id"],dish_id))
        if cur.rowcount==0: raise HTTPException(404,"Cart item not found")
        cur.execute("UPDATE carts SET updated_at=now() WHERE id=%s RETURNING *",(cart["id"],)); result=cart_result(cur,cur.fetchone())
        if result["total"]>effective_budget(user,body.max_total): raise HTTPException(422,"Cart total exceeds the user's budget limit")
        return result

@app.delete("/api/cart/items/{dish_id}")
def remove_item(dish_id: str,user=Depends(user_from_token)):
    with db() as conn, conn.cursor() as cur:
        cart=current_cart(cur,user["id"],False)
        if not cart: raise HTTPException(404,"Active cart not found")
        cur.execute("SELECT EXISTS(SELECT 1 FROM group_orders WHERE cart_id=%s AND status='open' AND expires_at>now())",(cart["id"],))
        if cur.fetchone()["exists"]: raise HTTPException(409,"Close group ordering before changing this cart")
        cur.execute("DELETE FROM cart_items WHERE cart_id=%s AND dish_id=%s",(cart["id"],dish_id))
        if cur.rowcount==0: raise HTTPException(404,"Cart item not found")
        cur.execute("SELECT EXISTS(SELECT 1 FROM cart_items WHERE cart_id=%s)",(cart["id"],))
        if not cur.fetchone()["exists"]:
            cur.execute("UPDATE carts SET restaurant_id=NULL WHERE id=%s",(cart["id"],))
        cur.execute("UPDATE carts SET updated_at=now() WHERE id=%s RETURNING *",(cart["id"],)); return cart_result(cur,cur.fetchone())

@app.post("/api/orders/preview")
def preview_order(body: PreviewRequest=PreviewRequest(),user=Depends(user_from_token)):
    if not (user.get("address") or "").strip():
        raise HTTPException(422,"Set a delivery address in your profile before creating an order preview")
    with db() as conn, conn.cursor() as cur:
        cart=current_cart(cur,user["id"],False)
        cur.execute("SELECT EXISTS(SELECT 1 FROM group_orders WHERE cart_id=%s AND status='open' AND expires_at>now())",(cart["id"] if cart else None,))
        if cur.fetchone()["exists"]: raise HTTPException(409,"Close group ordering before checkout")
        items,total=validate_cart(cur,user,cart,body.max_total)
        expires=datetime.now(timezone.utc)+timedelta(minutes=10)
        cur.execute("INSERT INTO order_confirmations(user_id,cart_id,cart_updated_at,total_amount,expires_at) VALUES(%s,%s,%s,%s,%s) RETURNING id",(user["id"],cart["id"],cart["updated_at"],total,expires)); confirmation=cur.fetchone()["id"]
        details=cart_result(cur,cart)
        return {"confirmation_id":str(confirmation),"expires_at":expires.isoformat(),"restaurant_id":cart["restaurant_id"],"items":details["items"],"total":total,"eta_minutes":eta_minutes(cur,cart["restaurant_id"],user),"requires_confirmation":True,"requires_second_confirmation":total>2000}

def _locked_confirmation(cur, confirmation_id, user):
    cur.execute("SELECT * FROM order_confirmations WHERE id=%s AND user_id=%s FOR UPDATE",(confirmation_id,user["id"]))
    conf=cur.fetchone()
    if not conf: raise HTTPException(404,"Confirmation not found")
    if conf["used_at"]: raise HTTPException(409,"Confirmation already used")
    if conf["expires_at"]<=datetime.now(timezone.utc): raise HTTPException(410,"Confirmation expired")
    cur.execute("SELECT * FROM carts WHERE id=%s AND user_id=%s AND status='active' FOR UPDATE",(conf["cart_id"],user["id"]))
    cart=cur.fetchone()
    if not cart or cart["updated_at"]!=conf["cart_updated_at"]: raise HTTPException(409,"Cart changed since preview")
    _,total=validate_cart(cur,user,cart,conf["total_amount"])
    if total!=conf["total_amount"]: raise HTTPException(409,"Cart total changed since preview")
    return conf,cart,total

@app.post("/api/orders/confirm")
def confirm_order(body: ConfirmationApproval,user=Depends(user_from_token)):
    with db() as conn, conn.cursor() as cur:
        conf,_,total=_locked_confirmation(cur,body.confirmation_id,user)
        if body.second_confirmation:
            if total<=2000: raise HTTPException(409,"Second confirmation is only required for orders above 2000")
            if not conf["confirmed_at"]: raise HTTPException(409,"Record the first explicit confirmation first")
            if conf["second_confirmed_at"]: raise HTTPException(409,"Second confirmation already recorded")
            cur.execute("UPDATE order_confirmations SET second_confirmed_at=now() WHERE id=%s",(conf["id"],))
        else:
            if conf["confirmed_at"]: raise HTTPException(409,"First confirmation already recorded")
            cur.execute("UPDATE order_confirmations SET confirmed_at=now() WHERE id=%s",(conf["id"],))
    return {"confirmation_id":str(body.confirmation_id),"confirmation_recorded":True,"second_confirmation_recorded":body.second_confirmation,"requires_second_confirmation":total>2000 and not body.second_confirmation}

@app.post("/api/orders",status_code=201)
def place_order(body: Place,user=Depends(user_from_token)):
    with db() as conn, conn.cursor() as cur:
        conf,cart,total=_locked_confirmation(cur,body.confirmation_id,user)
        if not conf["confirmed_at"]: raise HTTPException(409,"Explicit confirmation is required before placing an order")
        if total>2000 and not conf["second_confirmed_at"]: raise HTTPException(409,"Second explicit confirmation is required for orders above 2000")
        items,_=validate_cart(cur,user,cart)
        cur.execute("SELECT address,delivery_lat,delivery_lng FROM users WHERE id=%s",(user["id"],)); delivery=cur.fetchone()
        if not (delivery["address"] or "").strip(): raise HTTPException(422,"Set a delivery address in your profile before ordering")
        eta=eta_minutes(cur,cart["restaurant_id"],user)
        cur.execute("INSERT INTO orders(cart_id,user_id,restaurant_id,total_amount,delivery_address,delivery_lat,delivery_lng,estimated_delivery_minutes) VALUES(%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id,status,total_amount,created_at",(cart["id"],user["id"],cart["restaurant_id"],total,delivery["address"],delivery["delivery_lat"],delivery["delivery_lng"],eta)); order=cur.fetchone()
        cur.executemany("INSERT INTO order_items(order_id,restaurant_id,dish_id,dish_name,quantity,unit_price) VALUES(%s,%s,%s,%s,%s,%s)",[(order["id"],cart["restaurant_id"],i["dish_id"],i["name"],i["quantity"],i["unit_price"]) for i in items])
        cur.execute("UPDATE order_confirmations SET used_at=now() WHERE id=%s",(conf["id"],)); cur.execute("UPDATE carts SET status='checked_out',updated_at=now() WHERE id=%s",(cart["id"],))
        cur.execute("UPDATE group_orders SET status='ordered' WHERE cart_id=%s AND status='closed'",(cart["id"],))
        return {"order_id":str(order["id"]),"status":order["status"],"total":order["total_amount"],"eta_minutes":eta}

@app.get("/api/orders/{order_id}")
def track_order(order_id: UUID,user=Depends(user_from_token)):
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT id,status,total_amount,estimated_delivery_minutes,created_at,updated_at FROM orders WHERE id=%s AND user_id=%s",(order_id,user["id"])); order=cur.fetchone()
        if not order: raise HTTPException(404,"Order not found")
        cur.execute("SELECT dish_name,quantity,unit_price FROM order_items WHERE order_id=%s",(order_id,)); order["items"]=cur.fetchall(); order["id"]=str(order["id"]); return order

@app.post("/api/orders/{order_id}/cancel")
def cancel_order(order_id: UUID,user=Depends(user_from_token)):
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT status FROM orders WHERE id=%s AND user_id=%s FOR UPDATE",(order_id,user["id"])); row=cur.fetchone()
        if not row: raise HTTPException(404,"Order not found")
        if row["status"] not in ("PLACED","ACCEPTED"): raise HTTPException(409,"Order can no longer be cancelled")
        cur.execute("UPDATE orders SET status='CANCELLED',updated_at=now() WHERE id=%s RETURNING status",(order_id,)); return {"order_id":str(order_id),"status":cur.fetchone()["status"]}

@app.patch("/api/orders/{order_id}/status")
def advance_order(order_id: UUID,status: Literal["ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"],user=Depends(user_from_token)):
    raise HTTPException(403,"Customer status progression is forbidden")

@app.post("/api/internal/orders/{order_id}/advance")
def operator_advance_order(order_id: UUID,operator_key: str=Header(alias="X-Operator-Key")):
    expected=os.getenv("ORDER_OPERATOR_KEY")
    if not expected or not hmac.compare_digest(operator_key,expected): raise HTTPException(403,"Invalid operator credential")
    transitions={"PLACED":"ACCEPTED","ACCEPTED":"PREPARING","PREPARING":"OUT_FOR_DELIVERY","OUT_FOR_DELIVERY":"DELIVERED"}
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT status FROM orders WHERE id=%s FOR UPDATE",(order_id,)); row=cur.fetchone()
        if not row: raise HTTPException(404,"Order not found")
        next_status=transitions.get(row["status"])
        if not next_status: raise HTTPException(409,"Order has no further lifecycle transition")
        cur.execute("UPDATE orders SET status=%s,updated_at=now() WHERE id=%s",(next_status,order_id))
    return {"order_id":str(order_id),"status":next_status}

@app.post("/api/chat")
async def chat(body: ChatRequest, user=Depends(user_from_token), authorization: str = Header()):
    from backend.app.agent import run_turn

    try:
        return await run_turn(
            user,
            authorization[7:].strip(),
            body.message,
            str(body.conversation_id) if body.conversation_id else None,
            body.language
        )

    except RuntimeError as exc:
        if "not configured" in str(exc):
            raise HTTPException(
                503,
                "Gemini agent is unavailable; configure GEMINI_API_KEY"
            )

        logger.exception("Runtime error while handling /api/chat")
        raise HTTPException(502, "Gemini/MCP service failed") from exc

    except ValueError as exc:
        raise HTTPException(422, str(exc))

    except Exception as exc:
        logger.exception("Unexpected error while handling /api/chat")
        raise HTTPException(502, "Gemini/MCP service failed") from exc
