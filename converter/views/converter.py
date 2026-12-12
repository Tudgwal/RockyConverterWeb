from django.shortcuts import render, redirect
from django.http import HttpResponse, JsonResponse
from django.template import loader
from django.contrib import messages
from functools import wraps
import os
import zipfile
from django.http import Http404
from django.utils.encoding import smart_str
import logging

from ..models import Album, UserProfile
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

def _wants_json(request):
    return (request.headers.get('X-Requested-With') == 'XMLHttpRequest'
            or 'fetch' in request.META.get('HTTP_SEC_FETCH_MODE', '')
            or request.content_type == 'application/json')

@approved_user_required
def index(request):
    latest_album_list = Album.objects.order_by("-date")
    template = loader.get_template("converter/index.html")
    context = {
        "latest_album_list": latest_album_list,
    }
    return HttpResponse(template.render(context, request))

@approved_user_required
def add(request):
    if request.method == 'POST':
        form = AlbumUploadForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                album_name = form.cleaned_data['name']
                photos = request.FILES.getlist('photos')
                compressed_file = form.cleaned_data.get('compressed_file')

                # Le dossier dérive de l'id : créer l'album avant d'écrire les fichiers
                album = Album.objects.create(name=album_name, owner=request.user)
                album.old_path = album_storage_dir(album.id)
                album.save(update_fields=['old_path'])

                try:
                    file_count = save_uploaded_files(album.old_path, photos, compressed_file)
                except Exception:
                    remove_album_dir(album.old_path)
                    album.delete()
                    raise

                if file_count > 0:
                    album.file_count = file_count
                    album.save(update_fields=['file_count'])
                    messages.success(request, f'Album "{album_name}" créé avec succès ! {file_count} fichier(s) uploadé(s).')
                    return redirect('index')

                remove_album_dir(album.old_path)
                album.delete()
                messages.error(request, 'Aucun fichier valide n\'a été uploadé.')

            except Exception as e:
                messages.error(request, f'Erreur lors de l\'upload: {str(e)}')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{field}: {error}')
    else:
        form = AlbumUploadForm()

    return render(request, 'converter/upload.html', {'form': form})

@approved_user_required
def delete(request):
    if request.method == 'POST' and 'album_id' in request.POST:
        try:
            album_id = request.POST.get('album_id')
            album = Album.objects.get(id=album_id)

            # Supprimer le dossier physique (refusé si hors de MEDIA_ROOT/albums/)
            remove_album_dir(album.old_path)

            # Supprimer l'enregistrement de la base de données
            album_name = album.name
            album.delete()

            messages.success(request, f'Album "{album_name}" supprimé avec succès !')

        except Album.DoesNotExist:
            messages.error(request, 'Album non trouvé.')
        except Exception as e:
            messages.error(request, f'Erreur lors de la suppression: {str(e)}')

    return redirect('index')

@approved_user_required
def download(request, album_id):
    try:
        album = Album.objects.get(id=album_id)
        album_path = safe_album_path(album.old_path)

        if not os.path.exists(album_path):
            messages.error(request, 'Le dossier de l\'album n\'existe pas.')
            return redirect('index')

        # Créer un fichier ZIP temporaire
        import tempfile
        import re
        temp_dir = tempfile.mkdtemp()

        # Nettoyer le nom du fichier pour éviter les problèmes
        safe_name = re.sub(r'[^a-zA-Z0-9_\-\s]', '', album.name)
        safe_name = re.sub(r'\s+', '_', safe_name.strip())
        zip_filename = f"{safe_name}.zip"
        zip_path = os.path.join(temp_dir, zip_filename)

        try:
            # Créer le fichier ZIP
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                for root, dirs, files in os.walk(album_path):
                    for file in files:
                        file_path = os.path.join(root, file)
                        # Nom relatif dans le ZIP
                        arcname = os.path.relpath(file_path, album_path)
                        zip_file.write(file_path, arcname)

            # Retourner le fichier en téléchargement
            with open(zip_path, 'rb') as zip_file:
                response = HttpResponse(zip_file.read(), content_type='application/zip')
                response['Content-Disposition'] = f'attachment; filename="{smart_str(zip_filename)}"'

            return response

        finally:
            # Nettoyer le fichier temporaire
            if os.path.exists(zip_path):
                os.remove(zip_path)
            if os.path.exists(temp_dir):
                os.rmdir(temp_dir)

    except Album.DoesNotExist:
        raise Http404("Album non trouvé")
    except Exception as e:
        messages.error(request, f'Erreur lors du téléchargement: {str(e)}')
        return redirect('index')

@approved_user_required
def convert(request):
    """Met l'album en file de conversion. Le worker `run_jobs` fait la conversion."""
    if request.method != 'POST' or 'album_id' not in request.POST:
        return redirect('index')

    try:
        album = Album.objects.get(id=request.POST.get('album_id'))
    except (Album.DoesNotExist, ValueError):
        if _wants_json(request):
            return JsonResponse({'success': False, 'error': 'Album non trouvé.'}, status=404)
        messages.error(request, 'Album non trouvé.')
        return redirect('index')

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
def debug_settings(request):
    """Vue de debug pour afficher les paramètres d'upload"""
    from django.conf import settings

    debug_info = f"""
    <h2>Paramètres d'upload Django</h2>
    <p><strong>DATA_UPLOAD_MAX_NUMBER_FILES:</strong> {getattr(settings, 'DATA_UPLOAD_MAX_NUMBER_FILES', 'Non défini')}</p>
    <p><strong>DATA_UPLOAD_MAX_MEMORY_SIZE:</strong> {getattr(settings, 'DATA_UPLOAD_MAX_MEMORY_SIZE', 'Non défini')} bytes</p>
    <p><strong>FILE_UPLOAD_MAX_MEMORY_SIZE:</strong> {getattr(settings, 'FILE_UPLOAD_MAX_MEMORY_SIZE', 'Non défini')} bytes</p>
    <p><a href="{request.META.get('HTTP_REFERER', '/')}">Retour</a></p>
    """

    return HttpResponse(debug_info)

@approved_user_required
def get_conversion_progress(request, album_id):
    """Vue AJAX pour récupérer la progression de conversion d'un album"""
    try:
        album = Album.objects.get(id=album_id)

        data = {
            'album_id': album.id,
            'album_name': album.name,
            'status': album.conversion_status,
            'progress': album.conversion_progress,
            'current_file_index': album.current_file_index,
            'current_file_name': album.current_file_name,
            'total_files': album.file_count,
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

    except Album.DoesNotExist:
        return JsonResponse({'error': 'Album non trouvé'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
