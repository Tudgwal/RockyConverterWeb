from django.shortcuts import get_object_or_404, render, redirect
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.template import loader
from django.urls import reverse
from django.contrib import messages
from django.db.models import Q
from functools import wraps
import os
import re
import tempfile
import zipfile
from django.utils.encoding import smart_str
import logging

from ..drive_export import drive_export_enabled
from ..google_account import google_allowed, google_link_enabled
from ..models import Album, DriveFolder, GoogleAccount, UserProfile
from ..forms import AlbumUploadForm
from ..storage import (
    album_storage_dir,
    remove_album_dir,
    safe_album_path,
    save_uploaded_files,
)

# Configuration du logging
logger = logging.getLogger(__name__)

def approved_user_required(view_func):
    """Décorateur pour vérifier que l'utilisateur est connecté et approuvé"""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.error(request, 'Vous devez être connecté pour accéder à cette page.')
            return redirect('login')

        try:
            user_profile = UserProfile.objects.get(user=request.user)
            if not user_profile.approved:
                messages.error(request, 'Votre compte n\'est pas encore approuvé par un administrateur.')
                return redirect('login')
        except UserProfile.DoesNotExist:
            messages.error(request, 'Profil utilisateur non trouvé.')
            return redirect('login')

        return view_func(request, *args, **kwargs)
    return _wrapped_view

def albums_for(user):
    """Albums accessibles : les siens ; pour le staff, aussi les albums sans propriétaire (créés avant la migration)."""
    if user.is_staff:
        return Album.objects.filter(Q(owner=user) | Q(owner__isnull=True))
    return Album.objects.filter(owner=user)

def _wants_json(request):
    return (request.headers.get('X-Requested-With') == 'XMLHttpRequest'
            or 'fetch' in request.META.get('HTTP_SEC_FETCH_MODE', '')
            or request.content_type == 'application/json')

@approved_user_required
def index(request):
    latest_album_list = albums_for(request.user).order_by("-date")
    template = loader.get_template("converter/index.html")
    allowed = google_allowed(request.user)
    drive_accounts = list(GoogleAccount.objects.all())  # prioritaire en tête
    context = {
        "latest_album_list": latest_album_list,
        "google_link_enabled": google_link_enabled(),
        "google_allowed": allowed,
        "drive_accounts": drive_accounts,
        "drive_export_enabled": drive_export_enabled() and allowed and bool(drive_accounts),
        # Années dont le dossier Drive est connu : pas de question à l'export
        "known_years": set(DriveFolder.objects.filter(path__regex=r'^[0-9]{4}$').values_list('path', flat=True)),
    }
    return HttpResponse(template.render(context, request))

def _create_album_from_upload(request, form):
    """Crée l'album et écrit ses fichiers. Retourne (message de succès, None) ou (None, liste d'erreurs)."""
    session_date = form.cleaned_data['session_date']
    album_name = session_date.isoformat()
    photos = request.FILES.getlist('photos')
    compressed_file = form.cleaned_data.get('compressed_file')

    # Le dossier dérive de l'id : créer l'album avant d'écrire les fichiers
    album = Album.objects.create(name=album_name, session_date=session_date, owner=request.user)
    album.old_path = album_storage_dir(album.id)
    album.save(update_fields=['old_path'])

    try:
        file_count = save_uploaded_files(album.old_path, photos, compressed_file)
    except Exception as e:
        remove_album_dir(album.old_path)
        album.delete()
        return None, [f'Erreur lors de l\'upload: {str(e)}']

    if file_count == 0:
        remove_album_dir(album.old_path)
        album.delete()
        return None, ['Aucun fichier valide n\'a été uploadé.']

    album.file_count = file_count
    album.save(update_fields=['file_count'])
    return f'Album "{album_name}" créé avec succès ! {file_count} fichier(s) uploadé(s).', None

@approved_user_required
def add(request):
    if request.method != 'POST':
        return render(request, 'converter/upload.html', {'form': AlbumUploadForm()})

    form = AlbumUploadForm(request.POST, request.FILES)
    if form.is_valid():
        success, errors = _create_album_from_upload(request, form)
    else:
        success = None
        errors = [error if field == '__all__' else f'{field}: {error}'
                  for field, field_errors in form.errors.items() for error in field_errors]

    if success:
        # Le message s'affiche sur l'accueil, y compris après un upload en XHR
        messages.success(request, success)
        if _wants_json(request):
            return JsonResponse({'success': True, 'redirect': reverse('index')})
        return redirect('index')

    if _wants_json(request):
        return JsonResponse({'success': False, 'errors': errors}, status=400)
    for error in errors:
        messages.error(request, error)
    return render(request, 'converter/upload.html', {'form': form})

