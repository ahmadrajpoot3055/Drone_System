import math
import random
import json
from datetime import datetime, timedelta
from models.models import db, Drone, Order, DroneStatus, OrderStatus, TrackingUpdate, Notification, SystemLog

class DroneService:
    """Service for drone operations, route optimization, and assignment"""
    
    BASE_PRICE_PER_KM = 2.50
    EXPRESS_MULTIPLIER = 1.5
    PREMIUM_MULTIPLIER = 2.0
    FRAGILE_SURCHARGE = 5.0
    WEIGHT_SURCHARGE_PER_KG = 1.0
    
    @staticmethod
    def calculate_distance(lat1, lon1, lat2, lon2):
        """Calculate distance between two points using Haversine formula"""
        R = 6371  # Earth's radius in km
        
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)
        
        a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        
        return R * c
    
    @staticmethod
    def calculate_price(distance, weight, priority='standard', is_fragile=False):
        """Calculate delivery price based on distance, weight, and priority"""
        base_price = distance * DroneService.BASE_PRICE_PER_KM
        
        # Apply priority multiplier
        if priority == 'express':
            base_price *= DroneService.EXPRESS_MULTIPLIER
        elif priority == 'premium':
            base_price *= DroneService.PREMIUM_MULTIPLIER
        
        # Add weight surcharge for packages over 1kg
        if weight > 1:
            base_price += (weight - 1) * DroneService.WEIGHT_SURCHARGE_PER_KG
        
        # Add fragile surcharge
        if is_fragile:
            base_price += DroneService.FRAGILE_SURCHARGE
        
        # Minimum price
        return max(round(base_price, 2), 5.0)
    
    @staticmethod
    def estimate_delivery_time(distance, priority='standard'):
        """Estimate delivery time in minutes"""
        avg_speed = 50  # km/h
        base_time = (distance / avg_speed) * 60  # Convert to minutes
        
        # Add processing time
        processing_time = 10 if priority == 'premium' else (15 if priority == 'express' else 20)
        
        return int(base_time + processing_time)
    
    @staticmethod
    def find_available_drone(pickup_lat, pickup_lon, weight):
        """Find the best available drone for delivery"""
        available_drones = Drone.query.filter(
            Drone.status == DroneStatus.AVAILABLE,
            Drone.battery_level >= 30,
            Drone.max_payload >= weight
        ).all()
        
        if not available_drones:
            return None
        
        # Find closest drone to pickup location
        best_drone = None
        min_distance = float('inf')
        
        for drone in available_drones:
            if drone.current_latitude and drone.current_longitude:
                distance = DroneService.calculate_distance(
                    drone.current_latitude, drone.current_longitude,
                    pickup_lat, pickup_lon
                )
                if distance < min_distance:
                    min_distance = distance
                    best_drone = drone
        
        return best_drone
    
    @staticmethod
    def generate_route(pickup_lat, pickup_lon, delivery_lat, delivery_lon):
        """Generate flight route with waypoints"""
        waypoints = []
        
        # Start point (pickup)
        waypoints.append({
            'lat': pickup_lat,
            'lon': pickup_lon,
            'altitude': 0,
            'type': 'pickup'
        })
        
        # Ascend to cruising altitude
        waypoints.append({
            'lat': pickup_lat,
            'lon': pickup_lon,
            'altitude': 100,
            'type': 'ascend'
        })
        
        # Generate intermediate waypoints
        num_waypoints = 5
        for i in range(1, num_waypoints):
            ratio = i / num_waypoints
            lat = pickup_lat + (delivery_lat - pickup_lat) * ratio
            lon = pickup_lon + (delivery_lon - pickup_lon) * ratio
            # Add slight variation for realistic path
            lat += random.uniform(-0.001, 0.001)
            lon += random.uniform(-0.001, 0.001)
            waypoints.append({
                'lat': lat,
                'lon': lon,
                'altitude': 100,
                'type': 'cruise'
            })
        
        # Descend for delivery
        waypoints.append({
            'lat': delivery_lat,
            'lon': delivery_lon,
            'altitude': 50,
            'type': 'descend'
        })
        
        # Landing
        waypoints.append({
            'lat': delivery_lat,
            'lon': delivery_lon,
            'altitude': 0,
            'type': 'delivery'
        })
        
        return json.dumps(waypoints)
    
    @staticmethod
    def assign_drone_to_order(order):
        """Assign an available drone to an order"""
        drone = DroneService.find_available_drone(
            order.pickup_latitude,
            order.pickup_longitude,
            order.package_weight
        )
        
        if not drone:
            return None, "No available drones at this time"
        
        # Calculate route
        route = DroneService.generate_route(
            order.pickup_latitude, order.pickup_longitude,
            order.delivery_latitude, order.delivery_longitude
        )
        
        # Update order
        order.drone_id = drone.id
        order.route_data = route
        order.status = OrderStatus.DRONE_ASSIGNED
        
        # Update drone status
        drone.status = DroneStatus.ASSIGNED
        
        # Create tracking update
        tracking = TrackingUpdate(
            order_id=order.id,
            status='drone_assigned',
            message=f'Drone {drone.name} has been assigned to your delivery',
            latitude=drone.current_latitude,
            longitude=drone.current_longitude,
            battery_level=drone.battery_level
        )
        db.session.add(tracking)
        
        # Create notification
        notification = Notification(
            user_id=order.customer_id,
            title='Drone Assigned',
            message=f'Drone {drone.name} has been assigned to order #{order.order_number}',
            type='delivery',
            order_id=order.id
        )
        db.session.add(notification)
        
        # Log event
        log = SystemLog(
            event_type='drone_assignment',
            description=f'Drone {drone.drone_id} assigned to order {order.order_number}',
            drone_id=drone.id,
            order_id=order.id
        )
        db.session.add(log)
        
        db.session.commit()
        
        return drone, None
    
    @staticmethod
    def start_delivery(order):
        """Start the delivery flight"""
        if not order.drone:
            return False, "No drone assigned"
        
        drone = order.drone
        drone.status = DroneStatus.IN_FLIGHT
        order.status = OrderStatus.IN_FLIGHT
        order.dispatched_at = datetime.utcnow()
        
        # Update drone position to pickup location
        drone.current_latitude = order.pickup_latitude
        drone.current_longitude = order.pickup_longitude
        
        # Create tracking update
        tracking = TrackingUpdate(
            order_id=order.id,
            status='in_flight',
            message='Your package is on its way!',
            latitude=order.pickup_latitude,
            longitude=order.pickup_longitude,
            battery_level=drone.battery_level,
            altitude=0,
            speed=0
        )
        db.session.add(tracking)
        
        # Create notification
        notification = Notification(
            user_id=order.customer_id,
            title='Package Dispatched',
            message=f'Your order #{order.order_number} is now in flight!',
            type='delivery',
            order_id=order.id
        )
        db.session.add(notification)
        
        # Log event
        log = SystemLog(
            event_type='delivery_started',
            description=f'Delivery started for order {order.order_number}',
            drone_id=drone.id,
            order_id=order.id
        )
        db.session.add(log)
        
        db.session.commit()
        return True, None
    
    @staticmethod
    def complete_delivery(order):
        """Mark delivery as completed"""
        if not order.drone:
            return False, "No drone assigned"
        
        drone = order.drone
        
        # Update order
        order.status = OrderStatus.DELIVERED
        order.delivered_at = datetime.utcnow()
        
        # Update drone
        drone.status = DroneStatus.AVAILABLE
        drone.current_latitude = order.delivery_latitude
        drone.current_longitude = order.delivery_longitude
        drone.total_flights += 1
        drone.total_distance += order.distance or 0
        drone.battery_level = max(10, drone.battery_level - random.randint(10, 25))
        
        # Create tracking update
        tracking = TrackingUpdate(
            order_id=order.id,
            status='delivered',
            message='Package delivered successfully!',
            latitude=order.delivery_latitude,
            longitude=order.delivery_longitude,
            battery_level=drone.battery_level,
            altitude=0,
            speed=0
        )
        db.session.add(tracking)
        
        # Create notification
        notification = Notification(
            user_id=order.customer_id,
            title='Package Delivered!',
            message=f'Your order #{order.order_number} has been delivered successfully!',
            type='delivery',
            order_id=order.id
        )
        db.session.add(notification)
        
        # Log event
        log = SystemLog(
            event_type='delivery_completed',
            description=f'Delivery completed for order {order.order_number}',
            drone_id=drone.id,
            order_id=order.id
        )
        db.session.add(log)
        
        db.session.commit()
        return True, None
    
    @staticmethod
    def simulate_flight_progress(order):
        """Simulate drone flight progress for demo purposes"""
        if order.status != OrderStatus.IN_FLIGHT or not order.route_data:
            return None
        
        try:
            waypoints = json.loads(order.route_data)
        except:
            return None
        
        # Find current progress based on time
        if not order.dispatched_at:
            return None
        
        elapsed = (datetime.utcnow() - order.dispatched_at).total_seconds()
        total_time = (order.estimated_time or 30) * 60  # Convert to seconds
        
        progress = min(elapsed / total_time, 1.0)
        waypoint_index = int(progress * (len(waypoints) - 1))
        
        if waypoint_index >= len(waypoints):
            waypoint_index = len(waypoints) - 1
        
        current_waypoint = waypoints[waypoint_index]
        
        return {
            'progress': progress * 100,
            'current_lat': current_waypoint['lat'],
            'current_lon': current_waypoint['lon'],
            'altitude': current_waypoint['altitude'],
            'waypoint_type': current_waypoint['type'],
            'estimated_remaining': int(total_time * (1 - progress) / 60)
        }
    
    @staticmethod
    def get_drone_statistics():
        """Get overall drone fleet statistics"""
        total_drones = Drone.query.count()
        available = Drone.query.filter_by(status=DroneStatus.AVAILABLE).count()
        in_flight = Drone.query.filter_by(status=DroneStatus.IN_FLIGHT).count()
        charging = Drone.query.filter_by(status=DroneStatus.CHARGING).count()
        maintenance = Drone.query.filter_by(status=DroneStatus.MAINTENANCE).count()
        
        total_deliveries = Order.query.filter_by(status=OrderStatus.DELIVERED).count()
        total_distance = db.session.query(db.func.sum(Drone.total_distance)).scalar() or 0
        
        return {
            'total_drones': total_drones,
            'available': available,
            'in_flight': in_flight,
            'charging': charging,
            'maintenance': maintenance,
            'total_deliveries': total_deliveries,
            'total_distance_km': round(total_distance, 2)
        }
