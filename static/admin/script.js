document.getElementById('login-btn').addEventListener('click', () => {
    const user = document.getElementById('username').value;
    const pass = document.getElementById('password').value;

    if (user === 'admin' && pass === 'admin') {
        alert('Login successful (Local check)');
        // In real app, call /api/v1/auth/login
    } else {
        alert('Invalid credentials');
    }
});