@approved_user_required
def delete(request):
    if request.method != 'POST' or 'album_id' not in request.POST:
        return redirect('index')

    album = get_object_or_404(albums_for(request.user), id=request.POST.get('album_id'))
    if album.conversion_status == 'converting':
        messages.error(request, f'L\'album "{album.name}" est en cours de conversion : attendez la fin pour le supprimer.')
        return redirect('index')
    if album.export_status == 'exporting':
        messages.error(request, f'L\'album "{album.name}" est en cours d\'export : attendez la fin pour le supprimer.')
        return redirect('index')
    try:
        # Supprimer le dossier physique (refusé si hors de MEDIA_ROOT/albums/)
        remove_album_dir(album.old_path)
        album_name = album.name
        album.delete()
        messages.success(request, f'Album "{album_name}" supprimé avec succès !')
    except Exception as e:
        messages.error(request, f'Erreur lors de la suppression: {str(e)}')

    return redirect('index')

@approved_user_required
def download(request, album_id):
    album = get_object_or_404(albums_for(request.user), id=album_id)
    try:
        album_path = safe_album_path(album.old_path)
        if not os.path.exists(album_path):
            messages.error(request, 'Le dossier de l\'album n\'existe pas.')
            return redirect('index')

        # Nettoyer le nom du fichier pour éviter les problèmes
        safe_name = re.sub(r'[^a-zA-Z0-9_\-\s]', '', album.name)
        safe_name = re.sub(r'\s+', '_', safe_name.strip()) or f'album_{album.id}'
        zip_filename = f"{safe_name}.zip"

        # ZIP écrit sur disque (pas en mémoire). ZIP_STORED : les JPEG sont déjà compressés.
        zip_file = tempfile.TemporaryFile(suffix='.zip')
        try:
            with zipfile.ZipFile(zip_file, 'w', zipfile.ZIP_STORED, allowZip64=True) as archive:
                for root, dirs, files in os.walk(album_path):
                    for file in sorted(files):
                        file_path = os.path.join(root, file)
                        archive.write(file_path, os.path.relpath(file_path, album_path))
            zip_file.seek(0)
        except Exception:
            zip_file.close()
            raise

        # TemporaryFile n'a pas de nom sur disque : il disparaît dès que FileResponse le ferme,
        # y compris si le client coupe le téléchargement.
        return FileResponse(zip_file, as_attachment=True, filename=smart_str(zip_filename),
                            content_type='application/zip')

    except Exception as e:
        messages.error(request, f'Erreur lors du téléchargement: {str(e)}')
        return redirect('index')

@approved_user_required
def convert(request):
    """Met l'album en file de conversion. Le worker `run_jobs` fait la conversion."""
    if request.method != 'POST' or 'album_id' not in request.POST:
        return redirect('index')

    try:
        album = albums_for(request.user).get(id=request.POST.get('album_id'))
    except (Album.DoesNotExist, ValueError):
        if _wants_json(request):
            return JsonResponse({'success': False, 'error': 'Album non trouvé.'}, status=404)
        raise Http404('Album non trouvé')

    if album.conversion_status in ('queued', 'converting'):
        message = f'L\'album "{album.name}" est déjà en cours de traitement.'
    else:
        album.conversion_status = 'queued'
        album.conversion_progress = 0
        album.current_file_index = 0
        album.current_file_name = ''
        album.conversion_error = ''
        album.save()
        message = f'Conversion de l\'album "{album.name}" ajoutée à la file.'

    if _wants_json(request):
        return JsonResponse({'success': True, 'message': message, 'album_id': album.id})
    messages.info(request, message)
    return redirect('index')

@approved_user_required
def get_conversion_progress(request, album_id):
    """Vue AJAX pour récupérer la progression de conversion d'un album"""
    try:
        album = albums_for(request.user).get(id=album_id)
    except Album.DoesNotExist:
        return JsonResponse({'error': 'Album non trouvé'}, status=404)

    data = {
        'album_id': album.id,
        'album_name': album.name,
        'status': album.conversion_status,
        'progress': album.conversion_progress,
        'current_file_index': album.current_file_index,
        'current_file_name': album.current_file_name,
        'total_files': album.file_count,
        'export_status': album.export_status,
        'export_progress': album.export_progress,
    }

    # Ajouter des informations supplémentaires selon le statut
    if album.conversion_status == 'completed':
        data['completion_date'] = album.conversion_date.strftime('%d/%m/%Y %H:%M:%S') if album.conversion_date else None
        data['message'] = f'Conversion terminée ! {album.current_file_index}/{album.file_count} images traitées.'
    elif album.conversion_status == 'queued':
        data['message'] = 'Dans la file de conversion'
    elif album.conversion_status == 'converting':
        data['message'] = f'Conversion en cours... {album.current_file_index}/{album.file_count} images'
        if album.current_file_name:
            data['current_message'] = f'Traitement de: {album.current_file_name}'
    elif album.conversion_status == 'error':
        data['message'] = album.conversion_error or 'Erreur lors de la conversion'
        data['error'] = True
    else:  # pending
        data['message'] = 'En attente de conversion'

    return JsonResponse(data)
