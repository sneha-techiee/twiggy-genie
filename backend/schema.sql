-- Why a separate schema.sql?

-- Because database structure is part of the application design, not something we should bury inside Python functions. We can inspect, execute, test and maintain the schema independently.



-- =========================================================
-- 1. RESTAURANTS: supplied dataset
-- =========================================================

CREATE TABLE restaurants (
    id VARCHAR(10) PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    cuisine TEXT NOT NULL,
    description TEXT,
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    rating NUMERIC(2,1),
    open_hours TEXT,
    is_open BOOLEAN NOT NULL,
    price_band SMALLINT,

    CONSTRAINT valid_latitude
        CHECK (lat BETWEEN -90 AND 90),

    CONSTRAINT valid_longitude
        CHECK (lng BETWEEN -180 AND 180),

    CONSTRAINT valid_restaurant_rating
        CHECK (rating BETWEEN 0 AND 5),

    CONSTRAINT valid_price_band
        CHECK (price_band BETWEEN 1 AND 4)
);


-- =========================================================
-- 2. DISHES: supplied dataset
-- =========================================================

CREATE TABLE dishes (
    id VARCHAR(10) PRIMARY KEY,
    restaurant_id VARCHAR(10) NOT NULL,
    name TEXT NOT NULL,
    veg_type TEXT NOT NULL,
    jain_friendly BOOLEAN NOT NULL,
    spice_level SMALLINT NOT NULL,
    allergens TEXT[] NOT NULL DEFAULT '{}'::TEXT[],
    price NUMERIC(10,2) NOT NULL,
    prep_minutes SMALLINT NOT NULL,
    rating NUMERIC(2,1),

    CONSTRAINT dishes_restaurant_fk
        FOREIGN KEY (restaurant_id)
        REFERENCES restaurants(id)
        ON DELETE RESTRICT,

    CONSTRAINT valid_veg_type
        CHECK (veg_type IN ('veg', 'egg', 'nonveg')),

    CONSTRAINT valid_spice_level
        CHECK (spice_level BETWEEN 0 AND 5),

    CONSTRAINT valid_dish_price
        CHECK (price >= 0),

    CONSTRAINT valid_prep_minutes
        CHECK (prep_minutes >= 0),

    CONSTRAINT valid_dish_rating
        CHECK (rating BETWEEN 0 AND 5),

    CONSTRAINT valid_allergen_array
        CHECK (array_position(allergens, NULL) IS NULL),

    -- Needed for composite foreign keys below.
    CONSTRAINT dishes_id_restaurant_unique
        UNIQUE (id, restaurant_id)
);


-- =========================================================
-- 3. USERS: application-created profiles
-- =========================================================

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT,
    email TEXT UNIQUE,
    password_hash TEXT,
    city TEXT NOT NULL,
    address TEXT,

    diet TEXT NOT NULL,

    default_budget NUMERIC(10,2) NOT NULL DEFAULT 500,

    delivery_lat DOUBLE PRECISION,
    delivery_lng DOUBLE PRECISION,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT valid_user_diet
        CHECK (diet IN ('veg', 'jain', 'eggetarian', 'nonveg')),

    CONSTRAINT valid_user_budget
        CHECK (default_budget >= 0),

    CONSTRAINT valid_delivery_latitude
        CHECK (delivery_lat BETWEEN -90 AND 90),

    CONSTRAINT valid_delivery_longitude
        CHECK (delivery_lng BETWEEN -180 AND 180),

    CONSTRAINT valid_delivery_coordinates
        CHECK (
            (delivery_lat IS NULL AND delivery_lng IS NULL)
            OR
            (delivery_lat IS NOT NULL AND delivery_lng IS NOT NULL)
        )
);


-- =========================================================
-- 4. USER ALLERGENS: many-to-one user preferences
-- =========================================================

