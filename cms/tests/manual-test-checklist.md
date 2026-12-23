# Manual test checklist

- [ ] `/health` returns JSON with `status: ok`.
- [ ] `/login` displays a CSRF-protected sign-in form.
- [ ] Invalid credentials do not disclose whether the email exists.
- [ ] Inactive accounts cannot sign in.
- [ ] Five failed sign-in attempts trigger a temporary email-based cooldown.
- [ ] Successful login regenerates the session ID.
- [ ] Authenticated user is redirected to `/dashboard`.
- [ ] Logout requires a valid CSRF token and destroys the session.
- [ ] Unauthenticated access to `/dashboard` redirects to `/login`.
- [ ] Super Admin role is seeded with all currently defined permissions.
- [ ] `.env` and `storage/` are not publicly accessible in the production web-server configuration.
- [ ] Set `SESSION_SECURE_COOKIE=true` when served over HTTPS.
- [ ] Set `APP_DEBUG=false` in production.
- [ ] Review and test record-level authorization before adding student, parent, teacher, finance, library, or hostel modules.

This checklist is not a substitute for automated tests or a professional security review.
