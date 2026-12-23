<?php
declare(strict_types=1);

namespace App\Core;

final class Auth {
    public static function check(): bool {
        return isset($_SESSION['user_id']) && is_int($_SESSION['user_id']);
    }

    public static function id(): ?int {
        return self::check() ? (int) $_SESSION['user_id'] : null;
    }

    public static function requireLogin(): void {
        if (!self::check()) {
            header('Location: /login');
            exit;
        }
        // Absolute session lifetime: 8 hours.
        if (isset($_SESSION['created_at']) && time() - (int) $_SESSION['created_at'] > 28800) {
            self::logout();
            header('Location: /login?expired=1');
            exit;
        }
        $_SESSION['last_activity'] = time();
    }

    public static function roles(): array {
        return $_SESSION['roles'] ?? [];
    }

    public static function hasRole(string $role): bool {
        return in_array($role, self::roles(), true);
    }

    public static function can(string $permission): bool {
        if (!self::check()) {
            return false;
        }
        // Explicit user-level deny takes precedence; role grants otherwise apply.
        $pdo = Database::connection();
        $stmt = $pdo->prepare(
            "SELECT effect FROM user_permissions up
             JOIN permissions p ON p.id = up.permission_id
             WHERE up.user_id = ? AND p.permission_key = ? LIMIT 1"
        );
        $stmt->execute([self::id(), $permission]);
        $override = $stmt->fetchColumn();
        if ($override === 'deny') {
            return false;
        }
        if ($override === 'allow') {
            return true;
        }

        $stmt = $pdo->prepare(
            "SELECT 1 FROM user_roles ur
             JOIN role_permissions rp ON rp.role_id = ur.role_id
             JOIN permissions p ON p.id = rp.permission_id
             WHERE ur.user_id = ? AND p.permission_key = ? LIMIT 1"
        );
        $stmt->execute([self::id(), $permission]);
        return (bool) $stmt->fetchColumn();
    }

    public static function requirePermission(string $permission): void {
        self::requireLogin();
        if (!self::can($permission)) {
            http_response_code(403);
            echo '<!doctype html><html lang="en"><meta charset="utf-8"><title>Forbidden</title><h1>403 — Access denied</h1><p>Your account does not have permission to perform this action.</p><p><a href="/dashboard">Return to dashboard</a></p></html>';
            exit;
        }
    }

    public static function refreshRoles(int $userId): array {
        $stmt = Database::connection()->prepare(
            'SELECT r.name FROM roles r JOIN user_roles ur ON ur.role_id = r.id WHERE ur.user_id = ? ORDER BY r.name'
        );
        $stmt->execute([$userId]);
        return array_column($stmt->fetchAll(), 'name');
    }

    public static function logout(): void {
        if (self::check()) {
            Security::audit('auth.logout', 'user', (string) self::id());
        }
        $_SESSION = [];
        if (ini_get('session.use_cookies')) {
            $params = session_get_cookie_params();
            setcookie(session_name(), '', [
                'expires' => time() - 42000,
                'path' => $params['path'],
                'domain' => $params['domain'],
                'secure' => $params['secure'],
                'httponly' => $params['httponly'],
                'samesite' => $params['samesite'] ?? 'Lax',
            ]);
        }
        session_destroy();
    }
}
