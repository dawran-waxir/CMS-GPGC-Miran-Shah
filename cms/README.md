# College Management System — Phase 2 Foundation

This is a runnable starter foundation for the CMS, not the complete multi-module production system. It includes a custom PHP MVC-style front controller, PDO database access, session authentication, role/permission checks, CSRF protection, audit logging, migrations/schema, and seeded demo roles.

## Requirements
- PHP 8.2+ with PDO MySQL
- MySQL 8+
- Composer (optional for this starter)
- Apache with `public/` as the document root, or PHP's built-in server for local testing

## Setup
1. Create a MySQL database, for example `college_management`.
2. Copy `.env.example` to `.env` and set the database values.
3. Import `database/schema.sql`.
4. Create the first administrator using the secure CLI seeder:
   ```bash
   php database/seed_admin.php admin@example.com "ChangeThis-Strong-Password" "System Administrator"
   ```
   This creates a Super Admin role assignment. Use a strong, unique password.
5. Point the web server document root to `public/`.
6. For local testing only, from the project directory run:
   ```bash
   php -S 127.0.0.1:8000 -t public
   ```
   Open `http://127.0.0.1:8000`.

## Configuration
The starter includes a minimal `.env` parser in `config/bootstrap.php` so it does not require a third-party package. `.env` is ignored by Git. Keep real secrets out of source control.

## Included
- Login/logout with `password_hash()` / `password_verify()`
- Session ID regeneration on login
- Role-based and permission-based middleware helpers
- Deny-by-default permission check
- CSRF token generation and validation
- PDO prepared statements
- Audit log helper
- Basic dashboard showing the logged-in user's roles
- SQL tables for users, roles, permissions, user-role assignments, role permissions, audit logs, and sessions/login attempts
- CLI seeder for the first Super Admin

## Important limitations
This is the first runnable foundation only. It does not yet implement admissions, academics, fees, payroll, library circulation, hostel allocation, notifications, content management, email/SMS, or a complete test suite. Do not deploy it publicly until HTTPS, server configuration, operational logging, rate limiting, backups, and security review are completed. Add features in small tested increments.
