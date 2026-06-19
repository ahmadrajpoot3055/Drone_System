# Drone Delivery System 🚁

A complete autonomous drone delivery platform built with Python Flask, featuring real-time tracking, automated drone assignment, and comprehensive admin management.

## Team Members
- **Muhammad Faizan (036)** - Group Lead
- **Ghafir Ehsan (054)**
- **Ahmad Usman (070)**
- **Inshrah Fatima (076)**

## Features

### Customer Features
- 📦 Place delivery orders with pickup/delivery locations
- 🗺️ Interactive map for location selection
- 💳 Simulated payment processing
- 📍 Real-time order tracking with live map
- 🔔 Notifications for order status updates
- 📋 Order history management

### Admin/Operator Features
- 📊 Comprehensive dashboard with statistics
- ✅ Order approval/rejection workflow
- 🚁 Drone fleet management
- 🛫 Manual dispatch control
- 👥 User management (Admin only)
- 📝 System logs and audit trail

### System Features
- 🤖 Automated drone assignment based on distance, battery, and payload
- 🛣️ AI-powered route optimization
- 📡 Real-time flight simulation
- 💾 SQLite database with full data persistence
- 🔐 User authentication and role-based access

## Technology Stack

| Component | Technology |
|-----------|------------|
| Backend | Python Flask |
| Database | SQLite with SQLAlchemy ORM |
| Frontend | Bootstrap 5, Jinja2 Templates |
| Maps | Leaflet.js with OpenStreetMap |
| Icons | Font Awesome |
| Authentication | Flask-Login |

## Installation

### Prerequisites
- Python 3.8+
- pip package manager

### Setup

1. **Extract the project:**
   ```bash
   unzip drone_delivery_system.zip
   cd drone_system
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application:**
   ```bash
   cd backend
   python app.py
   ```

4. **Access the application:**
   Open your browser and go to: `http://localhost:5000`

## Demo Credentials

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@dronedelivery.com | admin123 |
| Operator | operator@dronedelivery.com | operator123 |
| Customer | customer@example.com | customer123 |

## Project Structure

```
drone_system/
├── backend/
│   ├── app.py              # Main Flask application
│   ├── models/
│   │   └── models.py       # Database models
│   └── services/
│       └── drone_service.py # Drone operations logic
├── frontend/
│   ├── templates/
│   │   ├── admin/          # Admin dashboard pages
│   │   ├── customer/       # Customer pages
│   │   ├── base.html       # Base template
│   │   └── ...
│   └── static/
│       ├── css/style.css   # Custom styles
│       └── js/main.js      # JavaScript utilities
└── requirements.txt
```

## Database Models

- **User** - Customer, Operator, Admin accounts
- **Drone** - Fleet management
- **Order** - Delivery orders
- **Payment** - Payment transactions
- **TrackingUpdate** - Real-time tracking events
- **Notification** - User notifications
- **SystemLog** - Audit trail

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/calculate-price` | POST | Calculate delivery price |
| `/api/order/<id>/tracking` | GET | Get order tracking data |
| `/api/notifications` | GET | Get user notifications |
| `/api/drones/stats` | GET | Get drone fleet statistics |
| `/api/drones/locations` | GET | Get drone positions |

## Order Workflow

1. **Customer places order** → Status: `PENDING`
2. **Payment processed** → Status: `PAYMENT_CONFIRMED`
3. **Operator approves** → Status: `APPROVED`
4. **Drone assigned** → Status: `DRONE_ASSIGNED`
5. **Dispatch initiated** → Status: `IN_FLIGHT`
6. **Delivery completed** → Status: `DELIVERED`

## Screenshots

The application includes:
- Modern landing page with animated drone
- Interactive order placement with map
- Real-time tracking dashboard
- Admin control panel
- Fleet management interface

## Course Information
- **Course:** Software Engineering
- **Section:** BSDS - 3A
- **Date:** December 2024

## License
This project is created for educational purposes as part of the Software Engineering course.

---

*Made with ❤️ by Team DroneDeliver*