CREATE TABLE user_allergens (
    user_id UUID NOT NULL,
    allergen TEXT NOT NULL,

    PRIMARY KEY (user_id, allergen),

    CONSTRAINT user_allergens_user_fk
        FOREIGN KEY (user_id)
        REFERENCES users(id)
        ON DELETE CASCADE,

    CONSTRAINT valid_allergen_name
        CHECK (length(trim(allergen)) > 0)
);


-- =========================================================
-- 5. USER SESSIONS: authentication tokens
-- =========================================================

CREATE TABLE user_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    token_hash CHAR(64) NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT session_user_fk
        FOREIGN KEY (user_id)
        REFERENCES users(id)
        ON DELETE CASCADE,

    CONSTRAINT valid_token_hash
        CHECK (token_hash ~ '^[0-9a-f]{64}$')
);


-- =========================================================
-- 6. CARTS: one active cart per user
-- =========================================================

CREATE TABLE carts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    restaurant_id VARCHAR(10),

    status TEXT NOT NULL DEFAULT 'active',

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT carts_user_fk
        FOREIGN KEY (user_id)
        REFERENCES users(id)
        ON DELETE RESTRICT,

    CONSTRAINT carts_restaurant_fk
        FOREIGN KEY (restaurant_id)
        REFERENCES restaurants(id)
        ON DELETE RESTRICT,

    CONSTRAINT valid_cart_status
        CHECK (status IN ('active', 'checked_out', 'abandoned')),

    -- Composite keys support ownership and restaurant consistency.
    CONSTRAINT carts_id_user_unique
        UNIQUE (id, user_id),

    CONSTRAINT carts_id_restaurant_unique
        UNIQUE (id, restaurant_id),

    CONSTRAINT carts_id_restaurant_user_unique
        UNIQUE (id, restaurant_id, user_id)
);


-- =========================================================
-- 7. CART ITEMS: dishes selected by a user
-- =========================================================

CREATE TABLE cart_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cart_id UUID NOT NULL,
    restaurant_id VARCHAR(10) NOT NULL,
    dish_id VARCHAR(10) NOT NULL,

    quantity INTEGER NOT NULL,
    unit_price NUMERIC(10,2) NOT NULL,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT cart_items_cart_restaurant_fk
        FOREIGN KEY (cart_id, restaurant_id)
        REFERENCES carts(id, restaurant_id)
        ON DELETE CASCADE,

    CONSTRAINT cart_items_dish_restaurant_fk
        FOREIGN KEY (dish_id, restaurant_id)
        REFERENCES dishes(id, restaurant_id)
        ON DELETE RESTRICT,

    CONSTRAINT valid_cart_quantity
        CHECK (quantity > 0),

    CONSTRAINT valid_cart_item_price
        CHECK (unit_price >= 0),

    CONSTRAINT unique_dish_per_cart
        UNIQUE (cart_id, dish_id)
);


-- =========================================================
-- 8. ORDERS: placed orders
-- =========================================================

CREATE TABLE orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    cart_id UUID NOT NULL UNIQUE,
    user_id UUID NOT NULL,
    restaurant_id VARCHAR(10) NOT NULL,

    status TEXT NOT NULL DEFAULT 'PLACED',

    total_amount NUMERIC(10,2) NOT NULL,

    -- Snapshot of delivery details at checkout.
    delivery_address TEXT NOT NULL,
    delivery_lat DOUBLE PRECISION,
    delivery_lng DOUBLE PRECISION,

    estimated_delivery_minutes INTEGER,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT orders_cart_owner_restaurant_fk
        FOREIGN KEY (cart_id, restaurant_id, user_id)
        REFERENCES carts(id, restaurant_id, user_id)
        ON DELETE RESTRICT,

    CONSTRAINT orders_restaurant_fk
        FOREIGN KEY (restaurant_id)
        REFERENCES restaurants(id)
        ON DELETE RESTRICT,

    CONSTRAINT valid_order_status
        CHECK (
            status IN (
                'PLACED',
                'ACCEPTED',
                'PREPARING',
                'OUT_FOR_DELIVERY',
                'DELIVERED',
                'CANCELLED'
            )
        ),

    CONSTRAINT valid_order_total
        CHECK (total_amount >= 0),

    CONSTRAINT valid_estimated_delivery
        CHECK (estimated_delivery_minutes >= 0),

    CONSTRAINT valid_order_delivery_latitude
        CHECK (delivery_lat BETWEEN -90 AND 90),

    CONSTRAINT valid_order_delivery_longitude
        CHECK (delivery_lng BETWEEN -180 AND 180),

    CONSTRAINT valid_order_delivery_coordinates
        CHECK (
            (delivery_lat IS NULL AND delivery_lng IS NULL)
            OR
            (delivery_lat IS NOT NULL AND delivery_lng IS NOT NULL)
        ),

    CONSTRAINT orders_id_restaurant_unique
        UNIQUE (id, restaurant_id)
);


