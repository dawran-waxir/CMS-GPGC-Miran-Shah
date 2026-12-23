<?php
declare(strict_types=1);

require dirname(__DIR__) . '/config/bootstrap.php';

try {
    \App\Core\Router::dispatch();
} catch (Throwable $e) {
    error_log((string) $e);
    http_response_code(500);
    $debug = filter_var(env_value('APP_DEBUG', 'false'), FILTER_VALIDATE_BOOL);
    echo '<!doctype html><meta charset="utf-8"><title>Application error</title><h1>Something went wrong</h1><p>Please try again later.</p>';
    if ($debug) {
        echo '<pre>' . \App\Core\Security::e($e->getMessage()) . '</pre>';
    }
}
