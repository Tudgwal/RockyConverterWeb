"""Stockage des albums sur disque : chemins confinés et extraction d'archives."""
import logging
import os
import shutil
import tarfile
import zipfile

from django.conf import settings

logger = logging.getLogger(__name__)

IMAGE_EXTENSIONS = ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp')


class UnsafePathError(Exception):
    """Chemin résolu hors du dossier des albums."""


def is_image_file(filename):
    """Vérifie si le fichier est une image supportée."""
    return filename.lower().endswith(IMAGE_EXTENSIONS)


def albums_root():
    return os.path.realpath(os.path.join(settings.MEDIA_ROOT, 'albums'))


def safe_album_path(path):
    """Retourne le chemin résolu s'il est strictement sous MEDIA_ROOT/albums/, sinon lève UnsafePathError."""
    root = albums_root()
    resolved = os.path.realpath(path)
    if resolved == root or os.path.commonpath([root, resolved]) != root:
        raise UnsafePathError(f"Chemin hors du dossier des albums : {path}")
    return resolved


def album_storage_dir(album_id):
    """Dossier d'un nouvel album : dérivé de son id, jamais de son nom."""
    return safe_album_path(os.path.join(albums_root(), str(album_id)))


def remove_album_dir(path):
    """Supprime le dossier d'un album après vérification du chemin."""
    resolved = safe_album_path(path)
    if os.path.exists(resolved):
        shutil.rmtree(resolved)


def _is_within(directory, target):
    directory = os.path.realpath(directory)
    return os.path.commonpath([directory, os.path.realpath(target)]) == directory


def extract_archive(archive_file, extract_path):
    """Extrait les images d'une archive ZIP ou TAR dans extract_path.

    Les membres dont le chemin sort de extract_path, les liens et les fichiers
    spéciaux sont ignorés. Retourne la liste des fichiers extraits, relevée
    sur disque après extraction (jamais déduite des noms de l'archive).
    """
    temp_archive_path = os.path.join(extract_path, 'temp_archive')
    with open(temp_archive_path, 'wb+') as destination:
        for chunk in archive_file.chunks():
            destination.write(chunk)

    try:
        name = archive_file.name.lower()
        if name.endswith('.zip'):
            with zipfile.ZipFile(temp_archive_path, 'r') as zip_ref:
                for member in zip_ref.infolist():
                    target = os.path.join(extract_path, member.filename)
                    if member.is_dir() or not is_image_file(member.filename):
                        continue
                    if os.path.isabs(member.filename) or not _is_within(extract_path, target):
                        logger.warning("Membre ZIP ignoré (hors du dossier) : %s", member.filename)
                        continue
                    zip_ref.extract(member, extract_path)

        elif name.endswith(('.tar', '.tar.gz', '.tgz', '.tar.bz2')):
            with tarfile.open(temp_archive_path, 'r:*') as tar_ref:
                for member in tar_ref.getmembers():
                    if not member.isfile() or not is_image_file(member.name):
                        continue
                    try:
                        tar_ref.extract(member, extract_path, filter='data')
                    except tarfile.FilterError as error:
                        logger.warning("Membre TAR ignoré : %s (%s)", member.name, error)
                        continue
    except (zipfile.BadZipFile, tarfile.TarError) as error:
        raise Exception(f"Erreur lors de l'extraction de l'archive: {error}") from error
    finally:
        os.remove(temp_archive_path)

    extracted_files = []
    for dirpath, _dirnames, filenames in os.walk(extract_path):
        for filename in filenames:
            path = os.path.join(dirpath, filename)
            if is_image_file(filename) and os.path.isfile(path) and not os.path.islink(path):
                extracted_files.append(path)
    return sorted(extracted_files)


def save_uploaded_files(album_dir, photos=None, compressed_file=None):
    """Écrit les fichiers uploadés dans album_dir et retourne le nombre d'images enregistrées."""
    album_dir = safe_album_path(album_dir)
    os.makedirs(album_dir, exist_ok=True)
    file_count = 0

    for photo in photos or []:
        if not is_image_file(photo.name):
            continue
        file_path = os.path.join(album_dir, os.path.basename(photo.name))
        if not _is_within(album_dir, file_path):
            continue
        with open(file_path, 'wb+') as destination:
            for chunk in photo.chunks():
                destination.write(chunk)
        file_count += 1

    if compressed_file:
        temp_extract_path = os.path.join(album_dir, 'temp_extract')
        os.makedirs(temp_extract_path, exist_ok=True)
        try:
            for extracted_file in extract_archive(compressed_file, temp_extract_path):
                destination_path = os.path.join(album_dir, os.path.basename(extracted_file))
                shutil.move(extracted_file, destination_path)
                file_count += 1
        finally:
            shutil.rmtree(temp_extract_path, ignore_errors=True)

    return file_count
