"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-07

Generated from SQLAlchemy metadata; do not edit by hand without updating models.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""CREATE TABLE campuses (
	code VARCHAR(32) NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
)""")
    op.execute("""CREATE UNIQUE INDEX ix_campuses_code ON campuses (code)""")
    op.execute("""CREATE TABLE buildings (
	campus_id BIGINT NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	longitude FLOAT, 
	latitude FLOAT, 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(campus_id) REFERENCES campuses (id)
)""")
    op.execute("""CREATE INDEX ix_buildings_campus_id ON buildings (campus_id)""")
    op.execute("""CREATE TABLE stores (
	campus_id BIGINT NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	address VARCHAR(255) NOT NULL, 
	longitude FLOAT, 
	latitude FLOAT, 
	pickup_fee_cents INTEGER NOT NULL, 
	return_fee_cents INTEGER NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(campus_id) REFERENCES campuses (id)
)""")
    op.execute("""CREATE INDEX ix_stores_campus_id ON stores (campus_id)""")
    op.execute("""CREATE INDEX ix_stores_status ON stores (status)""")
    op.execute("""CREATE TABLE users (
	public_id VARCHAR(36) NOT NULL, 
	campus_id BIGINT NOT NULL, 
	role VARCHAR(16) NOT NULL, 
	login_name VARCHAR(64) NOT NULL, 
	phone_enc VARCHAR(255), 
	phone_hash VARCHAR(64), 
	password_hash VARCHAR(255) NOT NULL, 
	display_name VARCHAR(64) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(campus_id) REFERENCES campuses (id)
)""")
    op.execute("""CREATE INDEX ix_users_campus_id ON users (campus_id)""")
    op.execute("""CREATE UNIQUE INDEX ix_users_login_name ON users (login_name)""")
    op.execute("""CREATE UNIQUE INDEX ix_users_phone_hash ON users (phone_hash)""")
    op.execute("""CREATE UNIQUE INDEX ix_users_public_id ON users (public_id)""")
    op.execute("""CREATE INDEX ix_users_role ON users (role)""")
    op.execute("""CREATE INDEX ix_users_status ON users (status)""")
    op.execute("""CREATE TABLE refresh_tokens (
	user_id BIGINT NOT NULL, 
	jti VARCHAR(36) NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	revoked_at TIMESTAMP WITH TIME ZONE, 
	replaced_by_jti VARCHAR(36), 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)""")
    op.execute("""CREATE UNIQUE INDEX ix_refresh_tokens_jti ON refresh_tokens (jti)""")
    op.execute("""CREATE INDEX ix_refresh_tokens_user_id ON refresh_tokens (user_id)""")
    op.execute("""CREATE TABLE service_items (
	store_id BIGINT NOT NULL, 
	category VARCHAR(32) NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	unit_type VARCHAR(16) NOT NULL, 
	price_cents INTEGER NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(store_id) REFERENCES stores (id)
)""")
    op.execute("""CREATE INDEX ix_service_items_category ON service_items (category)""")
    op.execute("""CREATE INDEX ix_service_items_status ON service_items (status)""")
    op.execute("""CREATE INDEX ix_service_items_store_id ON service_items (store_id)""")
    op.execute("""CREATE TABLE slot_capacities (
	store_id BIGINT NOT NULL, 
	slot_date DATE NOT NULL, 
	start_time TIME WITHOUT TIME ZONE NOT NULL, 
	leg_type VARCHAR(8) NOT NULL, 
	capacity INTEGER NOT NULL, 
	used INTEGER NOT NULL, 
	version INTEGER NOT NULL, 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_slot_capacity UNIQUE (store_id, slot_date, start_time, leg_type), 
	FOREIGN KEY(store_id) REFERENCES stores (id)
)""")
    op.execute("""CREATE INDEX ix_slot_capacities_slot_date ON slot_capacities (slot_date)""")
    op.execute("""CREATE INDEX ix_slot_capacities_store_id ON slot_capacities (store_id)""")
    op.execute("""CREATE TABLE staff_profiles (
	user_id BIGINT NOT NULL, 
	store_id BIGINT NOT NULL, 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(store_id) REFERENCES stores (id)
)""")
    op.execute("""CREATE INDEX ix_staff_profiles_store_id ON staff_profiles (store_id)""")
    op.execute("""CREATE UNIQUE INDEX ix_staff_profiles_user_id ON staff_profiles (user_id)""")
    op.execute("""CREATE TABLE store_buildings (
	store_id BIGINT NOT NULL, 
	building_id BIGINT NOT NULL, 
	distance_m INTEGER NOT NULL, 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_store_building UNIQUE (store_id, building_id), 
	FOREIGN KEY(store_id) REFERENCES stores (id), 
	FOREIGN KEY(building_id) REFERENCES buildings (id)
)""")
    op.execute("""CREATE INDEX ix_store_buildings_building_id ON store_buildings (building_id)""")
    op.execute("""CREATE INDEX ix_store_buildings_store_id ON store_buildings (store_id)""")
    op.execute("""CREATE TABLE student_profiles (
	user_id BIGINT NOT NULL, 
	building_id BIGINT, 
	room VARCHAR(32), 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(building_id) REFERENCES buildings (id)
)""")
    op.execute("""CREATE INDEX ix_student_profiles_building_id ON student_profiles (building_id)""")
    op.execute("""CREATE UNIQUE INDEX ix_student_profiles_user_id ON student_profiles (user_id)""")
    op.execute("""CREATE TABLE time_slots (
	store_id BIGINT NOT NULL, 
	weekday INTEGER NOT NULL, 
	start_time TIME WITHOUT TIME ZONE NOT NULL, 
	end_time TIME WITHOUT TIME ZONE NOT NULL, 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_slot_template UNIQUE (store_id, weekday, start_time), 
	FOREIGN KEY(store_id) REFERENCES stores (id)
)""")
    op.execute("""CREATE INDEX ix_time_slots_store_id ON time_slots (store_id)""")
    op.execute("""CREATE TABLE orders (
	public_id VARCHAR(36) NOT NULL, 
	order_no VARCHAR(32) NOT NULL, 
	campus_id BIGINT NOT NULL, 
	user_id BIGINT NOT NULL, 
	store_id BIGINT NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	delivery_mode VARCHAR(16) NOT NULL, 
	pickup_slot_id BIGINT, 
	return_slot_id BIGINT, 
	subtotal_cents INTEGER NOT NULL, 
	delivery_fee_cents INTEGER NOT NULL, 
	total_cents INTEGER NOT NULL, 
	pay_status VARCHAR(16) NOT NULL, 
	remark VARCHAR(255), 
	version INTEGER NOT NULL, 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(campus_id) REFERENCES campuses (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(store_id) REFERENCES stores (id), 
	FOREIGN KEY(pickup_slot_id) REFERENCES slot_capacities (id), 
	FOREIGN KEY(return_slot_id) REFERENCES slot_capacities (id)
)""")
    op.execute("""CREATE INDEX ix_orders_campus_id ON orders (campus_id)""")
    op.execute("""CREATE UNIQUE INDEX ix_orders_order_no ON orders (order_no)""")
    op.execute("""CREATE UNIQUE INDEX ix_orders_public_id ON orders (public_id)""")
    op.execute("""CREATE INDEX ix_orders_status ON orders (status)""")
    op.execute("""CREATE INDEX ix_orders_store_id ON orders (store_id)""")
    op.execute("""CREATE INDEX ix_orders_user_id ON orders (user_id)""")
    op.execute("""CREATE TABLE order_items (
	order_id BIGINT NOT NULL, 
	service_id BIGINT, 
	name VARCHAR(64) NOT NULL, 
	unit_type VARCHAR(16) NOT NULL, 
	unit_price_cents INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(service_id) REFERENCES service_items (id)
)""")
    op.execute("""CREATE INDEX ix_order_items_order_id ON order_items (order_id)""")
    op.execute("""CREATE TABLE order_status_logs (
	order_id BIGINT NOT NULL, 
	from_status VARCHAR(16), 
	to_status VARCHAR(16) NOT NULL, 
	operator_id BIGINT, 
	remark VARCHAR(255), 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	id BIGSERIAL NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id)
)""")
    op.execute("""CREATE INDEX ix_order_status_logs_created_at ON order_status_logs (created_at)""")
    op.execute("""CREATE INDEX ix_order_status_logs_order_id ON order_status_logs (order_id)""")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS order_status_logs")
    op.execute("DROP TABLE IF EXISTS order_items")
    op.execute("DROP TABLE IF EXISTS orders")
    op.execute("DROP TABLE IF EXISTS time_slots")
    op.execute("DROP TABLE IF EXISTS student_profiles")
    op.execute("DROP TABLE IF EXISTS store_buildings")
    op.execute("DROP TABLE IF EXISTS staff_profiles")
    op.execute("DROP TABLE IF EXISTS slot_capacities")
    op.execute("DROP TABLE IF EXISTS service_items")
    op.execute("DROP TABLE IF EXISTS refresh_tokens")
    op.execute("DROP TABLE IF EXISTS users")
    op.execute("DROP TABLE IF EXISTS stores")
    op.execute("DROP TABLE IF EXISTS buildings")
    op.execute("DROP TABLE IF EXISTS campuses")
