<?php
declare(strict_types=1);

// Usage: php database/seed_admin.php admin@example.com "Strong-Password" "Full Name"
require dirname(__DIR__) . '/config/bootstrap.php';

use App\Core\Database;

if (PHP_SAPI !== 'cli') {
    http_response_code(403);
    exit("CLI only.\n");
}
if ($argc < 4) {
    fwrite(STDERR, "Usage: php database/seed_admin.php <email> <password> <full-name>\n");
    exit(1);
}
$email = strtolower(trim($argv[1]));
$password = $argv[2];
$name = trim($argv[3]);

if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
    fwrite(STDERR, "Invalid email address.\n");
    exit(1);
}
if (strlen($password) < 12) {
    fwrite(STDERR, "Password must be at least 12 characters long.\n");
    exit(1);
}
if ($name === '' || strlen($name) > 160) {
    fwrite(STDERR, "Name must contain 1–160 characters.\n");
    exit(1);
}

$pdo = Database::connection();
$pdo->beginTransaction();
try {
    $stmt = $pdo->prepare("INSERT INTO users (full_name, email, password_hash, status) VALUES (?, ?, ?, 'active')");
    $stmt->execute([$name, $email, password_hash($password, PASSWORD_DEFAULT)]);
    $userId = (int) $pdo->lastInsertId();

    $role = $pdo->prepare("SELECT id FROM roles WHERE name = 'super_admin'");
    $role->execute();
    $roleId = (int) $role->fetchColumn();
    if (!$roleId) {
        throw new RuntimeException('Roles not seeded. Import database/schema.sql first.');
    }
    $assign = $pdo->prepare('INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)');
    $assign->execute([$userId, $roleId]);
    $pdo->commit();
    fwrite(STDOUT, "Super Admin created successfully for {$email}.\n");
} catch (Throwable $e) {
    $pdo->rollBack();
    fwrite(STDERR, "Could not create admin: " . $e->getMessage() . "\n");
    exit(1);
}
