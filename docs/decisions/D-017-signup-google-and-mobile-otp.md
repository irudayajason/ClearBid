# D-017 Sign-up, Google sign-in and two-step verification by mobile code

| Field | Value |
|---|---|
| Date | 4 Dec 2026 |
| Status | Accepted for the prototype. Built and tested with the console SMS provider. Twilio and Fast2SMS are written but not yet tried against a real account. Google is tested up to the redirect and the state check. |
| Contract | 1.14.0 (minor). `GET /auth/options`, `POST /auth/signup`, `POST /auth/otp/verify`, `POST /auth/otp/resend`, `POST /account/phone`, `GET /auth/google/start` and `GET /auth/google/callback` are new. `POST /auth/login` may now answer 200 with a `LoginStep`. New error codes: `E_MFA_REQUIRED`, `E_OTP_WRONG`, `E_OTP_EXPIRED`, `E_SMS_FAILED` |
| Requirements | Stakeholder request of 4 Dec 2026. Closes security finding S-4 (no multi-factor sign-in) once a real SMS provider is set. |

## Decision

1. **Self sign-up.**
   - A person enters their name, email, password (at least 12 characters) and mobile number.
   - The account joins the deployment's organisation: the one `TIP_SIGNUP_ORG` names, or the only organisation there is. Workers belong to one organisation, so a second organisation cannot be created by signing up.
   - The very first account becomes administrator and manager. Later accounts are viewers until an administrator gives them roles.
   - Sign-up is turned off with `TIP_SIGNUP_ENABLED=0`.
2. **Google sign-in** uses OpenID Connect with the authorization code flow, through `TIP_GOOGLE_CLIENT_ID` and `TIP_GOOGLE_CLIENT_SECRET`.
   - The hub checks state (in a lax cookie), nonce, issuer, audience, expiry and that the email is verified.
   - The id token comes straight from Google's token endpoint over TLS, so TLS stands in for the signature check (OpenID Connect Core 3.1.3.7).
   - An existing account with the same email is linked to the Google account. With sign-up on, an unknown email becomes a new account under the rule above.
3. **Two-step verification.**
   - A person with a verified mobile number gets a 6-digit code after the password (or Google), and no session until it is entered.
   - Only a hash of the code is stored. A code is valid for 5 minutes and allows 5 tries. A new code can be sent 30 seconds after the last, at most 5 times.
   - With `TIP_MFA_REQUIRED=1`, an account without a number gets a session that can only add one: every other endpoint answers 403 `E_MFA_REQUIRED`, and the portal shows the set-up screen.
4. **SMS providers.**
   - `console` writes the code to the hub log. With `TIP_SMS_DEV_ECHO=1` it also shows the code on screen, which is for the prototype only.
   - `twilio` and `fast2sms` send real messages.
   - The number is masked in every log line and response.
5. **Audit.** The trail records `auth.signup`, `auth.password_ok`, `auth.otp_wrong`, `auth.two_step_on` and `auth.login`.

## Consequences and limits

- Signing up does not verify the email address, because no mail service is set up. The mobile code verifies the person. An administrator still decides their roles.
- Real SMS needs a provider account. In India, DLT registration may be needed for templates outside Fast2SMS's OTP route.
- The OTP limits are per challenge. The existing sign-in limiter (D-015) still applies to passwords. An attacker could start many challenges for one account, and each start sends an SMS. The password must be right to start a challenge, so this is accepted for now (KI-48).
- `TIP_SMS_DEV_ECHO` must never be on in production.

## Addendum, 4 Dec 2026: fixed code for a single-person prototype

SMS in India costs money (Fast2SMS opens its API only after a ₹100 recharge). For one person on their own laptop,
`TIP_SMS_PROVIDER=fixed` with `TIP_OTP_FIXED_CODE` (4 to 8 digits) makes the code the same every time: nothing is sent,
logged or shown, and the screens say "Enter your sign-in code". The hub refuses to start with a missing or malformed
fixed code. This keeps the two-step screens working but adds little security: anyone who knows the code passes the
second step. Not for an office network or more than one person (KI-51). Switch to `fast2sms` or `twilio` for that.
