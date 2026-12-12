from django.urls import path

from .views import converter, google_link, users

urlpatterns = [
    path("", converter.index, name="index"),
    path("register/", users.register, name="register"),
    path("login/", users.user_login, name="login"),
    path("logout/", users.user_logout, name="logout"),
    path("upload/", converter.add , name="upload"),
    path("convert/", converter.convert, name="convert"),
    path("delete/", converter.delete, name="delete"),
    path("download/<int:album_id>/", converter.download, name="download"),
    path("progress/<int:album_id>/", converter.get_conversion_progress, name="conversion_progress"),
    path("google/connect/", google_link.connect, name="google_connect"),
    path("google/callback/", google_link.callback, name="google_callback"),
    path("google/disconnect/", google_link.disconnect, name="google_disconnect"),
    path("google/export/", google_link.export, name="google_export"),
]