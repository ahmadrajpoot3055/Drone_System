from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, session
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_cors import CORS
from datetime import datetime, timedelta
import os
import uuid
import json

from models.models import db, User, UserRole, Drone, DroneStatus, Order, OrderStatus, Payment, TrackingUpdate, Notification, SystemLog
from services.drone_service import DroneService

app = Flask(__name__, template_folder='../frontend/templates', static_folder='../frontend/static')
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'drone-delivery-secret-key-2024')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///drone_delivery.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
CORS(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ==================== TEMPLATE ROUTES ====================

@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.role in [UserRole.ADMIN, UserRole.OPERATOR]:
            return redirect(url_for('admin_dashboard'))
        return redirect(url_for('customer_dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            login_user(user)
            log = SystemLog(event_type='user_login', description=f'User {user.email} logged in', user_id=user.id)
            db.session.add(log)
            db.session.commit()
            
            if user.role in [UserRole.ADMIN, UserRole.OPERATOR]:
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('customer_dashboard'))
        
        flash('Invalid email or password', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        phone = request.form.get('phone')
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'error')
            return render_template('register.html')
        
        user = User(
            email=email,
            first_name=first_name,
            last_name=last_name,
            phone=phone,
            role=UserRole.CUSTOMER
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    log = SystemLog(event_type='user_logout', description=f'User {current_user.email} logged out', user_id=current_user.id)
    db.session.add(log)
    db.session.commit()
    logout_user()
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def customer_dashboard():
    orders = Order.query.filter_by(customer_id=current_user.id).order_by(Order.created_at.desc()).limit(10).all()
    notifications = Notification.query.filter_by(user_id=current_user.id, is_read=False).order_by(Notification.created_at.desc()).limit(5).all()
    
    stats = {
        'total_orders': Order.query.filter_by(customer_id=current_user.id).count(),
        'delivered': Order.query.filter_by(customer_id=current_user.id, status=OrderStatus.DELIVERED).count(),
        'in_progress': Order.query.filter(
            Order.customer_id == current_user.id,
            Order.status.in_([OrderStatus.APPROVED, OrderStatus.DRONE_ASSIGNED, OrderStatus.IN_FLIGHT, OrderStatus.PACKING])
        ).count(),
        'pending': Order.query.filter(
            Order.customer_id == current_user.id,
            Order.status.in_([OrderStatus.PENDING, OrderStatus.PAYMENT_PENDING])
        ).count()
    }
    
    return render_template('customer/dashboard.html', orders=orders, notifications=notifications, stats=stats)

@app.route('/place-order', methods=['GET', 'POST'])
@login_required
def place_order():
    if request.method == 'POST':
        try:
            pickup_lat = float(request.form.get('pickup_lat'))
            pickup_lon = float(request.form.get('pickup_lon'))
            delivery_lat = float(request.form.get('delivery_lat'))
            delivery_lon = float(request.form.get('delivery_lon'))
            weight = float(request.form.get('weight'))
            priority = request.form.get('priority', 'standard')
            is_fragile = request.form.get('is_fragile') == 'on'
            
            # Calculate distance and price
            distance = DroneService.calculate_distance(pickup_lat, pickup_lon, delivery_lat, delivery_lon)
            price = DroneService.calculate_price(distance, weight, priority, is_fragile)
            estimated_time = DroneService.estimate_delivery_time(distance, priority)
            
            # Create order
            order = Order(
                order_number=f"DRN-{uuid.uuid4().hex[:8].upper()}",
                customer_id=current_user.id,
                pickup_address=request.form.get('pickup_address'),
                pickup_city=request.form.get('pickup_city'),
                pickup_latitude=pickup_lat,
                pickup_longitude=pickup_lon,
                delivery_address=request.form.get('delivery_address'),
                delivery_city=request.form.get('delivery_city'),
                delivery_latitude=delivery_lat,
                delivery_longitude=delivery_lon,
                package_weight=weight,
                package_description=request.form.get('description'),
                is_fragile=is_fragile,
                priority=priority,
                distance=round(distance, 2),
                estimated_time=estimated_time,
                price=price,
                status=OrderStatus.PAYMENT_PENDING
            )
            
            db.session.add(order)
            db.session.commit()
            
            flash(f'Order {order.order_number} created! Please complete payment.', 'success')
            return redirect(url_for('order_payment', order_id=order.id))
            
        except Exception as e:
            flash(f'Error creating order: {str(e)}', 'error')
    
    return render_template('customer/place_order.html')

@app.route('/order/<int:order_id>/payment', methods=['GET', 'POST'])
@login_required
def order_payment(order_id):
    order = Order.query.get_or_404(order_id)
    
    if order.customer_id != current_user.id:
        flash('Unauthorized access', 'error')
        return redirect(url_for('customer_dashboard'))
    
    if request.method == 'POST':
        payment_method = request.form.get('payment_method')
        
        # Simulate payment processing
        payment = Payment(
            order_id=order.id,
            amount=order.price,
            payment_method=payment_method,
            transaction_id=f"TXN-{uuid.uuid4().hex[:12].upper()}",
            status='completed',
            completed_at=datetime.utcnow()
        )
        
        order.status = OrderStatus.PAYMENT_CONFIRMED
        
        db.session.add(payment)
        db.session.commit()
        
        # Create notification
        notification = Notification(
            user_id=current_user.id,
            title='Payment Successful',
            message=f'Payment of ${order.price:.2f} received for order #{order.order_number}',
            type='order',
            order_id=order.id
        )
        db.session.add(notification)
        db.session.commit()
        
        flash('Payment successful! Your order is being processed.', 'success')
        return redirect(url_for('track_order', order_id=order.id))
    
    return render_template('customer/payment.html', order=order)

@app.route('/order/<int:order_id>/track')
@login_required
def track_order(order_id):
    order = Order.query.get_or_404(order_id)
    
    if order.customer_id != current_user.id and current_user.role == UserRole.CUSTOMER:
        flash('Unauthorized access', 'error')
        return redirect(url_for('customer_dashboard'))
    
    tracking_updates = TrackingUpdate.query.filter_by(order_id=order.id).order_by(TrackingUpdate.timestamp.desc()).all()
    
    # Get flight progress if in flight
    flight_progress = None
    if order.status == OrderStatus.IN_FLIGHT:
        flight_progress = DroneService.simulate_flight_progress(order)
    
    return render_template('customer/track_order.html', order=order, tracking_updates=tracking_updates, flight_progress=flight_progress)

@app.route('/my-orders')
@login_required
def my_orders():
    page = request.args.get('page', 1, type=int)
    orders = Order.query.filter_by(customer_id=current_user.id).order_by(Order.created_at.desc()).paginate(page=page, per_page=10)
    return render_template('customer/my_orders.html', orders=orders)

# ==================== ADMIN ROUTES ====================

@app.route('/admin')
@login_required
def admin_dashboard():
    if current_user.role not in [UserRole.ADMIN, UserRole.OPERATOR]:
        flash('Unauthorized access', 'error')
        return redirect(url_for('customer_dashboard'))
    
    # Get statistics
    drone_stats = DroneService.get_drone_statistics()
    
    order_stats = {
        'pending': Order.query.filter(Order.status.in_([OrderStatus.PAYMENT_CONFIRMED, OrderStatus.PENDING])).count(),
        'in_progress': Order.query.filter(Order.status.in_([OrderStatus.APPROVED, OrderStatus.DRONE_ASSIGNED, OrderStatus.IN_FLIGHT])).count(),
        'delivered_today': Order.query.filter(
            Order.status == OrderStatus.DELIVERED,
            Order.delivered_at >= datetime.utcnow().replace(hour=0, minute=0, second=0)
        ).count(),
        'total_revenue': db.session.query(db.func.sum(Payment.amount)).filter(Payment.status == 'completed').scalar() or 0
    }
    
    # Recent orders
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(10).all()
    
    # Active drones
    active_drones = Drone.query.filter(Drone.status.in_([DroneStatus.IN_FLIGHT, DroneStatus.ASSIGNED])).all()
    
    return render_template('admin/dashboard.html', 
                         drone_stats=drone_stats, 
                         order_stats=order_stats,
                         recent_orders=recent_orders,
                         active_drones=active_drones)

@app.route('/admin/orders')
@login_required
def admin_orders():
    if current_user.role not in [UserRole.ADMIN, UserRole.OPERATOR]:
        return redirect(url_for('customer_dashboard'))
    
    status_filter = request.args.get('status', 'all')
    page = request.args.get('page', 1, type=int)
    
    query = Order.query
    if status_filter != 'all':
        try:
            status = OrderStatus(status_filter)
            query = query.filter_by(status=status)
        except:
            pass
    
    orders = query.order_by(Order.created_at.desc()).paginate(page=page, per_page=20)
    return render_template('admin/orders.html', orders=orders, status_filter=status_filter)

@app.route('/admin/order/<int:order_id>')
@login_required
def admin_order_detail(order_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.OPERATOR]:
        return redirect(url_for('customer_dashboard'))
    
    order = Order.query.get_or_404(order_id)
    tracking_updates = TrackingUpdate.query.filter_by(order_id=order.id).order_by(TrackingUpdate.timestamp.desc()).all()
    available_drones = Drone.query.filter_by(status=DroneStatus.AVAILABLE).all()
    
    return render_template('admin/order_detail.html', order=order, tracking_updates=tracking_updates, available_drones=available_drones)

@app.route('/admin/order/<int:order_id>/approve', methods=['POST'])
@login_required
def approve_order(order_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.OPERATOR]:
        return jsonify({'error': 'Unauthorized'}), 403
    
    order = Order.query.get_or_404(order_id)
    
    if order.status != OrderStatus.PAYMENT_CONFIRMED:
        return jsonify({'error': 'Order cannot be approved'}), 400
    
    order.status = OrderStatus.APPROVED
    order.approved_at = datetime.utcnow()
    order.approved_by = current_user.id
    
    # Auto-assign drone
    drone, error = DroneService.assign_drone_to_order(order)
    
    if error:
        db.session.commit()
        return jsonify({'success': True, 'message': 'Order approved but no drone available', 'drone_assigned': False})
    
    return jsonify({'success': True, 'message': f'Order approved and drone {drone.name} assigned', 'drone_assigned': True})

@app.route('/admin/order/<int:order_id>/reject', methods=['POST'])
@login_required
def reject_order(order_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.OPERATOR]:
        return jsonify({'error': 'Unauthorized'}), 403
    
    order = Order.query.get_or_404(order_id)
    reason = request.json.get('reason', 'Order rejected by operator')
    
    order.status = OrderStatus.REJECTED
    order.rejection_reason = reason
    
    notification = Notification(
        user_id=order.customer_id,
        title='Order Rejected',
        message=f'Your order #{order.order_number} has been rejected. Reason: {reason}',
        type='order',
        order_id=order.id
    )
    db.session.add(notification)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Order rejected'})

@app.route('/admin/order/<int:order_id>/dispatch', methods=['POST'])
@login_required
def dispatch_order(order_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.OPERATOR]:
        return jsonify({'error': 'Unauthorized'}), 403
    
    order = Order.query.get_or_404(order_id)
    
    if order.status != OrderStatus.DRONE_ASSIGNED:
        return jsonify({'error': 'Order not ready for dispatch'}), 400
    
    success, error = DroneService.start_delivery(order)
    
    if error:
        return jsonify({'error': error}), 400
    
    return jsonify({'success': True, 'message': 'Delivery dispatched'})

@app.route('/admin/order/<int:order_id>/complete', methods=['POST'])
@login_required
def complete_order(order_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.OPERATOR]:
        return jsonify({'error': 'Unauthorized'}), 403
    
    order = Order.query.get_or_404(order_id)
    
    success, error = DroneService.complete_delivery(order)
    
    if error:
        return jsonify({'error': error}), 400
    
    return jsonify({'success': True, 'message': 'Delivery completed'})

@app.route('/admin/drones')
@login_required
def admin_drones():
    if current_user.role not in [UserRole.ADMIN, UserRole.OPERATOR]:
        return redirect(url_for('customer_dashboard'))
    
    drones = Drone.query.all()
    stats = DroneService.get_drone_statistics()
    return render_template('admin/drones.html', drones=drones, stats=stats)

@app.route('/admin/drone/<int:drone_id>')
@login_required
def admin_drone_detail(drone_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.OPERATOR]:
        return redirect(url_for('customer_dashboard'))
    
    drone = Drone.query.get_or_404(drone_id)
    recent_orders = Order.query.filter_by(drone_id=drone.id).order_by(Order.created_at.desc()).limit(10).all()
    return render_template('admin/drone_detail.html', drone=drone, recent_orders=recent_orders)

@app.route('/admin/drone/<int:drone_id>/status', methods=['POST'])
@login_required
def update_drone_status(drone_id):
    if current_user.role not in [UserRole.ADMIN, UserRole.OPERATOR]:
        return jsonify({'error': 'Unauthorized'}), 403
    
    drone = Drone.query.get_or_404(drone_id)
    new_status = request.json.get('status')
    
    try:
        drone.status = DroneStatus(new_status)
        db.session.commit()
        return jsonify({'success': True, 'message': f'Drone status updated to {new_status}'})
    except:
        return jsonify({'error': 'Invalid status'}), 400

@app.route('/admin/users')
@login_required
def admin_users():
    if current_user.role != UserRole.ADMIN:
        return redirect(url_for('admin_dashboard'))
    
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=users)

@app.route('/admin/logs')
@login_required
def admin_logs():
    if current_user.role not in [UserRole.ADMIN, UserRole.OPERATOR]:
        return redirect(url_for('customer_dashboard'))
    
    page = request.args.get('page', 1, type=int)
    logs = SystemLog.query.order_by(SystemLog.created_at.desc()).paginate(page=page, per_page=50)
    return render_template('admin/logs.html', logs=logs)

# ==================== API ROUTES ====================

@app.route('/api/calculate-price', methods=['POST'])
def api_calculate_price():
    data = request.json
    
    try:
        pickup_lat = float(data['pickup_lat'])
        pickup_lon = float(data['pickup_lon'])
        delivery_lat = float(data['delivery_lat'])
        delivery_lon = float(data['delivery_lon'])
        weight = float(data.get('weight', 1))
        priority = data.get('priority', 'standard')
        is_fragile = data.get('is_fragile', False)
        
        distance = DroneService.calculate_distance(pickup_lat, pickup_lon, delivery_lat, delivery_lon)
        price = DroneService.calculate_price(distance, weight, priority, is_fragile)
        estimated_time = DroneService.estimate_delivery_time(distance, priority)
        
        return jsonify({
            'distance': round(distance, 2),
            'price': price,
            'estimated_time': estimated_time,
            'currency': 'USD'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/order/<int:order_id>/tracking')
@login_required
def api_order_tracking(order_id):
    order = Order.query.get_or_404(order_id)
    
    if order.customer_id != current_user.id and current_user.role == UserRole.CUSTOMER:
        return jsonify({'error': 'Unauthorized'}), 403
    
    tracking_updates = [t.to_dict() for t in order.tracking_updates]
    flight_progress = None
    
    if order.status == OrderStatus.IN_FLIGHT:
        flight_progress = DroneService.simulate_flight_progress(order)
    
    return jsonify({
        'order': order.to_dict(),
        'tracking_updates': tracking_updates,
        'flight_progress': flight_progress
    })

@app.route('/api/notifications')
@login_required
def api_notifications():
    notifications = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(20).all()
    return jsonify([n.to_dict() for n in notifications])

@app.route('/api/notifications/<int:notification_id>/read', methods=['POST'])
@login_required
def api_mark_notification_read(notification_id):
    notification = Notification.query.get_or_404(notification_id)
    
    if notification.user_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    notification.is_read = True
    db.session.commit()
    return jsonify({'success': True})

@app.route('/api/drones/stats')
@login_required
def api_drone_stats():
    if current_user.role not in [UserRole.ADMIN, UserRole.OPERATOR]:
        return jsonify({'error': 'Unauthorized'}), 403
    
    return jsonify(DroneService.get_drone_statistics())

@app.route('/api/drones/locations')
@login_required
def api_drone_locations():
    if current_user.role not in [UserRole.ADMIN, UserRole.OPERATOR]:
        return jsonify({'error': 'Unauthorized'}), 403
    
    drones = Drone.query.filter(Drone.current_latitude.isnot(None)).all()
    return jsonify([{
        'id': d.id,
        'drone_id': d.drone_id,
        'name': d.name,
        'status': d.status.value,
        'lat': d.current_latitude,
        'lon': d.current_longitude,
        'battery': d.battery_level
    } for d in drones])

# ==================== INITIALIZATION ====================

def init_db():
    """Initialize database with sample data"""
    with app.app_context():
        db.create_all()
        
        # Check if already initialized
        if User.query.first():
            return
        
        # Create admin user
        admin = User(
            email='admin@dronedelivery.com',
            first_name='Admin',
            last_name='User',
            phone='+1234567890',
            role=UserRole.ADMIN
        )
        admin.set_password('admin123')
        db.session.add(admin)
        
        # Create operator user
        operator = User(
            email='operator@dronedelivery.com',
            first_name='John',
            last_name='Operator',
            phone='+1234567891',
            role=UserRole.OPERATOR
        )
        operator.set_password('operator123')
        db.session.add(operator)
        
        # Create sample customer
        customer = User(
            email='customer@example.com',
            first_name='Jane',
            last_name='Customer',
            phone='+1234567892',
            role=UserRole.CUSTOMER,
            address='123 Main Street',
            city='New York',
            latitude=40.7128,
            longitude=-74.0060
        )
        customer.set_password('customer123')
        db.session.add(customer)
        
        # Create sample drones
        drone_data = [
            {'drone_id': 'DRN-001', 'name': 'SkyHawk Alpha', 'model': 'DJI Matrice 300', 'lat': 40.7580, 'lon': -73.9855},
            {'drone_id': 'DRN-002', 'name': 'SkyHawk Beta', 'model': 'DJI Matrice 300', 'lat': 40.7484, 'lon': -73.9857},
            {'drone_id': 'DRN-003', 'name': 'Swift Eagle', 'model': 'DJI Matrice 600', 'lat': 40.7614, 'lon': -73.9776},
            {'drone_id': 'DRN-004', 'name': 'Phantom Express', 'model': 'DJI Phantom 4', 'lat': 40.7527, 'lon': -73.9772},
            {'drone_id': 'DRN-005', 'name': 'AeroSwift', 'model': 'Wingcopter 198', 'lat': 40.7489, 'lon': -73.9680},
            {'drone_id': 'DRN-006', 'name': 'CloudRunner', 'model': 'Wingcopter 198', 'lat': 40.7549, 'lon': -73.9840},
            {'drone_id': 'DRN-007', 'name': 'StormChaser', 'model': 'DJI Matrice 300', 'lat': 40.7425, 'lon': -73.9889},
            {'drone_id': 'DRN-008', 'name': 'NightHawk', 'model': 'DJI Matrice 600', 'lat': 40.7589, 'lon': -73.9751},
        ]
        
        for d in drone_data:
            drone = Drone(
                drone_id=d['drone_id'],
                name=d['name'],
                model=d['model'],
                status=DroneStatus.AVAILABLE,
                battery_level=100,
                max_payload=5.0,
                max_range=25.0,
                current_latitude=d['lat'],
                current_longitude=d['lon'],
                base_latitude=d['lat'],
                base_longitude=d['lon'],
                speed=50.0
            )
            db.session.add(drone)
        
        db.session.commit()
        print("Database initialized with sample data!")

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
