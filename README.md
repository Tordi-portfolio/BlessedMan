# BlessedMan

Petroleum engineering AI assistant (Django + Cloudflare Workers AI).

## Run it (Python 3.10+)
    python -m venv venv
    venv\Scripts\activate          (macOS/Linux: source venv/bin/activate)
    pip install -r requirements.txt
    copy .env.example .env         (macOS/Linux: cp .env.example .env)
    python manage.py migrate
    python manage.py runserver
Open http://localhost:8000

## Cloudflare keys
In the Cloudflare dashboard open Workers AI, choose "Use REST API", create a token,
and copy the token and Account ID into .env. Restart the server after editing.

## Notes
- Guests: 15 questions per day per IP address (people on one network share it).
  Behind a proxy, configure it to pass the real client IP or all guests share one limit.
- Recording needs localhost or HTTPS, so it will not work over a plain http LAN address.
- Chats are not saved; refreshing the page clears them.
- Going live: set DEBUG=False, a long secret key and your domain in ALLOWED_HOSTS,
  run behind gunicorn with HTTPS, and add rate limits for logins and logged-in users.

## Google sign-in
1. In https://console.cloud.google.com create a project and set up the OAuth consent screen
   (Google Auth Platform). While it is in testing, add your Gmail as a test user.
2. Create an OAuth client ID of type "Web application".
3. Under Authorized JavaScript origins add http://localhost and http://localhost:8000
   (later, your https:// domain). No redirect URI or client secret is needed.
4. Put the client ID in .env as GOOGLE_CLIENT_ID, restart, and open http://localhost:8000
"# BlessedMan" 
