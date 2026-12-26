BEGIN;

CREATE TABLE IF NOT EXISTS group_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    cart_id UUID NOT NULL REFERENCES carts(id) ON DELETE RESTRICT,
    invite_hash CHAR(64) NOT NULL UNIQUE CHECK (invite_hash ~ '^[0-9a-f]{64}$'),
    restaurant_id VARCHAR(10) REFERENCES restaurants(id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','closed','ordered')),
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_one_open_group_per_cart ON group_orders(cart_id) WHERE status='open';
CREATE TABLE IF NOT EXISTS group_order_members (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    group_id UUID NOT NULL REFERENCES group_orders(id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 80),
    token_hash CHAR(64) NOT NULL UNIQUE CHECK (token_hash ~ '^[0-9a-f]{64}$'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS group_order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    group_id UUID NOT NULL REFERENCES group_orders(id) ON DELETE CASCADE,
    member_id UUID NOT NULL REFERENCES group_order_members(id) ON DELETE CASCADE,
    dish_id VARCHAR(10) NOT NULL REFERENCES dishes(id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 20),
    unit_price NUMERIC(10,2) NOT NULL CHECK (unit_price >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_group_items_group ON group_order_items(group_id);
CREATE INDEX IF NOT EXISTS idx_group_members_group ON group_order_members(group_id);

COMMIT;