-- =========================================================
-- 9. ORDER ITEMS: historical purchase snapshots
-- =========================================================

CREATE TABLE order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    order_id UUID NOT NULL,
    restaurant_id VARCHAR(10) NOT NULL,
    dish_id VARCHAR(10) NOT NULL,

    dish_name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(10,2) NOT NULL,

    CONSTRAINT order_items_order_restaurant_fk
        FOREIGN KEY (order_id, restaurant_id)
        REFERENCES orders(id, restaurant_id)
        ON DELETE RESTRICT,

    CONSTRAINT order_items_dish_restaurant_fk
        FOREIGN KEY (dish_id, restaurant_id)
        REFERENCES dishes(id, restaurant_id)
        ON DELETE RESTRICT,

    CONSTRAINT valid_order_item_quantity
        CHECK (quantity > 0),

    CONSTRAINT valid_order_item_price
        CHECK (unit_price >= 0)
);


-- =========================================================
-- 10. ORDER CONFIRMATIONS: preview-before-order protection
-- =========================================================

CREATE TABLE order_confirmations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id UUID NOT NULL,
    cart_id UUID NOT NULL,

    -- Snapshot used to detect cart modifications after preview.
    cart_updated_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(10,2) NOT NULL,

    expires_at TIMESTAMPTZ NOT NULL,
    confirmed_at TIMESTAMPTZ,
    used_at TIMESTAMPTZ,
    second_confirmed_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT confirmation_cart_owner_fk
        FOREIGN KEY (cart_id, user_id)
        REFERENCES carts(id, user_id)
        ON DELETE RESTRICT,

    CONSTRAINT valid_confirmation_total
        CHECK (total_amount >= 0),

    CONSTRAINT valid_confirmation_expiry
        CHECK (expires_at > created_at)
);


-- =========================================================
-- 11. INDEXES: support frequent application queries
-- =========================================================

-- Restaurant discovery by city and availability.
CREATE INDEX idx_restaurants_city_open
    ON restaurants(city, is_open);

-- Dish lookup by restaurant.
CREATE INDEX idx_dishes_restaurant
    ON dishes(restaurant_id);

-- Dietary and spice filtering.
CREATE INDEX idx_dishes_diet_spice
    ON dishes(veg_type, spice_level);

-- Efficient allergen overlap queries.
CREATE INDEX idx_dishes_allergens
    ON dishes USING GIN(allergens);

-- User session validation.
CREATE INDEX idx_sessions_user
    ON user_sessions(user_id);

CREATE INDEX idx_sessions_expiry
    ON user_sessions(expires_at);

-- Only one active cart per user.
CREATE UNIQUE INDEX idx_one_active_cart_per_user
    ON carts(user_id)
    WHERE status = 'active';

-- Order history and tracking.
CREATE INDEX idx_orders_user_created
    ON orders(user_id, created_at DESC);

CREATE INDEX idx_orders_status
    ON orders(status);

-- Pending confirmation lookup.
CREATE INDEX idx_confirmations_user_expiry
    ON order_confirmations(user_id, expires_at)
    WHERE used_at IS NULL;


