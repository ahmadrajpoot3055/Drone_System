// DroneDeliver - Main JavaScript

document.addEventListener('DOMContentLoaded', function() {
    // Load notifications
    loadNotifications();
    
    // Auto-refresh notifications every 30 seconds
    setInterval(loadNotifications, 30000);
});

// Load user notifications
function loadNotifications() {
    fetch('/api/notifications')
        .then(res => {
            if (!res.ok) return;
            return res.json();
        })
        .then(data => {
            if (!data) return;
            
            const unread = data.filter(n => !n.is_read);
            const badge = document.getElementById('notifCount');
            const list = document.getElementById('notifList');
            
            if (badge) {
                if (unread.length > 0) {
                    badge.textContent = unread.length;
                    badge.style.display = 'inline';
                } else {
                    badge.style.display = 'none';
                }
            }
            
            if (list) {
                if (data.length === 0) {
                    list.innerHTML = '<div class="dropdown-item text-muted">No notifications</div>';
                } else {
                    list.innerHTML = data.slice(0, 5).map(n => `
                        <a class="dropdown-item ${n.is_read ? '' : 'bg-light'}" href="#" onclick="markRead(${n.id})">
                            <div class="d-flex align-items-start">
                                <i class="fas fa-${n.type === 'delivery' ? 'truck' : 'bell'} me-2 mt-1 text-${n.type === 'delivery' ? 'primary' : 'info'}"></i>
                                <div>
                                    <strong class="d-block">${n.title}</strong>
                                    <small class="text-muted">${n.message.substring(0, 50)}...</small>
                                </div>
                            </div>
                        </a>
                    `).join('');
                }
            }
        })
        .catch(err => console.log('Notifications not available'));
}

// Mark notification as read
function markRead(notifId) {
    fetch(`/api/notifications/${notifId}/read`, { method: 'POST' })
        .then(() => loadNotifications());
}

// Format currency
function formatCurrency(amount) {
    return '$' + parseFloat(amount).toFixed(2);
}

// Format date
function formatDate(dateStr) {
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', { 
        month: 'short', 
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
}

// Show toast notification
function showToast(message, type = 'info') {
    const toastContainer = document.getElementById('toastContainer') || createToastContainer();
    
    const toast = document.createElement('div');
    toast.className = `toast align-items-center text-white bg-${type} border-0`;
    toast.setAttribute('role', 'alert');
    toast.innerHTML = `
        <div class="d-flex">
            <div class="toast-body">${message}</div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>
    `;
    
    toastContainer.appendChild(toast);
    const bsToast = new bootstrap.Toast(toast);
    bsToast.show();
    
    toast.addEventListener('hidden.bs.toast', () => toast.remove());
}

function createToastContainer() {
    const container = document.createElement('div');
    container.id = 'toastContainer';
    container.className = 'toast-container position-fixed bottom-0 end-0 p-3';
    document.body.appendChild(container);
    return container;
}

// Confirm dialog
function confirmAction(message, callback) {
    if (confirm(message)) {
        callback();
    }
}

// API helper
async function apiCall(url, method = 'GET', data = null) {
    const options = {
        method,
        headers: { 'Content-Type': 'application/json' }
    };
    
    if (data) {
        options.body = JSON.stringify(data);
    }
    
    const response = await fetch(url, options);
    return response.json();
}

// Debounce function
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Initialize tooltips
document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(el => {
    new bootstrap.Tooltip(el);
});

// Form validation
document.querySelectorAll('form').forEach(form => {
    form.addEventListener('submit', function(e) {
        if (!form.checkValidity()) {
            e.preventDefault();
            e.stopPropagation();
        }
        form.classList.add('was-validated');
    });
});

// Auto-hide alerts after 5 seconds
document.querySelectorAll('.alert-dismissible').forEach(alert => {
    setTimeout(() => {
        const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
        bsAlert.close();
    }, 5000);
});

console.log('DroneDeliver - System Initialized');
