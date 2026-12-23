<?php
declare(strict_types=1);

namespace App\Core;

final class Security {
    public static function csrfToken(): string {
        if (empty($_SESSION['_csrf'])) {
            $_SESSION['_csrf'] = bin2hex(random_bytes(32));
        }
        return $_SESSION['_csrf'];
    }

    public static function verifyCsrf(?string $token): bool {
        return is_string($token) && isset($_SESSION['_csrf'])
            && hash_equals((string) $_SESSION['_csrf'], $token);
    }

    public static function e(?string $value): string {
        return htmlspecialchars($value ?? '', ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
    }

    public static function clientIp(): string {
        // Do not trust forwarded headers unless a trusted proxy is explicitly configured.
        return substr((string) ($_SERVER['REMOTE_ADDR'] ?? 'unknown'), 0, 45);
    }

    public static function audit(string $action, ?string $entityType = null, ?string $entityId = null, array $metadata = []): void {
        try {
            $pdo = Database::connection();
            $stmt = $pdo->prepare(
                'INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, ip_address, user_agent, metadata)
                 VALUES (:actor, :action, :entity_type, :entity_id, :ip, :ua, :metadata)'
            );
            $stmt->execute([
                ':actor' => $_SESSION['user_id'] ?? null,
                ':action' => $action,
                ':entity_type' => $entityType,
                ':entity_id' => $entityId,
                ':ip' => self::clientIp(),
                ':ua' => substr((string) ($_SERVER['HTTP_USER_AGENT'] ?? ''), 0, 255),
                ':metadata' => $metadata ? json_encode($metadata, JSON_UNESCAPED_SLASHES) : null,
            ]);
        } catch (\Throwable $e) {
            error_log('Audit logging failed: ' . $e->getMessage());
        }
    }
}
