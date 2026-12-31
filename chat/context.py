from django.conf import settings

def google(request):
    return {"GOOGLE_CLIENT_ID": settings.GOOGLE_CLIENT_ID}
