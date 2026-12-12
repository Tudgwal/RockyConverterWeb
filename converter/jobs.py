"""Tâches longues exécutées par le worker `manage.py run_jobs`, jamais par le processus web."""
import gc
import glob
import logging
import os
import shutil

from django.utils import timezone
from PIL import Image, ImageOps

from .models import Album
from .storage import remove_album_dir, safe_album_path

logger = logging.getLogger(__name__)

INTERRUPTED_MESSAGE = "Conversion interrompue (arrêt du worker). Relancez la conversion."


class AlbumDeleted(Exception):
    """L'album a été supprimé de la base pendant son traitement."""


def _update_album(album, **fields):
    """Met à jour l'album en base sans save() : lève AlbumDeleted s'il n'existe plus."""
    if not Album.objects.filter(id=album.id).update(**fields):
        raise AlbumDeleted(album.id)
    for name, value in fields.items():
        setattr(album, name, value)

IMAGE_PATTERNS = ['*.jpg', '*.jpeg', '*.png', '*.tiff', '*.bmp', '*.webp',
                  '*.JPG', '*.JPEG', '*.PNG', '*.TIFF', '*.BMP', '*.WEBP']


def resize_images_with_pillow(input_dir, output_dir, album=None):
    """Redimensionne toutes les images d'un dossier en 1920x1080 max (JPEG).

    Met à jour la progression de l'album s'il est fourni.
    Retourne (nombre converti, nombre total).
    """
    image_files = []
    for pattern in IMAGE_PATTERNS:
        image_files.extend(glob.glob(os.path.join(input_dir, pattern)))
        image_files.extend(glob.glob(os.path.join(input_dir, '**', pattern), recursive=True))
    image_files = sorted(set(image_files))

    if not image_files:
        raise Exception("Aucune image trouvée dans le dossier")

    os.makedirs(output_dir, exist_ok=True)
    total_files = len(image_files)
    converted_count = 0
    errors = []

    for i, image_file in enumerate(image_files):
        name_without_ext = os.path.splitext(os.path.basename(image_file))[0]
        output_filename = f"{name_without_ext}.jpg"
        try:
            with Image.open(image_file) as img:
                img = ImageOps.exif_transpose(img)
                if img.mode in ('RGBA', 'LA', 'P'):
                    # Fond blanc pour les images transparentes
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    if img.mode == 'P':
                        img = img.convert('RGBA')
                    background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
                    img = background
                elif img.mode != 'RGB':
                    img = img.convert('RGB')
                img.thumbnail((1920, 1080), Image.LANCZOS)
                img.save(os.path.join(output_dir, output_filename), 'JPEG',
                         quality=85, optimize=True, progressive=True)
            converted_count += 1
            current_name = output_filename
        except Exception as error:
            message = f"Erreur lors de la conversion de {image_file}: {error}"
            logger.error(message)
            errors.append(message)
            current_name = f"Erreur: {os.path.basename(image_file)}"

        progress = ((i + 1) * 100) // total_files
        if album:
            _update_album(album, conversion_progress=progress,
                          current_file_index=i + 1, current_file_name=current_name)
        logger.info("Progression: %s%% (%s/%s) - %s", progress, i + 1, total_files, current_name)

        # Libérer la mémoire régulièrement
        if (i + 1) % 10 == 0:
            gc.collect()

    gc.collect()
    if errors:
        logger.warning("Conversion terminée avec %s erreur(s)", len(errors))
    return converted_count, total_files


def convert_album(album):
    """Convertit un album déjà passé en `converting`. Termine en `completed` ou `error`."""
    output_dir = None
    try:
        source_dir = safe_album_path(album.old_path)
        if not os.path.isdir(source_dir):
            raise Exception(f"Le dossier source n'existe pas: {source_dir}")
        output_dir = safe_album_path(f"{source_dir}_resized")
        if os.path.exists(output_dir):
            shutil.rmtree(output_dir)

        converted_count, _total = resize_images_with_pillow(source_dir, output_dir, album)
        if converted_count == 0:
            raise Exception("Aucune image n'a pu être convertie.")

        remove_album_dir(source_dir)
        os.rename(output_dir, source_dir)
        output_dir = None
        _update_album(album, conversion_status='completed', conversion_date=timezone.now(),
                      conversion_progress=100, conversion_error='')
    except AlbumDeleted:
        logger.info("Album %s supprimé pendant sa conversion : abandon", album.id)
        _remove_temp_dir(output_dir)
    except Exception as error:
        logger.error("Erreur lors de la conversion de l'album %s: %s", album.id, error)
        _remove_temp_dir(output_dir)
        try:
            _update_album(album, conversion_status='error', conversion_error=str(error)[:255])
        except AlbumDeleted:
            logger.info("Album %s supprimé pendant sa conversion : abandon", album.id)


def _remove_temp_dir(path):
    if path and os.path.exists(path):
        shutil.rmtree(path, ignore_errors=True)


def recover_interrupted_jobs():
    """Passe en `error` les conversions et exports restés en cours (worker arrêté en cours de route)."""
    from .drive_export import recover_interrupted_exports

    conversions = Album.objects.filter(conversion_status='converting').update(
        conversion_status='error', conversion_error=INTERRUPTED_MESSAGE)
    return conversions + recover_interrupted_exports()


def claim_next_album():
    """Prend l'album `queued` le plus ancien et le passe en `converting`. Retourne None si la file est vide."""
    for album_id in Album.objects.filter(conversion_status='queued').order_by('id').values_list('id', flat=True):
        claimed = Album.objects.filter(id=album_id, conversion_status='queued').update(
            conversion_status='converting', conversion_progress=0,
            current_file_index=0, current_file_name='', conversion_error='')
        if claimed:
            return Album.objects.get(id=album_id)
    return None


def run_pending_jobs():
    """Traite toute la file : conversions d'abord, puis exports Drive. Retourne le nombre de tâches traitées."""
    from .drive_export import claim_next_export, export_album

    processed = 0
    while True:
        album = claim_next_album()
        if album is not None:
            convert_album(album)
            processed += 1
            continue
        album = claim_next_export()
        if album is not None:
            export_album(album)
            processed += 1
            continue
        return processed
