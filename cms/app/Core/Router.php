<?php
declare(strict_types=1);

namespace App\Core;

final class Router {
    public static function dispatch(): void {
        $method = strtoupper($_SERVER['REQUEST_METHOD'] ?? 'GET');
        $path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
        $path = rtrim($path, '/') ?: '/';

        if ($method === 'GET' && $path === '/') {
            self::home();
            return;
        }
        if ($method === 'GET' && $path === '/login') {
            self::loginForm();
            return;
        }
        if ($method === 'POST' && $path === '/login') {
            self::login();
            return;
        }
        if ($method === 'POST' && $path === '/logout') {
            self::logout();
            return;
        }
        if ($method === 'GET' && $path === '/dashboard') {
            Auth::requireLogin();
            self::dashboard();
            return;
        }
        if ($method === 'GET' && $path === '/health') {
            header('Content-Type: application/json');
            echo json_encode(['status' => 'ok', 'php' => PHP_VERSION]);
            return;
        }
        http_response_code(404);
        echo '<!doctype html><meta charset="utf-8"><title>Not found</title><h1>404 — Page not found</h1><p><a href="/">Home</a></p>';
    }

    private static function home(): void {
        if (Auth::check()) {
            header('Location: /dashboard');
            exit;
        }
        self::pageStart('College Management System');
        echo '<section class="hero"><span class="eyebrow">COLLEGE MANAGEMENT SYSTEM</span><h1>One secure place for college operations.</h1><p>Academic administration, student services, staff workflows, library and hostel operations — built around role-based access.</p><a class="button" href="/login">Sign in to portal</a></section>';
        echo '<div class="grid"><article><h3>Academic workflows</h3><p>Prepare for admissions, classes, attendance and examinations.</p></article><article><h3>Secure access</h3><p>Permissions are checked on the server for protected actions.</p></article><article><h3>Modular foundation</h3><p>Start with authentication and extend each module in tested stages.</p></article></div>';
        self::pageEnd();
    }

    private static function loginForm(?string $error = null): void {
        if (Auth::check()) {
            header('Location: /dashboard');
            exit;
        }
        self::pageStart('Sign in');
        echo '<section class="auth-card"><h1>Sign in</h1><p class="muted">Use your college account to continue.</p>';
        if ($error) echo '<div class="alert">' . Security::e($error) . '</div>';
        if (isset($_GET['expired'])) echo '<div class="alert">Your session expired. Please sign in again.</div>';
        echo '<form method="post" action="/login" autocomplete="on"><input type="hidden" name="_csrf" value="' . Security::e(Security::csrfToken()) . '"><label for="email">Email address</label><input id="email" name="email" type="email" required maxlength="190" autocomplete="username"><label for="password">Password</label><input id="password" name="password" type="password" required autocomplete="current-password"><button class="button" type="submit">Sign in</button></form></section>';
        self::pageEnd();
    }

    private static function login(): void {
        if (!Security::verifyCsrf($_POST['_csrf'] ?? null)) {
            http_response_code(419);
            self::loginForm('The form expired or its security token was invalid. Refresh and try again.');
            return;
        }
        $email = strtolower(trim((string) ($_POST['email'] ?? '')));
        $password = (string) ($_POST['password'] ?? '');
        if (!filter_var($email, FILTER_VALIDATE_EMAIL) || strlen($password) > 4096) {
            self::loginForm('Invalid email or password.');
            return;
        }

        $pdo = Database::connection();
        // Basic per-email rate limit: 5 failed attempts in the last 15 minutes.
        $limit = $pdo->prepare('SELECT COUNT(*) FROM login_attempts WHERE email = ? AND succeeded = 0 AND attempted_at >= (NOW() - INTERVAL 15 MINUTE)');
        $limit->execute([$email]);
        if ((int) $limit->fetchColumn() >= 5) {
            self::loginForm('Too many failed attempts. Please wait 15 minutes before trying again.');
            return;
        }

        $stmt = $pdo->prepare("SELECT id, full_name, email, password_hash, status FROM users WHERE email = ? LIMIT 1");
        $stmt->execute([$email]);
        $user = $stmt->fetch();
        $valid = $user && $user['status'] === 'active' && password_verify($password, $user['password_hash']);

        $attempt = $pdo->prepare('INSERT INTO login_attempts (email, ip_address, succeeded) VALUES (?, ?, ?)');
        $attempt->execute([$email, Security::clientIp(), $valid ? 1 : 0]);

        if (!$valid) {
            usleep(250000);
            self::loginForm('Invalid email or password, or the account is inactive.');
            return;
        }

        session_regenerate_id(true);
        $_SESSION['user_id'] = (int) $user['id'];
        $_SESSION['user_name'] = $user['full_name'];
        $_SESSION['user_email'] = $user['email'];
        $_SESSION['roles'] = Auth::refreshRoles((int) $user['id']);
        $_SESSION['created_at'] = time();
        $_SESSION['last_activity'] = time();

        $update = $pdo->prepare('UPDATE users SET last_login_at = NOW() WHERE id = ?');
        $update->execute([(int) $user['id']]);
        Security::audit('auth.login', 'user', (string) $user['id']);
        header('Location: /dashboard');
        exit;
    }

    private static function logout(): void {
        if (!Security::verifyCsrf($_POST['_csrf'] ?? null)) {
            http_response_code(419);
            echo 'Invalid CSRF token. Return to the dashboard and try again.';
            return;
        }
        Auth::logout();
        header('Location: /login');
        exit;
    }

    private static function dashboard(): void {
        $name = Security::e((string) ($_SESSION['user_name'] ?? 'User'));
        $roles = Auth::roles();
        self::pageStart('Dashboard');
        echo '<div class="dashboard-head"><div><span class="eyebrow">SECURE PORTAL</span><h1>Welcome, ' . $name . '</h1><p class="muted">This foundation displays the roles assigned to your account.</p></div><form method="post" action="/logout"><input type="hidden" name="_csrf" value="' . Security::e(Security::csrfToken()) . '"><button class="button button-light" type="submit">Sign out</button></form></div>';
        echo '<div class="grid">';
        echo '<article><span class="card-icon">01</span><h3>Your roles</h3><p>' . Security::e($roles ? implode(', ', $roles) : 'No roles assigned') . '</p></article>';
        echo '<article><span class="card-icon">02</span><h3>Authorization</h3><p>Protected routes must use server-side permission checks.</p></article>';
        echo '<article><span class="card-icon">03</span><h3>Next modules</h3><p>Academic records, admissions, finance, library and hostel will be added in later phases.</p></article>';
        echo '</div>';
        if (Auth::can('audit_logs.read')) {
            echo '<section class="panel"><h2>Security foundation</h2><p>Your account has the permission to review audit logs. The audit viewer itself will be implemented in a later stage.</p></section>';
        }
        self::pageEnd();
    }

    private static function pageStart(string $title): void {
        $app = Security::e((string) env_value('APP_NAME', 'College Management System'));
        $title = Security::e($title);
        echo '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light"><title>' . $title . ' | ' . $app . '</title><link rel="stylesheet" href="/assets/css/app.css"></head><body><header class="topbar"><a class="brand" href="/"><span class="brand-mark">C</span><span>' . $app . '<small>Digital campus foundation</small></span></a><span class="status"><i></i> Secure portal starter</span></header><main class="container">';
    }

    private static function pageEnd(): void {
        echo '</main><footer class="footer">College Management System · Foundation release · Secure your deployment before public use.</footer></body></html>';
    }
}
