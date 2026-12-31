import base64
import hashlib
import json

from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from .cloudflare import AIError, ask, transcribe
from .forms import SignUpForm
from .models import GoogleAccount, GuestUsage

MAX_IMAGE = 4 * 1024 * 1024
MAX_AUDIO = 6 * 1024 * 1024


def _guest_row(request):
    # Limit by IP so clearing cookies does not reset the count.
    ip = request.META.get("REMOTE_ADDR", "")
    key = hashlib.sha256(f"{ip}{settings.SECRET_KEY}".encode()).hexdigest()
    return GuestUsage.objects.get_or_create(key=key, date=timezone.localdate())[0]


def _remaining(request):
    return max(settings.GUEST_DAILY_LIMIT - _guest_row(request).count, 0)


def _error(message, status=400):
    return JsonResponse({"error": message}, status=status)


@ensure_csrf_cookie
def home(request):
    remaining = None if request.user.is_authenticated else _remaining(request)
    return render(request, "chat/chat.html", {"remaining": remaining})


@require_POST
def send(request):
    text = request.POST.get("message", "").strip()
    image = request.FILES.get("image")
    guest = not request.user.is_authenticated
    if image and guest:
        return _error("Log in to upload photos.", 403)
    if not text and not image:
        return _error("Type a question first.")
    if len(text) > 4000:
        return _error("Keep the question under 4,000 characters.")

    image_url = None
    if image:
        if image.size > MAX_IMAGE:
            return _error("That photo is too large (4 MB maximum).")
        raw = image.read()
        if raw.startswith(b"\xff\xd8\xff"):
            mime = "image/jpeg"
        elif raw.startswith(b"\x89PNG"):
            mime = "image/png"
        else:
            return _error("Upload a JPG or PNG photo.")
        image_url = f"data:{mime};base64,{base64.b64encode(raw).decode()}"

    try:
        items = json.loads(request.POST.get("history", "[]"))[-6:]
        history = [{"role": m["role"], "content": str(m["content"])[:4000]}
                   for m in items if m["role"] in ("user", "assistant")]
    except (ValueError, TypeError, KeyError):
        history = []

    row = None
    if guest:
        row = _guest_row(request)
        # Atomic update: parallel requests cannot pass the limit.
        if not GuestUsage.objects.filter(pk=row.pk, count__lt=settings.GUEST_DAILY_LIMIT).update(count=F("count") + 1):
            return JsonResponse({"error": "You have used today's 15 free questions. Log in to continue.",
                                 "remaining": 0}, status=429)
    try:
        answer = ask(history, text or "Explain this photo from a petroleum engineering view.", image_url)
    except AIError as exc:
        if row:  # failed requests are not charged
            GuestUsage.objects.filter(pk=row.pk).update(count=F("count") - 1)
        return _error(str(exc), 502)
    return JsonResponse({"answer": answer, "remaining": _remaining(request) if guest else None})


@require_POST
def voice(request):
    if not request.user.is_authenticated:
        return _error("Log in to use voice recording.", 403)
    audio = request.FILES.get("audio")
    if not audio or audio.size > MAX_AUDIO:
        return _error("Record a shorter clip and try again.")
    try:
        return JsonResponse({"text": transcribe(audio.read())})
    except AIError as exc:
        return _error(str(exc), 502)


def signup(request):
    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect("home")
    return render(request, "chat/auth.html", {"form": form, "signup": True})


@require_POST
def google_login(request):
    if not settings.GOOGLE_CLIENT_ID:
        return _error("Google sign-in is not set up yet.")
    try:
        # Checks Google's signature, the expiry date and that the token is for this app.
        info = id_token.verify_oauth2_token(
            request.POST.get("credential", ""), google_requests.Request(), settings.GOOGLE_CLIENT_ID)
    except Exception as exc:
        print("Google sign-in error:", exc)
        return _error("Google sign-in failed. Try again.")

    account = GoogleAccount.objects.select_related("user").filter(sub=info["sub"]).first()
    if account:
        user = account.user
    else:
        email = info.get("email", "").lower()
        if not email or not info.get("email_verified"):
            return _error("Your Google email is not verified.")
        # Signup emails are unverified, so never attach Google to an existing password account.
        if User.objects.filter(email__iexact=email).exists():
            return _error("An account with this email already exists. Log in with your password.", 409)
        base = email.split("@")[0][:140]
        username, n = base, 1
        while User.objects.filter(username__iexact=username).exists():
            n += 1
            username = f"{base}{n}"
        with transaction.atomic():
            user = User.objects.create_user(username, email)  # no password set
            GoogleAccount.objects.create(user=user, sub=info["sub"])
    if not user.is_active:
        return _error("This account is disabled.", 403)
    login(request, user)
    return JsonResponse({"ok": True})
