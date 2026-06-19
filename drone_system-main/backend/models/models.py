from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import enum

db = SQLAlchemy()

class UserRole(enum.Enum):
    CUSTOMER = "customer"
    OPERATOR = "operator"
    ADMIN = "admin"

class OrderStatus(enum.Enum):
    PENDING = "pending"
    PAYMENT_PENDING = "payment_pending"
    PAYMENT_CONFIRMED = "payment_confirmed"
    APPROVED = "approved"
    REJECTED = "rejected"
    DRONE_ASSIGNED = "drone_assigned"
    PACKING = "packing"
    READY_FOR_DISPATCH = "ready_for_dispatch"
    IN_FLIGHT = "in_flight"
    DELIVERED = "delivered"
    DELIVERY_FAILED = "delivery_failed"
    CANCELLED = "cancelled"
    RETURNED = "returned"

class DroneStatus(enum.Enum):
    AVAILABLE = "available"
    ASSIGNED = "assigned"
    IN_FLIGHT = "in_flight"
    CHARGING = "charging"
    MAINTENANCE = "maintenance"
    OFFLINE = "offline"

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    phone = db.Column(db.String(20))
    role = db.Column(db.Enum(UserRole), default=UserRole.CUSTOMER)
    address = db.Column(db.String(255))
    city = db.Column(db.String(100))
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    orders = db.relationship('Order', backref='customer', lazy=True, foreign_keys='Order.customer_id')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'full_name': f"{self.first_name} {self.last_name}",
            'phone': self.phone,
            'role': self.role.value,
            'address': self.address,
            'city': self.city,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class Drone(db.Model):
    __tablename__ = 'drones'
    
    id = db.Column(db.Integer, primary_key=True)
    drone_id = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    model = db.Column(db.String(50))
    status = db.Column(db.Enum(DroneStatus), default=DroneStatus.AVAILABLE)
    battery_level = db.Column(db.Integer, default=100)
    max_payload = db.Column(db.Float, default=5.0)  # kg
    max_range = db.Column(db.Float, default=25.0)  # km
    current_latitude = db.Column(db.Float)
    current_longitude = db.Column(db.Float)
    base_latitude = db.Column(db.Float)
    base_longitude = db.Column(db.Float)
    speed = db.Column(db.Float, default=50.0)  # km/h
    last_maintenance = db.Column(db.DateTime)
    total_flights = db.Column(db.Integer, default=0)
    total_distance = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    orders = db.relationship('Order', backref='drone', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'drone_id': self.drone_id,
            'name': self.name,
            'model': self.model,
            'status': self.status.value,
            'battery_level': self.battery_level,
            'max_payload': self.max_payload,
            'max_range': self.max_range,
            'current_latitude': self.current_latitude,
            'current_longitude': self.current_longitude,
            'base_latitude': self.base_latitude,
            'base_longitude': self.base_longitude,
            'speed': self.speed,
            'total_flights': self.total_flights,
            'total_distance': self.total_distance,
            'last_maintenance': self.last_maintenance.isoformat() if self.last_maintenance else None
        }

