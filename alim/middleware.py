from django.http import JsonResponse


class SilmeYokMiddleware:
    """B-40: Hiçbir kayıt silinmez; her DELETE isteği reddedilir."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "DELETE" and request.path.startswith("/api/"):
            return JsonResponse({"hata": "SILME_YOK", "mesaj": "Silme işlemi yoktur."}, status=405)
        return self.get_response(request)
