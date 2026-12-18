# D-019 One-time codes by email, a verified address, and password reset

| Field | Value |
|---|---|
| Date | 4 Dec 2026 |
| Status | Accepted for the prototype. Built and tested with the console mail provider and a stand-in SMTP server. Not yet tried against a real mail account. Google sign-up is tested end to end with a stand-in Google token answer. |
| Contract | 1.16.0 (minor). New: `POST /auth/password/forgot`, `POST /auth/password/reset`, `POST /account/email/verify`. `GET /auth/options` adds `otp_channel`, `code_fixed`, `password_reset`. `LoginStep` adds `channel` and purpose `reset`. `POST /auth/signup` takes `phone` only when codes go by SMS. `GET /users/me` adds `email_verified` and `two_step.channel`. New error code `E_EMAIL_FAILED` (502). Migration 0014. |
| Requirements | Stakeholder request of 4 Dec 2026: Google sign-in and sign-up, proper email sign-in, and the one-time code by email if possible, so no SMS account is needed. |

## Options considered

- **Firebase Authentication.** It would hold the accounts outside our database. Roles, row-level security, sessions and the audit trail already live in PostgreSQL (`app_user`, `user_role`, `user_session`, `audit_event`), so Firebase would add a second copy of every person to keep in step and send sign-in data to another service. Not chosen.
- **Google directly (OpenID Connect).** Already built in D-017. It needs only an OAuth client from Google Cloud and stores the person in `app_user`. Kept.
- **Codes by SMS.** Built in D-017. It costs money per message in India, and DLT registration may be needed. Kept as an option.
- **Codes by email over SMTP.** Free with a Gmail app password (about 500 messages a day) or a mail service's free tier (Brevo, Zoho, Amazon SES, Resend). Chosen as the second channel.
- **Authenticator apps (TOTP).** Free and stronger than email, but every person must install an app. Left for later.

## Decision

1. **Where codes go.** `TIP_OTP_CHANNEL` is `sms` (the default, unchanged) or `email`.
   - Email providers: `console` writes the code to the hub log (with `TIP_EMAIL_DEV_ECHO=1` it also shows on screen); `smtp` sends through `TIP_SMTP_HOST`, `TIP_SMTP_PORT` (587 STARTTLS or 465 TLS), `TIP_SMTP_USER`, `TIP_SMTP_PASSWORD` and `TIP_SMTP_FROM`; `fixed` uses `TIP_OTP_FIXED_CODE` as in D-017.
   - The hub refuses to start with an unknown channel or provider, or with `smtp` but no host or sender.
   - The same limits as D-017 apply: 6 digits, 5 minutes, 5 tries, a new code 30 seconds apart and 5 at most. Only a hash is stored. Addresses are masked in responses and logs, and the real providers never log the code.
2. **Sign-up with email codes** asks for name, email and password, with no mobile number. A code goes to the address; entering it verifies the address (`app_user.email_verified_at`) and signs the person in.
3. **Sign-in with email codes.** After the password a code goes to the account's address when the address is verified or two-step is required. When an unverified account enters it, the address is verified as well, so the limited "set up two-step" session of D-017 is not needed for email codes.
4. **Google with email codes** needs no code. Google has just confirmed the same address (`email_verified`), and a code to that same inbox would add nothing. The address is marked verified. With SMS codes, Google sign-in still asks for the mobile code, as in D-017.
5. **Forgotten password** (email codes only, not with the fixed code). `POST /auth/password/forgot` answers in the same shape whether or not the address has an account, and sends at most 3 codes an hour per account. `POST /auth/password/reset` takes the code and a new password of at least 12 characters, ends every session of the account, and verifies the address. It does not sign the person in: they sign in again with the new password. A reset code is never accepted as a sign-in code, and the reverse is also true.
6. **Where accounts are kept.** Every account, whether from sign-up, Google or the admin command, is a row in `app_user` in our PostgreSQL, isolated by organisation (RLS). A Google account stores Google's stable `sub` and no password.
7. **Audit.** Two new events: `auth.reset_requested` and `auth.password_reset`. `auth.two_step_on` now records the channel.

## Consequences and limits

- Email is a weaker second step than a phone: anyone who controls the inbox and knows the password gets in. It is still far better than a password alone (security finding S-4).
- The forgot-password answer takes longer when a mail is really sent, so careful timing could tell whether an address has an account. This is accepted for the prototype.
- A Gmail sender is limited to about 500 messages a day, and its mails may land in spam until the domain has SPF and DKIM. For an office, use a mail service with the company's own domain.
- `TIP_EMAIL_DEV_ECHO` must never be on in production.
