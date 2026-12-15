"""HTML and plain-text templates for V2I Teaser Studio transactional email."""

from html import escape

BRAND_NAVY = "#0B1220"
BRAND_INK = "#0F172A"
BRAND_MUTED = "#64748B"
BRAND_ORANGE = "#FF8A00"
BRAND_BORDER = "#E2E8F0"
BRAND_BG = "#EEF2FF"
BRAND_PURPLE = "#7C3AED"


def _brand_header() -> str:
    return """
    <table role="presentation" cellpadding="0" cellspacing="0" border="0">
      <tr>
        <td style="vertical-align:middle;padding-right:12px;">
          <img src="cid:brand-logo" width="42" height="42" alt="V2I Teaser Studio"
               style="display:block;width:42px;height:42px;border:0;border-radius:10px;" />
        </td>
        <td style="vertical-align:middle;">
          <div style="font-size:20px;line-height:1;font-weight:800;letter-spacing:-0.4px;color:#0B1220;">V2I</div>
          <div style="font-size:12px;line-height:1.5;font-weight:600;color:#64748B;">Teaser Studio</div>
        </td>
      </tr>
    </table>
    """


def _button(label: str, url: str) -> str:
    safe_url = escape(url, quote=True)
    return f"""
    <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:28px 0 22px;">
      <tr>
        <td align="center" bgcolor="{BRAND_ORANGE}" style="border-radius:10px;">
          <a href="{safe_url}"
             style="display:inline-block;padding:15px 34px;font-family:'Segoe UI',Arial,sans-serif;
                    font-size:15px;font-weight:700;line-height:1.2;color:#111827;text-decoration:none;
                    border-radius:10px;">{escape(label)}</a>
        </td>
      </tr>
    </table>
    """


def _base(
    title: str,
    preheader: str,
    content: str,
    footer_note: str,
) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="color-scheme" content="light" />
  <title>{escape(title)}</title>
</head>
<body style="margin:0;padding:0;background:{BRAND_BG};">
  <div style="display:none;font-size:1px;line-height:1px;max-height:0;max-width:0;opacity:0;overflow:hidden;">
    {escape(preheader)}
  </div>
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
         style="background:{BRAND_BG};padding:34px 14px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
               style="max-width:600px;background:#FFFFFF;border-radius:18px;overflow:hidden;
                      box-shadow:0 18px 50px rgba(15,23,42,0.10);">
          <tr>
            <td style="height:6px;background:{BRAND_ORANGE};font-size:0;line-height:0;">&nbsp;</td>
          </tr>
          <tr>
            <td style="padding:34px 40px 8px;">
              {_brand_header()}
            </td>
          </tr>
          <tr>
            <td style="padding:18px 40px 36px;font-family:'Segoe UI',Arial,sans-serif;color:{BRAND_INK};">
              {content}
            </td>
          </tr>
          <tr>
            <td style="padding:22px 40px;background:#F8FAFC;border-top:1px solid {BRAND_BORDER};
                       font-family:'Segoe UI',Arial,sans-serif;">
              <p style="margin:0 0 6px;font-size:12px;line-height:1.6;color:{BRAND_MUTED};">
                {escape(footer_note)}
              </p>
              <p style="margin:0;font-size:12px;line-height:1.6;color:{BRAND_MUTED};">
                V2I Teaser Studio &middot; Turn your video into a stunning launch teaser.
              </p>
            </td>
          </tr>
        </table>
        <p style="max-width:600px;margin:18px auto 0;font-family:'Segoe UI',Arial,sans-serif;
                  font-size:11px;line-height:1.6;color:#94A3B8;text-align:center;">
          This is an automated message from V2I Teaser Studio. Please do not reply to this email.
        </p>
      </td>
    </tr>
  </table>