class Order(db.Model):
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(20), unique=True, nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    drone_id = db.Column(db.Integer, db.ForeignKey('drones.id'))
    
    # Pickup details
    pickup_address = db.Column(db.String(255), nullable=False)
    pickup_city = db.Column(db.String(100))
    pickup_latitude = db.Column(db.Float, nullable=False)
    pickup_longitude = db.Column(db.Float, nullable=False)
    
    # Delivery details
    delivery_address = db.Column(db.String(255), nullable=False)
    delivery_city = db.Column(db.String(100))
    delivery_latitude = db.Column(db.Float, nullable=False)
    delivery_longitude = db.Column(db.Float, nullable=False)
    
    # Package details
    package_weight = db.Column(db.Float, nullable=False)  # kg
    package_description = db.Column(db.String(255))
    is_fragile = db.Column(db.Boolean, default=False)
    priority = db.Column(db.String(20), default='standard')  # standard, express, premium
    
    # Order details
    status = db.Column(db.Enum(OrderStatus), default=OrderStatus.PENDING)
    distance = db.Column(db.Float)  # km
    estimated_time = db.Column(db.Integer)  # minutes
    price = db.Column(db.Float)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    approved_at = db.Column(db.DateTime)
    dispatched_at = db.Column(db.DateTime)
    delivered_at = db.Column(db.DateTime)
    
    # Operator
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    rejection_reason = db.Column(db.String(255))
    
    # Route
    route_data = db.Column(db.Text)  # JSON string for route waypoints
    
    tracking_updates = db.relationship('TrackingUpdate', backref='order', lazy=True, order_by='TrackingUpdate.timestamp.desc()')
    payment = db.relationship('Payment', backref='order', uselist=False)
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_number': self.order_number,
            'customer_id': self.customer_id,
            'customer_name': self.customer.first_name + ' ' + self.customer.last_name if self.customer else None,
            'drone_id': self.drone_id,
            'drone_name': self.drone.name if self.drone else None,
            'pickup_address': self.pickup_address,
            'pickup_city': self.pickup_city,
            'pickup_latitude': self.pickup_latitude,
            'pickup_longitude': self.pickup_longitude,
            'delivery_address': self.delivery_address,
            'delivery_city': self.delivery_city,
            'delivery_latitude': self.delivery_latitude,
            'delivery_longitude': self.delivery_longitude,
            'package_weight': self.package_weight,
            'package_description': self.package_description,
            'is_fragile': self.is_fragile,
            'priority': self.priority,
            'status': self.status.value,
            'distance': self.distance,
            'estimated_time': self.estimated_time,
            'price': self.price,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'approved_at': self.approved_at.isoformat() if self.approved_at else None,
            'dispatched_at': self.dispatched_at.isoformat() if self.dispatched_at else None,
            'delivered_at': self.delivered_at.isoformat() if self.delivered_at else None,
            'rejection_reason': self.rejection_reason
        }

class Payment(db.Model):
    __tablename__ = 'payments'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    payment_method = db.Column(db.String(50))  # card, wallet, cash
    transaction_id = db.Column(db.String(100))
    status = db.Column(db.String(20), default='pending')  # pending, completed, failed, refunded
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_id': self.order_id,
            'amount': self.amount,
            'payment_method': self.payment_method,
            'transaction_id': self.transaction_id,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class TrackingUpdate(db.Model):
    __tablename__ = 'tracking_updates'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    status = db.Column(db.String(50), nullable=False)
    message = db.Column(db.String(255))
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    battery_level = db.Column(db.Integer)
    altitude = db.Column(db.Float)
    speed = db.Column(db.Float)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_id': self.order_id,
            'status': self.status,
            'message': self.message,
            'latitude': self.latitude,
            'longitude': self.longitude,
            'battery_level': self.battery_level,
            'altitude': self.altitude,
            'speed': self.speed,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None
        }

class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(100), nullable=False)
    message = db.Column(db.String(500), nullable=False)
    type = db.Column(db.String(50))  # order, delivery, system, alert
    is_read = db.Column(db.Boolean, default=False)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='notifications')
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'message': self.message,
            'type': self.type,
            'is_read': self.is_read,
            'order_id': self.order_id,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class SystemLog(db.Model):
    __tablename__ = 'system_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    event_type = db.Column(db.String(50), nullable=False)
    description = db.Column(db.String(500))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    drone_id = db.Column(db.Integer, db.ForeignKey('drones.id'))
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'))
    ip_address = db.Column(db.String(50))
    extra_data = db.Column(db.Text)  # JSON string
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'event_type': self.event_type,
            'description': self.description,
            'user_id': self.user_id,
            'drone_id': self.drone_id,
            'order_id': self.order_id,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
