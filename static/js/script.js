// Global utility functions
document.addEventListener('DOMContentLoaded', function() {
    // Auto-hide alerts after 5 seconds
    setTimeout(function() {
        const alerts = document.querySelectorAll('.alert:not(.alert-permanent)');
        alerts.forEach(function(alert) {
            try {
                const bsAlert = new bootstrap.Alert(alert);
                bsAlert.close();
            } catch (e) {
                console.log('Error closing alert:', e);
            }
        });
    }, 5000);
    
    // Initialize all tooltips
    try {
        const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
        tooltipTriggerList.map(function(tooltipTriggerEl) {
            return new bootstrap.Tooltip(tooltipTriggerEl);
        });
    } catch (e) {
        console.log('Error initializing tooltips:', e);
    }
    
    // Initialize all popovers
    try {
        const popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
        popoverTriggerList.map(function(popoverTriggerEl) {
            return new bootstrap.Popover(popoverTriggerEl);
        });
    } catch (e) {
        console.log('Error initializing popovers:', e);
    }
    
    // Format currency inputs
    const currencyInputs = document.querySelectorAll('input[type="number"].currency-input');
    currencyInputs.forEach(function(input) {
        input.addEventListener('blur', function() {
            if (this.value) {
                this.value = parseFloat(this.value).toFixed(2);
            }
        });
    });
    
    // Confirm delete actions
    const deleteButtons = document.querySelectorAll('.delete-confirm');
    deleteButtons.forEach(function(button) {
        button.addEventListener('click', function(e) {
            if (!confirm('Are you sure you want to delete this item? This action cannot be undone.')) {
                e.preventDefault();
            }
        });
    });
    
    // Date picker initialization if using flatpickr
    const datePickers = document.querySelectorAll('.datepicker');
    if (datePickers.length > 0 && typeof flatpickr !== 'undefined') {
        flatpickr(datePickers, {
            dateFormat: 'Y-m-d',
            allowInput: true
        });
    }
    
    // Theme toggle
    const themeToggle = document.querySelector('#theme-toggle');
    if (themeToggle) {
        themeToggle.addEventListener('click', function(e) {
            e.preventDefault();
            toggleDarkMode();
        });
    }
});

// Format number as currency
function formatCurrency(amount, currency = 'USD') {
    try {
        return new Intl.NumberFormat('en-US', {
            style: 'currency',
            currency: currency
        }).format(amount || 0);
    } catch (e) {
        return currency + ' ' + parseFloat(amount || 0).toFixed(2);
    }
}

// Format date
function formatDate(date) {
    try {
        return new Date(date).toLocaleDateString('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric'
        });
    } catch (e) {
        return date || 'N/A';
    }
}

// Show loading spinner
function showLoading(selector) {
    const element = document.querySelector(selector);
    if (element) {
        element.innerHTML = '<div class="spinner"></div>';
        element.classList.add('loading');
    }
}

// Hide loading spinner
function hideLoading(selector, content) {
    const element = document.querySelector(selector);
    if (element) {
        element.innerHTML = content;
        element.classList.remove('loading');
    }
}

// Export data to CSV
function exportToCSV(data, filename) {
    try {
        if (!data || !data.length) {
            alert('No data to export');
            return;
        }
        
        const headers = Object.keys(data[0]);
        const csv = [
            headers.join(','),
            ...data.map(row => 
                headers.map(header => {
                    const value = row[header];
                    return typeof value === 'string' && value.includes(',') 
                        ? `"${value}"` 
                        : value;
                }).join(',')
            )
        ].join('\n');
        
        const blob = new Blob([csv], { type: 'text/csv' });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename || 'export.csv';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
    } catch (e) {
        console.error('Error exporting to CSV:', e);
        alert('Error exporting data');
    }
}

// Print report
function printReport() {
    try {
        window.print();
    } catch (e) {
        console.error('Error printing:', e);
        alert('Error printing report');
    }
}

// Dark mode toggle
function toggleDarkMode() {
    const html = document.documentElement;
    const currentTheme = html.getAttribute('data-theme') || 'light';
    const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
    
    html.setAttribute('data-theme', newTheme);
    
    try {
        localStorage.setItem('theme', newTheme);
        
        // Update any charts
        updateChartColors();
        
        // Dispatch event for other components
        window.dispatchEvent(new CustomEvent('themeChanged', { detail: { theme: newTheme } }));
    } catch (e) {
        console.error('Error saving theme:', e);
    }
}

// Update chart colors when theme changes
function updateChartColors() {
    const charts = Chart.instances;
    if (charts) {
        Object.values(charts).forEach(chart => {
            if (chart.options.plugins?.legend?.labels) {
                chart.options.plugins.legend.labels.color = getComputedStyle(document.body).getPropertyValue('--text-color').trim();
            }
            if (chart.options.scales?.x?.ticks) {
                chart.options.scales.x.ticks.color = getComputedStyle(document.body).getPropertyValue('--text-color').trim();
            }
            if (chart.options.scales?.y?.ticks) {
                chart.options.scales.y.ticks.color = getComputedStyle(document.body).getPropertyValue('--text-color').trim();
            }
            chart.update();
        });
    }
}

// Load saved theme
try {
    const savedTheme = localStorage.getItem('theme');
    if (savedTheme) {
        document.documentElement.setAttribute('data-theme', savedTheme);
    } else {
        // Check system preference
        const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
        if (prefersDark) {
            document.documentElement.setAttribute('data-theme', 'dark');
        }
    }
} catch (e) {
    console.error('Error loading saved theme:', e);
}

// Listen for system theme changes
try {
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', e => {
        if (!localStorage.getItem('theme')) {
            document.documentElement.setAttribute('data-theme', e.matches ? 'dark' : 'light');
        }
    });
} catch (e) {
    console.error('Error setting up theme listener:', e);
}

// Debounce function for search inputs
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

// Validate email
function isValidEmail(email) {
    const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return re.test(email);
}

// Validate password strength
function isStrongPassword(password) {
    return password.length >= 8;
}

// Format number with commas
function numberWithCommas(x) {
    return x.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

// Get URL parameters
function getUrlParams() {
    const params = {};
    const queryString = window.location.search;
    const urlParams = new URLSearchParams(queryString);
    
    for (const [key, value] of urlParams) {
        params[key] = value;
    }
    
    return params;
}