</body>
</html>"""


def verification_otp_email_html(
    full_name: str,
    email: str,
    code: str,
    expires_minutes: int,
) -> str:
    content = f"""
      <h1 style="margin:6px 0 12px;font-size:28px;line-height:1.25;font-weight:800;
                 letter-spacing:-0.6px;color:{BRAND_NAVY};">Verify your email address</h1>
      <p style="margin:0 0 14px;font-size:15px;line-height:1.7;color:{BRAND_INK};">
        Hi {escape(full_name)},
      </p>
      <p style="margin:0 0 18px;font-size:15px;line-height:1.7;color:{BRAND_INK};">
        Welcome to V2I Teaser Studio. Enter this one-time code on the registration
        page to confirm that
        <strong style="color:{BRAND_NAVY};">{escape(email)}</strong> is your email address
        and activate your account.
      </p>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
             style="margin:8px 0 22px;background:#FFF7ED;border:1px solid #FED7AA;border-radius:14px;">
        <tr>
          <td align="center" style="padding:22px 16px;font-family:'Segoe UI',Arial,sans-serif;">
            <div style="margin:0 0 6px;font-size:12px;font-weight:700;letter-spacing:1.4px;
                        text-transform:uppercase;color:#9A3412;">Your verification code</div>
            <div style="font-size:38px;line-height:1.1;font-weight:800;letter-spacing:10px;
                        color:{BRAND_NAVY};font-family:'Courier New',Courier,monospace;">{escape(code)}</div>
          </td>
        </tr>
      </table>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
             style="margin:0 0 20px;background:#F8FAFC;border:1px solid {BRAND_BORDER};border-radius:12px;">
        <tr>
          <td style="padding:14px 16px;font-family:'Segoe UI',Arial,sans-serif;font-size:13px;
                     line-height:1.65;color:{BRAND_MUTED};">
            This code expires in <strong style="color:{BRAND_INK};">{expires_minutes} minutes</strong>
            and can be used only once. If it expires, request a new code from the registration page.
          </td>
        </tr>
      </table>
      <p style="margin:0;font-size:12px;line-height:1.6;color:{BRAND_MUTED};">
        V2I Teaser Studio will never ask you to share this code with anyone.
      </p>
    """
    return _base(
        "Your V2I Teaser Studio verification code",
        "Use your one-time code to activate your V2I Teaser Studio account.",
        content,
        "You received this email because an account was created with this address. "
        "If this was not you, you can safely ignore this message.",
    )


def verification_otp_email_text(
    full_name: str,
    email: str,
    code: str,
    expires_minutes: int,
) -> str:
    return (
        f"Hi {full_name},\n\n"
        "Welcome to V2I Teaser Studio.\n\n"
        f"Your verification code is: {code}\n\n"
        f"Enter it on the registration page to confirm that {email} is your email "
        "address and activate your account.\n\n"
        f"This code expires in {expires_minutes} minutes and can be used only once. "
        "If it expires, request a new code from the registration page.\n\n"
        "V2I Teaser Studio will never ask you to share this code with anyone.\n\n"
        "If you did not create this account, you can safely ignore this message.\n\n"
        "V2I Teaser Studio\n"
    )


def password_reset_otp_email_html(
    full_name: str,
    code: str,
    expires_minutes: int,
) -> str:
    content = f"""
      <h1 style="margin:6px 0 12px;font-size:28px;line-height:1.25;font-weight:800;
                 letter-spacing:-0.6px;color:{BRAND_NAVY};">Reset your password</h1>
      <p style="margin:0 0 14px;font-size:15px;line-height:1.7;color:{BRAND_INK};">
        Hi {escape(full_name)},
      </p>
      <p style="margin:0 0 18px;font-size:15px;line-height:1.7;color:{BRAND_INK};">
        We received a request to reset the password for your V2I Teaser Studio account.
        Enter this one-time code on the password reset page to choose a new password.
      </p>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
             style="margin:8px 0 22px;background:#FFF7ED;border:1px solid #FED7AA;border-radius:14px;">
        <tr>
          <td align="center" style="padding:22px 16px;font-family:'Segoe UI',Arial,sans-serif;">
            <div style="margin:0 0 6px;font-size:12px;font-weight:700;letter-spacing:1.4px;
                        text-transform:uppercase;color:#9A3412;">Your password reset code</div>
            <div style="font-size:38px;line-height:1.1;font-weight:800;letter-spacing:10px;
                        color:{BRAND_NAVY};font-family:'Courier New',Courier,monospace;">{escape(code)}</div>
          </td>
        </tr>
      </table>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
             style="margin:0 0 20px;background:#F8FAFC;border:1px solid {BRAND_BORDER};border-radius:12px;">
        <tr>
          <td style="padding:14px 16px;font-family:'Segoe UI',Arial,sans-serif;font-size:13px;
                     line-height:1.65;color:{BRAND_MUTED};">
            This code expires in <strong style="color:{BRAND_INK};">{expires_minutes} minutes</strong>
            and can be used only once. If it expires, request a new code from the password reset page.
          </td>
        </tr>
      </table>
      <p style="margin:0;font-size:12px;line-height:1.6;color:{BRAND_MUTED};">
        If you did not request a password reset, you can ignore this email. Your password
        will not change unless you enter this code and set a new one.
      </p>
    """
    return _base(
        "Reset your V2I Teaser Studio password",
        "Use your one-time code to reset your V2I Teaser Studio password.",
        content,
        "You received this email because a password reset was requested for this address.",
    )


def password_reset_otp_email_text(
    full_name: str,
    code: str,
    expires_minutes: int,
) -> str:
    return (
        f"Hi {full_name},\n\n"
        "We received a request to reset the password for your V2I Teaser Studio "
        "account.\n\n"
        f"Your password reset code is: {code}\n\n"
        "Enter it on the password reset page to choose a new password.\n\n"
        f"This code expires in {expires_minutes} minutes and can be used only once. "
        "If it expires, request a new code from the password reset page.\n\n"
        "If you did not request a password reset, you can ignore this email. Your "
        "password will not change unless you enter this code and set a new one.\n\n"
        "V2I Teaser Studio\n"
    )


def password_reset_email_html(
    full_name: str,
    reset_url: str,
    expires_minutes: int,
) -> str:
    content = f"""
      <h1 style="margin:6px 0 12px;font-size:28px;line-height:1.25;font-weight:800;
                 letter-spacing:-0.6px;color:{BRAND_NAVY};">Reset your password</h1>
      <p style="margin:0 0 14px;font-size:15px;line-height:1.7;color:{BRAND_INK};">
        Hi {escape(full_name)},
      </p>
      <p style="margin:0 0 18px;font-size:15px;line-height:1.7;color:{BRAND_INK};">
        We received a request to reset the password for your V2I Teaser Studio account.
        Click the button below to choose a new password.
      </p>
      {_button("Reset Password", reset_url)}
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
             style="margin:0 0 20px;background:#FFF7ED;border:1px solid #FED7AA;border-radius:12px;">
        <tr>
          <td style="padding:14px 16px;font-family:'Segoe UI',Arial,sans-serif;font-size:13px;
                     line-height:1.65;color:#9A3412;">
            This link expires in <strong>{expires_minutes} minutes</strong> and can be used only once.
          </td>
        </tr>
      </table>
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
             style="margin:0 0 20px;background:#F8FAFC;border:1px solid {BRAND_BORDER};border-radius:12px;">
        <tr>
          <td style="padding:14px 16px;font-family:'Segoe UI',Arial,sans-serif;font-size:13px;
                     line-height:1.65;color:{BRAND_MUTED};">
            <strong style="color:{BRAND_INK};">Security notice:</strong>
            If you did not request this password reset, you can ignore this email.
            Your password will not change unless you open the link and set a new one.
          </td>
        </tr>
      </table>
      <p style="margin:0 0 8px;font-size:12px;line-height:1.6;color:{BRAND_MUTED};">
        If the button does not work, copy and paste this address into your browser:
      </p>
      <p style="margin:0;font-size:12px;line-height:1.6;word-break:break-all;">
        <a href="{escape(reset_url, quote=True)}" style="color:{BRAND_PURPLE};">{escape(reset_url)}</a>
      </p>
    """
    return _base(
        "Reset your V2I Teaser Studio password",
        "A password reset was requested for your V2I Teaser Studio account.",
        content,
        "You received this email because a password reset was requested for this address.",
    )


def password_reset_email_text(
    full_name: str,
    reset_url: str,
    expires_minutes: int,
) -> str:
    return (
        f"Hi {full_name},\n\n"
        "We received a request to reset the password for your V2I Teaser Studio account.\n\n"
        f"Choose a new password here:\n{reset_url}\n\n"
        f"This link expires in {expires_minutes} minutes and can be used only once.\n\n"
        "If you did not request this password reset, you can ignore this email. "
        "Your password will not change unless you open the link and set a new one.\n\n"
        "V2I Teaser Studio\n"
    )
