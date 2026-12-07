import re

from fastapi import APIRouter, Depends, Request, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import UploadFile as StarletteUploadFile

from app.core.dependencies import get_email_service
from app.core.rate_limit import RateLimitExceeded, client_ip, rate_limiter
from app.core.security import validate_password_strength
from app.db.database import get_db
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    OtpVerificationResponse,
    RefreshRequest,
    RegisterRequest,
    RegistrationResponse,
    ResendOtpRequest,
    ResendOtpResponse,
    ResetPasswordRequest,
    TokenResponse,
    VerifyOtpRequest,
)
from app.services.auth_service import AuthenticationError, AuthService
from app.services.email_service import EmailService

router = APIRouter(prefix="/auth", tags=["authentication"])


def _auth_error(exc: AuthenticationError) -> JSONResponse:
    content: dict = {"detail": exc.message, "code": exc.code}
    headers: dict[str, str] = {}
    if exc.retry_after is not None:
        content["retry_after"] = exc.retry_after
        headers["Retry-After"] = str(exc.retry_after)
    return JSONResponse(
        status_code=exc.status_code,
        content=content,
        headers=headers or None,
    )


async def _enforce(key: str, limit: int, window_seconds: int) -> None:
    try:
        await rate_limiter.hit(key, limit, window_seconds)
    except RateLimitExceeded as exc:
        raise AuthenticationError(
            exc.message,
            429,
            "rate_limited",
            exc.retry_after,
        ) from exc


async def _parse_registration(
    request: Request,
) -> tuple[RegisterRequest, UploadFile | None]:
    content_type = (request.headers.get("content-type") or "").lower()
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        payload = {
            "email": str(form.get("email") or "").strip(),
            "full_name": str(form.get("full_name") or "").strip(),
            "password": str(form.get("password") or ""),
        }
        photo = form.get("profile_photo") or form.get("photo")
        if photo is not None and not isinstance(photo, StarletteUploadFile):
            raise AuthenticationError(
                "Invalid profile photo upload.",
                422,
                "invalid_profile_photo",
            )
        if isinstance(photo, StarletteUploadFile) and not photo.filename:
            photo = None
        return RegisterRequest(**payload), photo

    try:
        body = await request.json()
    except Exception as exc:  # malformed JSON
        raise AuthenticationError(
            "Invalid request body.",
            400,
            "invalid_request",
        ) from exc
    if not isinstance(body, dict):
        raise AuthenticationError(
            "Invalid request body.",
            400,
            "invalid_request",
        )
    return RegisterRequest(**body), None


@router.post(
    "/register",
    response_model=RegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    request: Request,
    db: AsyncSession = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> RegistrationResponse | JSONResponse:
    try:
        await _enforce(f"register:ip:{client_ip(request)}", 5, 3600)
        payload, photo = await _parse_registration(request)
        registration = await AuthService(db, email_service).register(payload, photo)
        return RegistrationResponse(
            message=(
                "A 6-digit verification code has been sent to your email. "
                "Your account will be created once the code is verified."
            ),
            email=registration.email,
            verification_email_sent=True,
        )
    except AuthenticationError as exc:
        return _auth_error(exc)


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> TokenResponse | JSONResponse:
    email = str(payload.email).strip().lower()
    try:
        await _enforce(f"login:ip:{client_ip(request)}", 20, 300)
        await _enforce(f"login:email:{email}", 10, 300)
        _, access_token, refresh_token, expires_at = await AuthService(
            db, email_service
        ).login(payload)
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_at=expires_at,
        )
    except AuthenticationError as exc:
        return _auth_error(exc)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    payload: RefreshRequest,
    db: AsyncSession = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> TokenResponse | JSONResponse:
    try:
        _, access_token, refresh_token, expires_at = await AuthService(
            db, email_service
        ).refresh(payload.refresh_token)
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_at=expires_at,
        )
    except AuthenticationError as exc:
        return _auth_error(exc)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    payload: RefreshRequest,
    db: AsyncSession = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> None:
    await AuthService(db, email_service).logout(payload.refresh_token)


