/*
 * QuickBite Canteen System Custom JavaScript
 */

document.addEventListener('DOMContentLoaded', function() {
    console.log("QuickBite Frontend scripts loaded.");
    
    // --- 1. Registration Role Toggler Initialization ---
    const roleSelect = document.getElementById('role');
    if (roleSelect) {
        toggleRoleFields(roleSelect.value);
        roleSelect.addEventListener('change', function() {
            toggleRoleFields(this.value);
        });

        // Attach password validation listener (Assumes 'confirm_password' field exists)
        const regForm = roleSelect.closest('form');
        if (regForm) {
            regForm.addEventListener('submit', validateRegistrationForm);
        }
    }

    // --- 2. Dynamic Search/Filter for Order Food Page ---
    const searchInput = document.getElementById('menuSearch');
    if (searchInput) {
        searchInput.addEventListener('keyup', dynamicMenuSearch);
    }
});

/**
 * Toggles the visibility and required status of fields 
 * on the registration form based on the selected role (user/staff).
 */
function toggleRoleFields(role) {
    const userFields = document.getElementById('user_fields');
    const staffFields = document.getElementById('staff_fields');
    const canteenStore = document.getElementById('canteen_store');
    const department = document.getElementById('department');

    if (role === 'staff') {
        if (userFields) userFields.style.display = 'none';
        if (staffFields) staffFields.style.display = 'block';
        if (canteenStore) canteenStore.required = true;
        if (department) department.required = false;

    } else { // 'user'
        if (userFields) userFields.style.display = 'block';
        if (staffFields) staffFields.style.display = 'none';
        if (canteenStore) canteenStore.required = false;
        if (department) department.required = true; 
    }
}

/**
 * Validates the registration form, checking if passwords match.
 */
function validateRegistrationForm(event) {
    const password = document.getElementById('password');
    const confirmPassword = document.getElementById('confirm_password'); 

    // Assuming we have both fields (needs to be added to register.html)
    if (password && confirmPassword) {
        if (password.value !== confirmPassword.value) {
            alert('Error: Passwords do not match!');
            event.preventDefault(); 
            password.focus();
            return false;
        }
        
        if (password.value.length < 6) {
             alert('Error: Password must be at least 6 characters long.');
             event.preventDefault(); 
             password.focus();
             return false;
        }
    }
    return true;
}

/**
 * Filters the menu items displayed on the 'order_food.html' page based on user input.
 */
function dynamicMenuSearch() {
    const filter = document.getElementById('menuSearch').value.toUpperCase();
    const itemCards = document.querySelectorAll('.food-item-card');
    
    itemCards.forEach(card => {
        const itemNameElement = card.querySelector('.card-title');
        
        if (itemNameElement) {
            const itemName = itemNameElement.textContent || itemNameElement.innerText;
            if (itemName.toUpperCase().indexOf(filter) > -1) {
                card.closest('.col-xl-4, .col-lg-6, .col-md-6').style.display = ""; // Show the parent column
            } else {
                card.closest('.col-xl-4, .col-lg-6, .col-md-6').style.display = "none"; // Hide the parent column
            }
        }
    });
}