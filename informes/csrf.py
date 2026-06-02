from django.shortcuts import render


def csrf_failure(request, reason=""):
    return render(
        request,
        "informes/csrf_failure.html",
        {"reason": reason},
        status=403,
    )