@router.post("/verify-otp", response_model=OtpVerificationResponse)
async def verify_otp(
    payload: VerifyOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> OtpVerificationResponse | JSONResponse:
    email = str(payload.email).strip().lower()
    try:
        await _enforce(f"verify-otp:ip:{client_ip(request)}", 30, 3600)
        await _enforce(f"verify-otp:email:{email}", 10, 900)
        user, already_verified = await AuthService(db, email_service).verify_email_otp(
            email, payload.code
        )
        return OtpVerificationResponse(
            message=(
                "Your email address is already verified."
                if already_verified
                else "Your email address has been verified successfully."
            ),
            email=user.email,
            already_verified=already_verified,
        )
    except AuthenticationError as exc:
        return _auth_error(exc)


@router.post("/verify-otp/resend", response_model=ResendOtpResponse)
async def resend_otp(
    payload: ResendOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> ResendOtpResponse | JSONResponse:
    email = str(payload.email).strip().lower()
    try:
        await _enforce(f"resend-otp:ip:{client_ip(request)}", 5, 3600)
        await _enforce(f"resend-otp:email:{email}", 3, 3600)
        sent = await AuthService(db, email_service).resend_verification_otp(email)
        return ResendOtpResponse(
            message=(
                "If this address belongs to an account that still needs verification, "
                "a new verification code has been sent."
            ),
            verification_email_sent=sent,
        )
    except AuthenticationError as exc:
        return _auth_error(exc)


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> MessageResponse | JSONResponse:
    email = str(payload.email).strip().lower()
    try:
        await _enforce(f"forgot-password:ip:{client_ip(request)}", 5, 3600)
        await _enforce(f"forgot-password:email:{email}", 3, 3600)
        await AuthService(db, email_service).request_password_reset_otp(email)
        return MessageResponse(
            message=(
                "If an account with that email address exists, "
                "a 6-digit verification code has been sent."
            )
        )
    except AuthenticationError as exc:
        return _auth_error(exc)


@router.post("/verify-password-reset-otp", response_model=OtpVerificationResponse)
async def verify_password_reset_otp(
    payload: VerifyOtpRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> OtpVerificationResponse | JSONResponse:
    email = str(payload.email).strip().lower()
    try:
        await _enforce(f"verify-password-reset-otp:ip:{client_ip(request)}", 10, 3600)
        await _enforce(f"verify-password-reset-otp:email:{email}", 5, 3600)
        verified = await AuthService(db, email_service).verify_password_reset_otp(
            email, payload.code
        )
        return OtpVerificationResponse(
            message=(
                "Your password reset code has been verified successfully."
                if verified
                else "Invalid or expired verification code. Please request a new code."
            ),
            email=email,
            already_verified=verified,
        )
    except AuthenticationError as exc:
        return _auth_error(exc)


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> MessageResponse | JSONResponse:
    """Reset password using a token from the URL (original flow)."""
    try:
        await _enforce(f"reset-password:ip:{client_ip(request)}", 10, 3600)
        await AuthService(db, email_service).reset_password(
            payload.token,
            payload.new_password,
        )
        return MessageResponse(
            message="Your password has been reset successfully. You can now sign in."
        )
    except AuthenticationError as exc:
        return _auth_error(exc)


@router.post("/reset-password-by-otp", response_model=MessageResponse)
async def reset_password_by_otp(
    payload: dict,
    request: Request,
    db: AsyncSession = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> MessageResponse | JSONResponse:
    """Reset password after OTP verification (new flow)."""
    try:
        email = str(payload.get("email", "")).strip().lower()
        code = str(payload.get("code", "")).strip()
        new_password = str(payload.get("new_password", "")).strip()
        if not email or not code or not new_password:
            raise AuthenticationError(
                "Email, verification code, and new password are required.",
                400,
                "missing_fields",
            )
        if not re.fullmatch(r"\d{6}", code):
            raise AuthenticationError(
                "Verification code must be 6 digits.",
                400,
                "invalid_verification_code",
            )
        try:
            validate_password_strength(new_password)
        except ValueError as exc:
            raise AuthenticationError(str(exc), 400, "weak_password") from exc

        await _enforce(f"reset-password-by-otp:ip:{client_ip(request)}", 10, 3600)
        await AuthService(db, email_service).reset_password_by_otp(
            email, code, new_password,
        )
        return MessageResponse(
            message="Your password has been updated successfully. You can now sign in."
        )
    except AuthenticationError as exc:
        return _auth_error(exc)
